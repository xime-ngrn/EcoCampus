import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { CATALOGO_ELECTRICIDAD_MOCK } from '@/mocks/catalogos'
import { PERIODOS_MOCK } from '@/mocks/periodos'
import { REGISTROS_MOCK } from '@/mocks/registros'
import { calcularEmisiones } from '@/utils/calculos'
import { kwhEstimado } from '@/utils/electricidad'
import { abreviarNombre } from '@/utils/format'
import { leerSesion } from '@/utils/session'

// Copia local para que "eliminar" en modo mocks persista mientras no recargues la página
let registrosMock = structuredClone(REGISTROS_MOCK)

/**
 * Lista registros de consumo con filtros.
 *
 *   GET /api/registros?tipo=agua&periodicidad=mensual&desde=2026-08&hasta=2026-10&capturistaId=2
 *   (todos los parámetros son opcionales; los meses van como "AAAA-MM")
 *   200 → [{ "id", "folio", "tipo", "periodo", "periodoAbierto", "area", "cantidad",
 *            "kgCO2e", "validacion", "capturistaId", "capturista", "evidenciaUrl" }]
 */
export async function listarRegistros(filtros = {}) {
  if (USE_MOCKS) {
    // Nota: en mocks se ignora `periodicidad` (el backend se encargará de agrupar)
    const { tipo, desde, hasta, capturistaId } = filtros
    const resultado = registrosMock.filter(
      (r) =>
        (!tipo || r.tipo === tipo) &&
        (!desde || r.periodo >= desde) && // "AAAA-MM" se puede comparar como texto
        (!hasta || r.periodo <= hasta) &&
        (!capturistaId || r.capturistaId === Number(capturistaId)),
    )
    return respuestaMock(resultado)
  }

  return api.get('/registros', { params: filtros })
}

/**
 * Elimina un registro (solo si su periodo sigue abierto).
 *
 *   DELETE /api/registros/:id
 *   204 → sin contenido
 *   409 → { "mensaje": "El periodo ya está cerrado." }
 */
export async function eliminarRegistro(id) {
  if (USE_MOCKS) {
    const registro = registrosMock.find((r) => r.id === id)
    if (!registro?.periodoAbierto) {
      return respuestaMock(null, { error: new ApiError('El periodo ya está cerrado.', 409) })
    }
    registrosMock = registrosMock.filter((r) => r.id !== id)
    return respuestaMock(null)
  }

  return api.delete(`/registros/${id}`)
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
 * RF11 · Evidencias de un registro. Administrador y Capturista.
 *
 *   GET /api/registros/:id/evidencias
 *   200 → [{ "id", "registroId", "nombre", "formato": "pdf"|"jpg"|"png", "bytes", "tamanoMb",
 *            "fechaCarga", "url" }]
 */
export async function listarEvidencias(registroId) {
  if (USE_MOCKS) return respuestaMock([])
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
  return api.descargar(evidencia.url.replace(/^\/api/, ''))
}
