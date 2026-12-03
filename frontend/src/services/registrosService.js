import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { CATALOGO_ELECTRICIDAD_MOCK } from '@/mocks/catalogos'
import { PERIODOS_ABIERTOS_MOCK } from '@/mocks/periodos'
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
 * RF8 · Registra el consumo eléctrico de un periodo.
 *
 *   POST /api/registros/electricidad          (multipart/form-data)
 *   Campos:
 *     datos      JSON con:
 *                  "periodoId":     1
 *                  "tipoIngreso":   "lectura" | "estimacion"
 *                  "medidorId":     1          ← solo lectura
 *                  "kwh":           33860      ← solo lectura
 *                  "areaId":        11         ← solo estimación
 *                  "equipos":       [{ "tipo", "descripcion", "cantidad", "potenciaW", "horasDia", "dias" }]  ← solo estimación
 *                  "observaciones": "..."      ← obligatorio si el consumo sale del rango esperado
 *     evidencia  archivo PDF/JPG/PNG de máximo 5 MB (obligatorio en lectura directa)
 *
 *   201 → { "id", "folio", "kwh", "kgCO2e", "validacion" }
 *   409 → { "mensaje": "..." }  (ya existe un registro de ese medidor/área en el periodo, o el periodo cerró)
 *   422 → { "mensaje": "...", "errores": { "campo": "..." } }
 *
 * El backend debe RECALCULAR los kWh de la estimación y las emisiones con el factor vigente
 * del periodo: nunca confíes en los números calculados en el navegador.
 */
export async function registrarConsumoElectrico(datos, evidencia = null) {
  if (USE_MOCKS) return registrarElectricidadMock(datos, evidencia)

  const formData = new FormData()
  formData.append('datos', JSON.stringify(datos))
  if (evidencia) formData.append('evidencia', evidencia)
  return api.post('/registros/electricidad', formData)
}

// Simula lo que hará el backend: valida, recalcula, guarda y responde con el folio
function registrarElectricidadMock(datos, evidencia) {
  const { medidores, areas, factor } = CATALOGO_ELECTRICIDAD_MOCK
  const periodo = PERIODOS_ABIERTOS_MOCK.find((p) => p.id === datos.periodoId)
  if (!periodo) {
    return respuestaMock(null, { error: new ApiError('El periodo ya está cerrado.', 409) })
  }

  const esLectura = datos.tipoIngreso === 'lectura'
  const ubicacion = esLectura
    ? medidores.find((m) => m.id === datos.medidorId)
    : areas.find((a) => a.id === datos.areaId)

  const duplicado = registrosMock.some(
    (r) => r.tipo === 'electricidad' && r.periodo === periodo.mes && r.area === ubicacion.nombre,
  )
  if (duplicado) {
    const mensaje = `Ya existe un registro de electricidad de «${ubicacion.nombre}» en este periodo. Corrígelo desde Mis registros.`
    return respuestaMock(null, { error: new ApiError(mensaje, 409) })
  }

  const kwh = Math.round((esLectura ? datos.kwh : kwhEstimado(datos.equipos)) * 10) / 10
  const kgCO2e = Math.round(calcularEmisiones(kwh, factor.valor))
  const { min, max } = ubicacion.rangoKwh
  const validacion = kwh < min || kwh > max ? 'fuera_de_rango_justificado' : 'valido'
  const usuario = leerSesion()?.usuario
  const id = Math.max(0, ...registrosMock.map((r) => r.id)) + 1

  const registro = {
    id,
    folio: `R-${String(id).padStart(4, '0')}`,
    tipo: 'electricidad',
    tipoIngreso: datos.tipoIngreso,
    periodo: periodo.mes,
    periodoAbierto: true,
    area: ubicacion.nombre,
    cantidad: kwh,
    kgCO2e,
    validacion,
    capturistaId: usuario?.id,
    capturista: abreviarNombre(usuario?.nombre),
    // URL temporal del archivo elegido: así "Consultar registros" puede abrirlo en el demo
    evidenciaUrl: evidencia ? URL.createObjectURL(evidencia) : null,
  }
  registrosMock = [registro, ...registrosMock]

  return respuestaMock({ id, folio: registro.folio, kwh, kgCO2e, validacion }, { retraso: 700 })
}
