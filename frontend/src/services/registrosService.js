import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { AREAS_MOCK } from '@/mocks/areas'
import {
  CATALOGO_ELECTRICIDAD_MOCK,
  CATALOGO_PAPEL_MOCK,
  CATALOGO_RESIDUOS_MOCK,
} from '@/mocks/catalogos'
import { FACTORES_MOCK, RECURSOS_MOCK } from '@/mocks/factores'
import { PERIODOS_MOCK } from '@/mocks/periodos'
import { REGISTROS_MOCK } from '@/mocks/registros'
import { calcularEmisiones } from '@/utils/calculos'
import { kwhEstimado } from '@/utils/electricidad'
import { abreviarNombre } from '@/utils/format'
import { leerSesion } from '@/utils/session'

// Copia local para que los cambios en mocks persistan mientras no recargues la página.
let registrosMock = structuredClone(REGISTROS_MOCK)

/**
 * Obtiene los recursos disponibles para registrar consumos.
 * GET /api/registros/recursos
 */
export async function listarRecursos() {
  if (USE_MOCKS) return respuestaMock(RECURSOS_MOCK)

  return api.get('/registros/recursos')
}

/**
 * Obtiene las áreas o edificios disponibles.
 * GET /api/registros/areas
 */
export async function listarAreas() {
  if (USE_MOCKS) return respuestaMock(AREAS_MOCK)

  return api.get('/registros/areas')
}

/**
 * Obtiene los periodos que permiten capturar registros.
 * GET /api/registros/periodos-abiertos
 */
export async function listarPeriodosAbiertos() {
  if (USE_MOCKS) {
    const periodosAbiertos = PERIODOS_MOCK.filter(
      (periodo) => periodo.estado?.toLowerCase() === 'abierto',
    )

    return respuestaMock(periodosAbiertos)
  }

  return api.get('/registros/periodos-abiertos')
}

/**
 * Registra un consumo de agua.
 *
 * Body:
 * {
 *   periodoId: 4,
 *   recursoId: 2,
 *   areaId: 1,
 *   metodo: 'LECTURA_DIRECTA',
 *   lecturaInicial: 1250,
 *   lecturaFinal: 1280,
 *   observaciones: ''
 * }
 *
 * Para proxy:
 * {
 *   periodoId: 4,
 *   recursoId: 2,
 *   areaId: 1,
 *   metodo: 'PROXY',
 *   observaciones: ''
 * }
 *
 * POST /api/registros/agua
 *
 * 201 → { id, folio, cantidad, unidad, kgCO2e, tipoIngreso: 'LECTURA_DIRECTA' | 'ESTIMACION_PROXY', ... }
 * 409 → periodo cerrado o ya hay un registro de agua de esa área en el periodo
 */
export async function registrarConsumoAgua(datos) {
  if (!USE_MOCKS) {
    return api.post('/registros/agua', datos)
  }

  const periodo = PERIODOS_MOCK.find((p) => p.id === Number(datos.periodoId))

  if (!periodo || periodo.estado?.toLowerCase() !== 'abierto') {
    return respuestaMock(null, {
      error: new ApiError('El periodo no existe o está cerrado.', 409),
    })
  }

  const recurso = RECURSOS_MOCK.find((r) => r.id === Number(datos.recursoId))

  if (!recurso || recurso.nombre !== 'AGUA') {
    return respuestaMock(null, {
      error: new ApiError('El recurso seleccionado no es válido para RF7.', 422),
    })
  }

  const area = AREAS_MOCK.find((a) => a.id === Number(datos.areaId))

  if (!area) {
    return respuestaMock(null, {
      error: new ApiError('Selecciona un área válida.', 422),
    })
  }

  const metodo = datos.metodo?.toUpperCase()

  let cantidad
  let variablesActividadProxy

  if (metodo === 'LECTURA_DIRECTA') {
    const lecturaInicial = Number(datos.lecturaInicial)
    const lecturaFinal = Number(datos.lecturaFinal)

    if (
      !Number.isFinite(lecturaInicial) ||
      !Number.isFinite(lecturaFinal) ||
      lecturaInicial < 0 ||
      lecturaFinal <= lecturaInicial
    ) {
      return respuestaMock(null, {
        error: new ApiError(
          'La lectura final debe ser mayor que la lectura inicial y ambas deben ser válidas.',
          422,
        ),
      })
    }

    cantidad = lecturaFinal - lecturaInicial

    variablesActividadProxy = {
      metodo_calculo: 'LECTURA_DIRECTA',
      lectura_inicial: lecturaInicial,
      lectura_final: lecturaFinal,
    }
  } else if (metodo === 'PROXY') {
    const factor = FACTORES_MOCK.find((f) => f.recursoId === recurso.id && f.esVigente)

    const parametros = factor?.parametrosProxy
    const dotacion = Number(parametros?.dotacion_litros_alumno_dia)
    const alumnos = Number(periodo.poblacionAlumnos)
    const diasHabiles = Number(periodo.diasHabiles)

    if (
      !Number.isFinite(dotacion) ||
      !Number.isFinite(alumnos) ||
      !Number.isFinite(diasHabiles) ||
      dotacion <= 0 ||
      alumnos <= 0 ||
      diasHabiles <= 0
    ) {
      return respuestaMock(null, {
        error: new ApiError(
          'No hay parámetros suficientes para calcular el consumo por proxy.',
          422,
        ),
      })
    }

    cantidad = (dotacion * alumnos * diasHabiles) / 1000

    variablesActividadProxy = {
      metodo_calculo: 'PROXY',
      dotacion_litros_alumno_dia: dotacion,
      poblacion: {
        alumnos,
      },
      dias_habiles: diasHabiles,
    }
  } else {
    return respuestaMock(null, {
      error: new ApiError('Selecciona un método de cálculo válido.', 422),
    })
  }

  // Como RF12 en el backend: fuera del rango de RF6 solo se acepta con observaciones
  const fueraDeRango = cantidad < Number(recurso.rangoMin) || cantidad > Number(recurso.rangoMax)
  if (fueraDeRango && !datos.observaciones?.trim()) {
    const motivo =
      `La cantidad (${cantidad.toFixed(2)} m³) está fuera del rango esperado ` +
      `(${recurso.rangoMin} a ${recurso.rangoMax} m³). Explica el motivo en las observaciones para poder guardarla.`
    return respuestaMock(null, {
      error: new ApiError(motivo, 422, { mensaje: motivo, errores: { observaciones: motivo } }),
    })
  }

  // Como el backend: un solo registro de agua por área y periodo
  const mes = periodo.fechaInicio.slice(0, 7) // los registros de prueba usan "AAAA-MM"
  if (registrosMock.some((r) => r.tipo === 'agua' && r.periodo === mes && r.area === area.nombre)) {
    const mensaje = `Ya existe un registro de agua de «${area.nombre}» en este periodo. Corrígelo desde Mis registros.`
    return respuestaMock(null, { error: new ApiError(mensaje, 409) })
  }

  const factorVigente = FACTORES_MOCK.find((f) => f.recursoId === recurso.id && f.esVigente)
  const cantidadRedondeada = Number(cantidad.toFixed(2))
  const usuario = leerSesion()?.usuario
  const id = Math.max(0, ...registrosMock.map((r) => r.id)) + 1
  const nuevoRegistro = {
    id,
    folio: `AGU-${String(id).padStart(6, '0')}`,
    tipo: 'agua',
    tipoIngreso: metodo === 'PROXY' ? 'ESTIMACION_PROXY' : 'LECTURA_DIRECTA',
    periodo: mes,
    periodoAbierto: true,
    area: area.nombre,
    cantidad: cantidadRedondeada,
    kgCO2e: factorVigente
      ? Math.round(calcularEmisiones(cantidadRedondeada, factorVigente.valor) * 10_000) / 10_000
      : null,
    validacion: fueraDeRango ? 'fuera_de_rango_justificado' : 'valido',
    capturistaId: usuario?.id,
    capturista: abreviarNombre(usuario?.nombre),
    evidenciaUrl: null,
    unidad: recurso.unidadMedida,
    variablesActividadProxy,
    observaciones: datos.observaciones ?? '',
  }

  registrosMock = [nuevoRegistro, ...registrosMock]

  return respuestaMock(nuevoRegistro)
}

// ------------------------------------------------- RF13 · consultar, corregir y eliminar

/**
 * RF13 · Registros vigentes con su huella, validación y evidencias. Administrador y Capturista.
 * El administrador ve todos; el capturista, solo los que capturó («Mis registros»).
 *
 *   GET /api/registros?tipo=agua&periodoId=4&capturistaId=3     (todos opcionales)
 *   200 → [{ "id", "folio", "tipo": "agua"|"electricidad"|"papel"|"residuos", "recurso",
 *            "destino" (solo residuos), "tipoIngreso": "medido"|"estimado",
 *            "periodo": { "id", "nombre", "abierto" }, "area": { "id", "nombre" },
 *            "cantidad", "unidad", "kgCO2e", "validacion", "rango": { "min", "max" },
 *            "observaciones", "capturista": { "id", "nombre" }, "evidencias", "fechaRegistro" }]
 *   404 → el periodo no existe · 422 → tipo inválido
 */
export async function listarRegistros({ tipo, periodoId, capturistaId } = {}) {
  if (USE_MOCKS) {
    const usuario = leerSesion()?.usuario
    const soloPropios = usuario?.rol === 'capturista'
    const resultado = registrosMock
      .map(registroDeMock)
      .filter(
        (r) =>
          (!tipo || r.tipo === tipo) &&
          (!periodoId || r.periodo.id === Number(periodoId)) &&
          (soloPropios
            ? r.capturista.id === usuario.id
            : !capturistaId || r.capturista.id === Number(capturistaId)),
      )
    return respuestaMock(resultado)
  }

  return api.get('/registros', { params: { tipo, periodoId, capturistaId } })
}

/**
 * RF13 · Corrige la cantidad (en la unidad del registro) y las observaciones, con las reglas de
 * RF12: número positivo y dentro del rango de RF6; fuera del rango, solo con observaciones.
 * La huella (RF14) y el avance de las metas (RF18) se recalculan en el backend.
 *
 *   PUT /api/registros/:id      { "cantidad": 30000, "observaciones": "..." }
 *   200 → el registro corregido (misma forma que listarRegistros)
 *   403 → no es tu registro · 404 → no existe o ya se eliminó · 409 → el periodo está cerrado
 *   422 → { "mensaje", "errores": { "cantidad" | "observaciones": "..." } }
 */
export async function actualizarRegistro(id, { cantidad, observaciones }) {
  if (USE_MOCKS) return corregirRegistroMock(id, { cantidad, observaciones })
  return api.put(`/registros/${id}`, { cantidad, observaciones })
}

/**
 * RF13 · Elimina un registro de un periodo abierto. Es una baja lógica: deja de contar en
 * indicadores, huella, metas y reportes, pero queda en el historial (RF22) y en la bitácora.
 *
 *   DELETE /api/registros/:id
 *   200 → { "id", "folio", "estado": "eliminado" } · 403 / 404 / 409 como al corregir
 */
export async function eliminarRegistro(id) {
  if (USE_MOCKS) {
    const registro = registrosMock.find((r) => r.id === Number(id))
    if (!registro) {
      return respuestaMock(null, { error: new ApiError('El registro no existe.', 404) })
    }
    if (!registro.periodoAbierto) {
      return respuestaMock(null, { error: new ApiError('El periodo ya está cerrado.', 409) })
    }
    registrosMock = registrosMock.filter((r) => r.id !== Number(id))
    return respuestaMock({ id: registro.id, folio: registro.folio, estado: 'eliminado' })
  }

  return api.delete(`/registros/${id}`)
}

// Los registros de prueba guardan el periodo como "AAAA-MM" y el área como texto; aquí se
// convierten a la forma que responde GET /api/registros.
const UNIDADES_MOCK = { agua: 'm³', electricidad: 'kWh', papel: 'kg', residuos: 'kg' }
const RANGOS_MOCK = {
  agua: { min: 10, max: 5000 },
  electricidad: { min: 100, max: 80000 },
  papel: { min: 1, max: 2000 },
  residuos: { min: 1, max: 20000 },
}

function registroDeMock(r) {
  const periodo = PERIODOS_MOCK.find(
    (p) => p.fechaInicio.slice(0, 7) <= r.periodo && p.fechaFin.slice(0, 7) >= r.periodo,
  )
  return {
    id: r.id,
    folio: r.folio,
    tipo: r.tipo,
    recurso: r.tipo.charAt(0).toUpperCase() + r.tipo.slice(1),
    destino: r.destino ?? null,
    tipoIngreso: /estim|proxy/i.test(r.tipoIngreso ?? '') ? 'estimado' : 'medido',
    periodo: {
      id: periodo?.id ?? null,
      nombre: periodo?.nombre ?? r.periodo,
      abierto: Boolean(r.periodoAbierto),
    },
    area: { id: null, nombre: r.area },
    cantidad: r.cantidad,
    unidad: UNIDADES_MOCK[r.tipo],
    kgCO2e: r.kgCO2e,
    validacion: r.validacion,
    rango: RANGOS_MOCK[r.tipo],
    observaciones: r.observaciones ?? '',
    capturista: { id: r.capturistaId, nombre: r.capturista },
    evidencias: r.evidenciaUrl ? 1 : 0,
    evidenciaUrl: r.evidenciaUrl ?? null,
    fechaRegistro: null,
  }
}

function corregirRegistroMock(id, { cantidad, observaciones }) {
  const registro = registrosMock.find((r) => r.id === Number(id))
  if (!registro) {
    return respuestaMock(null, { error: new ApiError('El registro no existe.', 404) })
  }
  if (!registro.periodoAbierto) {
    return respuestaMock(null, { error: new ApiError('El periodo ya está cerrado.', 409) })
  }

  const valor = Number(cantidad)
  const errores = {}
  const notas = typeof observaciones === 'string' ? observaciones.trim() : ''
  const { min, max } = RANGOS_MOCK[registro.tipo]
  if (!Number.isFinite(valor) || Math.round(valor * 100) <= 0) {
    errores.cantidad = 'La cantidad debe ser mayor que 0.'
  } else if ((valor < min || valor > max) && !notas) {
    errores.observaciones =
      'La cantidad está fuera del rango esperado. Explica el motivo en las observaciones para poder guardarla.'
  }
  if (Object.keys(errores).length) {
    const error = new ApiError('Revisa los datos del registro.', 422, { errores })
    return respuestaMock(null, { error })
  }

  // Conserva la relación entre consumo y emisiones del registro de prueba
  const kgCO2e =
    registro.cantidad > 0 && Number.isFinite(registro.kgCO2e)
      ? Math.round(((registro.kgCO2e * valor) / registro.cantidad) * 10_000) / 10_000
      : registro.kgCO2e
  const actualizado = {
    ...registro,
    cantidad: Math.round(valor * 100) / 100,
    kgCO2e,
    observaciones: notas,
    validacion: valor < min || valor > max ? 'fuera_de_rango_justificado' : 'valido',
  }
  registrosMock = registrosMock.map((r) => (r.id === Number(id) ? actualizado : r))
  return respuestaMock(registroDeMock(actualizado))
}

/**
 * RF8 · Registra el consumo eléctrico de un periodo. Solo Capturista.
 *
 *   POST /api/registros/electricidad          (multipart/form-data)
 *   Campos:
 *     datos      JSON con:
 *                  "periodoId":     4          ← un periodo ABIERTO (RF5)
 *                  "tipoIngreso":   "lectura" | "estimacion"
 *                  "areaId":        1          ← medidor o área (catálogo de áreas)
 *                  "kwh":           33860      ← solo lectura
 *                  "equipos":       [{ "tipo", "descripcion", "cantidad", "potenciaW", "horasDia", "dias" }]  ← solo estimación
 *                  "observaciones": "..."      ← obligatorio si el consumo sale del rango esperado
 *     evidencia  archivo PDF/JPG/PNG de máximo 5 MB (RF11; obligatorio en lectura directa)
 *
 *   201 → { "id", "folio", "kwh", "kgCO2e", "validacion", "factor", "evidencias": [...] }
 *   404 → el periodo no existe · 409 → el periodo está cerrado o ya hay un registro de esa área
 *   422 → { "mensaje": "...", "errores": { "campo": "..." } }
 *
 * El backend RECALCULA los kWh de la estimación y las emisiones con el factor vigente: los
 * números del navegador son solo una vista previa.
 */
export async function registrarConsumoElectrico(datos, evidencia = null) {
  if (USE_MOCKS) return registrarElectricidadMock(datos, evidencia)

  const formData = new FormData()
  formData.append('datos', JSON.stringify(datos))
  if (evidencia) formData.append('evidencia', evidencia)
  return api.post('/registros/electricidad', formData)
}

// Simula lo que hace el backend: valida, recalcula, guarda y responde con el folio
function registrarElectricidadMock(datos, evidencia) {
  const { areas, rangoKwh, factor } = CATALOGO_ELECTRICIDAD_MOCK
  const periodo = PERIODOS_MOCK.find((p) => p.id === datos.periodoId)
  if (periodo?.estado !== 'abierto') {
    return respuestaMock(null, { error: new ApiError('El periodo ya está cerrado.', 409) })
  }

  const area = areas.find((a) => a.id === datos.areaId)
  const mes = periodo.fechaInicio.slice(0, 7) // los registros de prueba usan "AAAA-MM"
  const duplicado = registrosMock.some(
    (r) => r.tipo === 'electricidad' && r.periodo === mes && r.area === area.nombre,
  )
  if (duplicado) {
    const mensaje = `Ya existe un registro de electricidad de «${area.nombre}» en «${periodo.nombre}». Corrígelo desde Mis registros.`
    return respuestaMock(null, { error: new ApiError(mensaje, 409) })
  }

  const esLectura = datos.tipoIngreso === 'lectura'
  const kwh = Math.round((esLectura ? datos.kwh : kwhEstimado(datos.equipos)) * 100) / 100
  const kgCO2e = Math.round(calcularEmisiones(kwh, factor.valor) * 10_000) / 10_000
  const validacion =
    kwh < rangoKwh.min || kwh > rangoKwh.max ? 'fuera_de_rango_justificado' : 'valido'
  const usuario = leerSesion()?.usuario
  const id = Math.max(0, ...registrosMock.map((r) => r.id)) + 1

  const registro = {
    id,
    folio: `ELE-${String(id).padStart(6, '0')}`,
    tipo: 'electricidad',
    tipoIngreso: datos.tipoIngreso,
    periodo: mes,
    periodoAbierto: true,
    area: area.nombre,
    cantidad: kwh,
    kgCO2e,
    validacion,
    capturistaId: usuario?.id,
    capturista: abreviarNombre(usuario?.nombre),
    // URL temporal del archivo elegido: así "Consultar registros" puede abrirlo en el demo
    evidenciaUrl: evidencia ? URL.createObjectURL(evidencia) : null,
  }
  registrosMock = [registro, ...registrosMock]

  return respuestaMock(
    { id, folio: registro.folio, kwh, kgCO2e, validacion, factor, evidencias: [] },
    { retraso: 700 },
  )
}

/**
 * RF9 · Registra el consumo de papel de un periodo. Solo Capturista.
 *
 *   POST /api/registros/papel          (multipart/form-data)
 *   Campos:
 *     datos      JSON con:
 *                  "periodoId":     4          ← un periodo ABIERTO (RF5)
 *                  "areaId":        2
 *                  "unidad":        "kg" | "resmas"
 *                  "cantidad":      50         ← en la unidad elegida (resmas en enteros)
 *                  "fuente":        "compras" | "almacen" | "contador"
 *                  "observaciones": "..."      ← obligatorio si los kg salen del rango esperado
 *     evidencia  archivo PDF/JPG/PNG de máximo 5 MB (RF11, opcional)
 *
 *   201 → { "id", "folio", "kg", "cantidadCapturada", "unidad", "fuente", "kgPorResma",
 *           "tipoIngreso": "lectura"|"estimacion", "kgCO2e", "validacion", "factor", "evidencias" }
 *   404 → el periodo no existe · 409 → el periodo está cerrado o ya hay un registro de esa área
 *   422 → { "mensaje": "...", "errores": { "campo": "..." } }
 *
 * El backend convierte las resmas a kg con el peso del factor vigente y calcula las emisiones.
 */
export async function registrarConsumoPapel(datos, evidencia = null) {
  if (USE_MOCKS) return registrarPapelMock(datos)

  const formData = new FormData()
  formData.append('datos', JSON.stringify(datos))
  if (evidencia) formData.append('evidencia', evidencia)
  return api.post('/registros/papel', formData)
}

// Simula lo que hace el backend: valida, convierte a kg, guarda y responde con el folio
function registrarPapelMock(datos) {
  const { areas, rangoKg, factor, kgPorResma } = CATALOGO_PAPEL_MOCK
  const periodo = PERIODOS_MOCK.find((p) => p.id === datos.periodoId)
  if (periodo?.estado !== 'abierto') {
    return respuestaMock(null, { error: new ApiError('El periodo ya está cerrado.', 409) })
  }

  const area = areas.find((a) => a.id === datos.areaId)
  const mes = periodo.fechaInicio.slice(0, 7)
  if (
    registrosMock.some((r) => r.tipo === 'papel' && r.periodo === mes && r.area === area.nombre)
  ) {
    const mensaje = `Ya existe un registro de papel de «${area.nombre}» en «${periodo.nombre}». Corrígelo desde Mis registros.`
    return respuestaMock(null, { error: new ApiError(mensaje, 409) })
  }

  const enResmas = datos.unidad === 'resmas'
  const kg = Math.round((enResmas ? datos.cantidad * kgPorResma : datos.cantidad) * 100) / 100
  const kgCO2e = Math.round(calcularEmisiones(kg, factor.valor) * 10_000) / 10_000
  const validacion = kg < rangoKg.min || kg > rangoKg.max ? 'fuera_de_rango_justificado' : 'valido'
  const usuario = leerSesion()?.usuario
  const id = Math.max(0, ...registrosMock.map((r) => r.id)) + 1
  const folio = `PAP-${String(id).padStart(6, '0')}`

  registrosMock = [
    {
      id,
      folio,
      tipo: 'papel',
      tipoIngreso: enResmas ? 'estimacion' : 'lectura',
      periodo: mes,
      periodoAbierto: true,
      area: area.nombre,
      cantidad: kg,
      kgCO2e,
      validacion,
      capturistaId: usuario?.id,
      capturista: abreviarNombre(usuario?.nombre),
      evidenciaUrl: null,
    },
    ...registrosMock,
  ]

  return respuestaMock(
    {
      id,
      folio,
      kg,
      cantidadCapturada: datos.cantidad,
      unidad: datos.unidad,
      fuente: datos.fuente,
      kgPorResma: enResmas ? kgPorResma : null,
      tipoIngreso: enResmas ? 'estimacion' : 'lectura',
      kgCO2e,
      validacion,
      factor: { valor: factor.valor, unidad: factor.unidad },
      evidencias: [],
    },
    { retraso: 700 },
  )
}

/**
 * RF11 · Evidencias de un registro. Administrador y Capturista.
 *
 *   GET /api/registros/:id/evidencias
 *   200 → [{ "id", "registroId", "nombre", "formato": "pdf"|"jpg"|"png", "bytes", "tamanoMb",
 *            "fechaCarga", "url" }]
 */
export async function listarEvidencias(registroId) {
  if (USE_MOCKS) {
    // Modo mocks: el registro de prueba guarda a lo más una URL (temporal o pública)
    const registro = registrosMock.find((r) => r.id === Number(registroId))
    const evidencias = registro?.evidenciaUrl
      ? [
          {
            id: registro.id,
            registroId: registro.id,
            nombre: `evidencia-${registro.folio}`,
            formato: 'pdf',
            tamanoMb: 0,
            url: registro.evidenciaUrl,
          },
        ]
      : []
    return respuestaMock(evidencias)
  }
  return api.get(`/registros/${registroId}/evidencias`)
}

/**
 * RF11 · Adjunta otra evidencia a un registro de un periodo abierto (máximo 5 por registro).
 * Solo quien capturó el registro o un administrador.
 *
 *   POST /api/registros/:id/evidencias      (multipart/form-data, campo "evidencia")
 *   201 → la evidencia · 403 → no es tu registro · 409 → periodo cerrado o ya hay 5
 *   422 → { "mensaje", "errores": { "evidencia": "..." } }   (formato, firma o tamaño inválidos)
 */
export async function adjuntarEvidencia(registroId, archivo) {
  if (USE_MOCKS) {
    return respuestaMock({ id: Date.now(), registroId, nombre: archivo.name, url: null })
  }
  const formData = new FormData()
  formData.append('evidencia', archivo)
  return api.post(`/registros/${registroId}/evidencias`, formData)
}

/**
 * RF11 · Descarga el archivo de una evidencia (lleva el token, por eso no basta un <a href>).
 *
 *   GET /api/evidencias/:id/archivo
 *   200 → el archivo · 404 → no existe, o se subió desde otra máquina y no está en este servidor
 */
export async function descargarEvidencia(evidencia) {
  if (USE_MOCKS) {
    const respuesta = await fetch(evidencia.url)
    return { blob: await respuesta.blob(), nombre: evidencia.nombre }
  }
  return api.descargar(evidencia.url.replace(/^\/api/, ''))
}

// ----------------------------------------------------------------------------- RF10 · residuos

/**
 * RF10 · Registra los residuos de un punto de acopio: una fila por categoría y destino.
 *
 *   POST /api/registros/residuos   (multipart/form-data)
 *     datos     → JSON: { periodoId, areaId, fechaPesaje: "AAAA-MM-DD", observaciones,
 *                         lineas: [{ categoria: "organicos", cantidad: 160, destino: "COMPOSTA" }] }
 *     evidencia → archivo (obligatorio con manejo especial o peligrosos: manifiesto de entrega)
 *   201 → { registros: [{ id, folio, categoria, categoriaNombre, clasificacion, cantidad, destino,
 *                         valorizado, validacion, kgCO2e }],
 *           totalKg, valorizadoKg, porcentajeValorizado, evidencias: [...] }
 *   404/409 → el periodo no existe o está cerrado; 409 → esa categoría y destino ya se capturaron
 *   422 → { mensaje, errores: { "lineas.0.cantidad": "...", observaciones, evidencia, ... } }
 */
export async function registrarResiduos(datos, evidencia = null) {
  if (USE_MOCKS) return registrarResiduosMock(datos, evidencia)

  const formData = new FormData()
  formData.append('datos', JSON.stringify(datos))
  if (evidencia) formData.append('evidencia', evidencia)
  return api.post('/registros/residuos', formData)
}

function registrarResiduosMock(datos, evidencia) {
  const { areas, categorias, destinos } = CATALOGO_RESIDUOS_MOCK
  const periodo = PERIODOS_MOCK.find((p) => p.id === datos.periodoId)
  if (periodo?.estado !== 'abierto') {
    return respuestaMock(null, { error: new ApiError('El periodo ya está cerrado.', 409) })
  }

  const area = areas.find((a) => a.id === datos.areaId)
  const mes = periodo.fechaInicio.slice(0, 7) // los registros de prueba usan "AAAA-MM"
  const categoriaDe = (clave) => categorias.find((c) => c.clave === clave)
  const destinoDe = (clave) => destinos.find((d) => d.clave === clave)

  // Como RF12 en el backend: la misma categoría y destino no se repite en el área y periodo
  for (const linea of datos.lineas) {
    const repetido = registrosMock.find(
      (r) =>
        r.tipo === 'residuos' &&
        r.periodo === mes &&
        r.area === area.nombre &&
        r.categoria === linea.categoria &&
        r.destino === linea.destino,
    )
    if (repetido) {
      const que = `${categoriaDe(linea.categoria).nombre} con destino ${destinoDe(linea.destino).nombre}`
      const mensaje = `Ya existe un registro de residuos ${que.toLowerCase()} de «${area.nombre}» en «${periodo.nombre}» (folio ${repetido.folio}). Corrígelo desde Mis registros.`
      return respuestaMock(null, { error: new ApiError(mensaje, 409) })
    }
  }

  const factor = FACTORES_MOCK.find((f) => f.recurso === 'RESIDUO' && f.esVigente)
  const usuario = leerSesion()?.usuario
  let id = Math.max(0, ...registrosMock.map((r) => r.id))
  const registros = datos.lineas.map((linea) => {
    const categoria = categoriaDe(linea.categoria)
    const destino = destinoDe(linea.destino)
    const cantidad = Math.round(linea.cantidad * 100) / 100
    const fuera = cantidad < categoria.rango.min || cantidad > categoria.rango.max
    id += 1
    return {
      id,
      folio: `RES-${String(id).padStart(6, '0')}`,
      categoria: categoria.clave,
      categoriaNombre: categoria.nombre,
      clasificacion: categoria.clasificacion,
      cantidad,
      destino: destino.clave,
      valorizado: destino.valorizado,
      validacion: fuera ? 'fuera_de_rango_justificado' : 'valido',
      kgCO2e: factor
        ? Math.round(calcularEmisiones(cantidad, factor.valor) * 10_000) / 10_000
        : null,
    }
  })

  const evidenciaUrl = evidencia ? URL.createObjectURL(evidencia) : null
  registrosMock = [
    ...registros.map((r) => ({
      id: r.id,
      folio: r.folio,
      tipo: 'residuos',
      periodo: mes,
      periodoAbierto: true,
      area: area.nombre,
      cantidad: r.cantidad,
      kgCO2e: r.kgCO2e,
      validacion: r.validacion,
      capturistaId: usuario?.id,
      capturista: abreviarNombre(usuario?.nombre),
      evidenciaUrl,
      categoria: r.categoria,
      clasificacion: r.clasificacion,
      destino: r.destino,
    })),
    ...registrosMock,
  ]

  const totalKg = registros.reduce((suma, r) => suma + r.cantidad, 0)
  const valorizadoKg = registros
    .filter((r) => r.valorizado)
    .reduce((suma, r) => suma + r.cantidad, 0)
  return respuestaMock(
    {
      registros,
      totalKg,
      valorizadoKg,
      porcentajeValorizado: totalKg ? Math.round((valorizadoKg / totalKg) * 10_000) / 100 : 0,
      evidencias: [],
    },
    { retraso: 700 },
  )
}

/**
 * RF10 · Economía circular del periodo (todas las áreas): kg por clasificación y % valorizado.
 *
 *   GET /api/registros/residuos/resumen?periodoId=4
 *   200 → { periodoId, totalKg, valorizadoKg, porcentajeValorizado,
 *           porClasificacion: { APROVECHABLE, MANEJO_ESPECIAL, NO_APROVECHABLE, PELIGROSO, SIN_CLASIFICAR } }
 */
export async function obtenerResumenResiduos(periodoId) {
  if (!USE_MOCKS) return api.get('/registros/residuos/resumen', { params: { periodoId } })

  const periodo = PERIODOS_MOCK.find((p) => p.id === periodoId)
  const mes = periodo?.fechaInicio.slice(0, 7)
  const porClasificacion = {
    APROVECHABLE: 0,
    MANEJO_ESPECIAL: 0,
    NO_APROVECHABLE: 0,
    PELIGROSO: 0,
    SIN_CLASIFICAR: 0,
  }
  let totalKg = 0
  let valorizadoKg = 0
  // Solo los que tienen destino (los de RF10), como el backend
  for (const r of registrosMock) {
    if (r.tipo !== 'residuos' || r.periodo !== mes || !r.destino) continue
    porClasificacion[r.clasificacion ?? 'SIN_CLASIFICAR'] += r.cantidad
    totalKg += r.cantidad
    if (r.destino !== 'DISPOSICION_FINAL') valorizadoKg += r.cantidad
  }
  const porcentajeValorizado = totalKg ? Math.round((valorizadoKg / totalKg) * 10_000) / 100 : 0
  return respuestaMock({ periodoId, totalKg, valorizadoKg, porcentajeValorizado, porClasificacion })
}
