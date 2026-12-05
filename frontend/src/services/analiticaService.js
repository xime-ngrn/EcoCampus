/**
 * Módulo 6 · Analítica, huella de carbono y reportes (RF14, RF15, RF16, RF19, RF20, RF21).
 * Contratos completos en backend/app/routes/analitica.py y backend/app/routes/reportes.py.
 *
 * Selección de periodos (en todos los endpoints de indicadores):
 *   { periodo: 3 }  ·  { periodos: '1,2,3' }  ·  { desde: '2026-01', hasta: '2026-03' }
 *   Opcional: { area: 2 }
 */
import { api, ApiError } from './api'
import { leerSesion } from '@/utils/session'

const BASE_URL = import.meta.env.VITE_API_URL ?? '/api'

/**
 * RF15 · Totales del dashboard.
 *   GET /api/indicadores/resumen?periodo=3
 *   200 → { periodos, totales: { agua|electricidad|papel|residuos: { total, medido, estimado, unidad } },
 *           residuos: { total, valorizado, porcentajeValorizado }, huella: { porFuente, total, unidad },
 *           porPersona, porDiaHabil, poblacion, diasHabiles, registros }
 */
export function obtenerResumen(filtros) {
  return api.get('/indicadores/resumen', { params: filtros })
}

/**
 * RF15 · Serie para las gráficas de tendencia (medido vs. estimado), lista para Chart.js.
 *   GET /api/indicadores/tendencias?desde=2026-01&hasta=2026-12
 *   200 → { etiquetas: [...], series: { agua: { medido: [], estimado: [], unidad }, ...,
 *           huella: { total: [] }, porcentajeValorizado: [] }, periodos: [...] }
 */
export function obtenerTendencias(filtros) {
  return api.get('/indicadores/tendencias', { params: filtros })
}

/**
 * RF16 · Comparar periodos ({ periodos: '4,5' }) o áreas ({ areas: '1,2', periodo: 5 }).
 * El primer elemento es la base de la variación.
 *   200 → { modo, base, columnas: [{ etiqueta, absoluto, porPersona, porDiaHabil, porcentajeValorizado,
 *           variacionVsBase: { absoluto|porPersona|porDiaHabil: { agua: { diferencia, porcentaje }, ... } } }] }
 */
export function compararIndicadores(filtros) {
  return api.get('/indicadores/comparar', { params: filtros })
}

/** RF14 · Huella por fuente.  GET /api/huella?periodo=3 → { porFuente, total, unidad, periodos } */
export function obtenerHuella(filtros) {
  return api.get('/huella', { params: filtros })
}

/** RF14 · Recalcular la huella (admin, tras cambiar un factor).  POST /api/huella/recalcular → { recalculados } */
export function recalcularHuella(periodo) {
  return api.post('/huella/recalcular', periodo ? { periodo } : {})
}

/**
 * RF19 · Recomendaciones ya ordenadas por prioridad.
 *   GET /api/recomendaciones?periodo=6&rubro=agua
 *   200 → [{ id, rubro, recurso, titulo, descripcion, criterioPrioridad, metaEnRojo, aumentoPorcentaje, motivo }]
 */
export function listarRecomendaciones(filtros = {}) {
  return api.get('/recomendaciones', { params: filtros })
}

/** RF20 · Indicadores PIECC-IPN del trimestre.  GET /api/reportes/piecc?anio=2026&trimestre=1 */
export function obtenerIndicadoresPiecc(anio, trimestre) {
  return api.get('/reportes/piecc', { params: { anio, trimestre } })
}

/** Descarga un archivo del backend con el token de sesión y abre el diálogo de guardar. */
async function descargar(ruta, params, nombrePorDefecto) {
  const url = new URL(BASE_URL + ruta, window.location.origin)
  Object.entries(params ?? {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, v)
  })
  const headers = {}
  const token = leerSesion()?.token
  if (token) headers.Authorization = `Bearer ${token}`

  const respuesta = await fetch(url, { headers })
  if (!respuesta.ok) {
    const datos = await respuesta.json().catch(() => null)
    throw new ApiError(datos?.mensaje ?? `Error ${respuesta.status}`, respuesta.status, datos)
  }
  const nombre =
    /filename="([^"]+)"/.exec(respuesta.headers.get('Content-Disposition') ?? '')?.[1] ??
    nombrePorDefecto
  const enlace = document.createElement('a')
  enlace.href = URL.createObjectURL(await respuesta.blob())
  enlace.download = nombre
  enlace.click()
  URL.revokeObjectURL(enlace.href)
}

/** RF20 · Reporte PDF de un periodo ({ periodo }) o trimestral PIECC-IPN ({ anio, trimestre }). */
export function descargarReportePdf(filtros) {
  return descargar('/reportes/pdf', filtros, 'ecocampus_reporte.pdf')
}

/** RF21 · Exportar los registros de un periodo a CSV (solo administrador). */
export function exportarCsv(periodo) {
  return descargar('/exportar/csv', { periodo }, 'ecocampus_registros.csv')
}
