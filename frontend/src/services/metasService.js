import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { AREAS_MOCK } from '@/mocks/catalogos'
import { CONSUMO_BASE_MOCK, METAS_MOCK } from '@/mocks/metas'
import { PERIODOS_MOCK } from '@/mocks/periodos'
import { leerSesion } from '@/utils/session'

let metasMock = structuredClone(METAS_MOCK)
const UNIDADES = { electricidad: 'kWh', agua: 'm3', papel: 'kg', residuos: 'kg' }

/**
 * Metas de reducción, de la más nueva a la más antigua. Directivo y Administrador.
 *
 *   GET /api/metas?estado=activa|cumplida|cancelada   (opcional)
 *   200 → [{ "id", "rubro", "unidad", "area": { "id", "nombre" } | null, "porcentajeReduccion",
 *            "periodoBase": { "id", "nombre" }, "periodoObjetivo": { "id", "nombre" },
 *            "valorBase", "valorObjetivo", "porcentajeAvance", "semaforo", "estado",
 *            "directivo": { "id", "nombre" },
 *            "valorActual", "sinDatos", "periodoObjetivoAbierto" }]
 *
 * RF18: el backend recalcula el avance y el semáforo antes de responder.
 *   Avance = (base − actual) / (base − objetivo) × 100 · verde ≥ 100 %, amarillo 50–99 %, rojo < 50 %
 *   actual = consumo del rubro (y área) en el periodo objetivo; sin registros → "sinDatos" (0 %, rojo)
 */
export async function listarMetas({ estado } = {}) {
  if (USE_MOCKS) return respuestaMock(metasMock.filter((m) => !estado || m.estado === estado))
  return api.get('/metas', { params: { estado } })
}

/**
 * RF18 · Avance de las metas ACTIVAS para el dashboard. Cualquier usuario con sesión.
 *
 *   GET /api/metas/seguimiento
 *   200 → { "metas": [mismos campos que listarMetas, sin "directivo"],
 *           "resumen": { "verde", "amarillo", "rojo", "sinDatos" } }
 */
export async function obtenerSeguimientoMetas() {
  if (!USE_MOCKS) return api.get('/metas/seguimiento')

  const metas = metasMock
    .filter((m) => m.estado === 'activa')
    .map((m) => {
      const copia = { ...m }
      delete copia.directivo // el backend no manda quién la creó
      return copia
    })
  const resumen = { verde: 0, amarillo: 0, rojo: 0, sinDatos: 0 }
  for (const meta of metas) resumen[meta.sinDatos ? 'sinDatos' : meta.semaforo]++
  return respuestaMock({ metas, resumen })
}

/**
 * Calcula la meta sin guardarla (para mostrarla en el formulario). Solo Directivo.
 *
 *   POST /api/metas/vista-previa   (mismo cuerpo que crearMeta)
 *   200 → { "valorBase", "valorObjetivo", "unidad" }
 *   422 → { "mensaje", "errores": { "<campo>": "texto" } }   (p. ej. sin consumo en el periodo base)
 */
export async function vistaPreviaMeta(datos) {
  if (USE_MOCKS) return respuestaMock(calcularMock(datos), { retraso: 200 })
  return api.post('/metas/vista-previa', datos)
}

/**
 * RF17 · Define una meta de reducción. Solo Directivo. El backend calcula los valores:
 *   valor base = consumo del rubro (y área) en el periodo base
 *   valor objetivo = valor base × (1 − % / 100)
 *
 *   POST /api/metas
 *   Body: { "rubro", "areaId": número | null (todo el campus), "porcentajeReduccion",
 *           "periodoBaseId", "periodoObjetivoId" }
 *   201 → la meta creada
 *   409 → ya hay una meta activa igual · 422 → { "mensaje", "errores": { "<campo>": "texto" } }
 */
export async function crearMeta(datos) {
  if (USE_MOCKS) {
    const { valorBase, valorObjetivo, unidad } = calcularMock(datos)
    const periodo = (id) => {
      const { nombre } = PERIODOS_MOCK.find((p) => p.id === id)
      return { id, nombre }
    }
    const area = AREAS_MOCK.find((a) => a.id === datos.areaId)
    const nueva = {
      id: Math.max(0, ...metasMock.map((m) => m.id)) + 1,
      rubro: datos.rubro,
      unidad,
      area: area ? { id: area.id, nombre: area.nombre } : null,
      porcentajeReduccion: datos.porcentajeReduccion,
      periodoBase: periodo(datos.periodoBaseId),
      periodoObjetivo: periodo(datos.periodoObjetivoId),
      valorBase,
      valorObjetivo,
      // RF18: recién creada en el demo, el periodo objetivo no tiene registros
      valorActual: 0,
      porcentajeAvance: 0,
      semaforo: 'rojo',
      sinDatos: true,
      periodoObjetivoAbierto:
        PERIODOS_MOCK.find((p) => p.id === datos.periodoObjetivoId)?.estado === 'abierto',
      estado: 'activa',
      directivo: { id: leerSesion()?.usuario?.id, nombre: leerSesion()?.usuario?.nombre },
    }
    metasMock = [nueva, ...metasMock]
    return respuestaMock(nueva)
  }
  return api.post('/metas', datos)
}

function calcularMock({ rubro, areaId, porcentajeReduccion }) {
  const valorBase = (CONSUMO_BASE_MOCK[rubro] ?? 0) * (areaId ? 0.2 : 1)
  if (!valorBase) {
    const mensaje =
      'No hay registros en el periodo base; sin consumo base no se puede calcular la meta.'
    throw new ApiError(mensaje, 422, { mensaje, errores: { periodoBaseId: mensaje } })
  }
  const valorObjetivo = Math.round(valorBase * (1 - porcentajeReduccion / 100) * 100) / 100
  return { valorBase, valorObjetivo, unidad: UNIDADES[rubro] }
}
