/**
 * Módulo 6 · Analítica, huella de carbono y reportes (RF14, RF15, RF16, RF19, RF20, RF21).
 * Contratos completos en backend/app/routes/analitica.py y backend/app/routes/reportes.py.
 *
 * Selección de periodos (en todos los endpoints de indicadores):
 *   { periodo: 3 }  ·  { periodos: '1,2,3' }  ·  { desde: '2026-01', hasta: '2026-03' }
 *   Opcional: { area: 2 }
 */
import { api, guardarArchivo } from './api'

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

/** Descarga un archivo con la sesión (api.descargar) y abre el diálogo de guardar. */
async function descargar(ruta, params) {
  guardarArchivo(await api.descargar(ruta, { params }))
}

/** RF20 · Reporte PDF de un periodo ({ periodo }) o trimestral PIECC-IPN ({ anio, trimestre }). */
export function descargarReportePdf(filtros) {
  return descargar('/reportes/pdf', filtros)
}

/**
 * Exporta los registros de un periodo a CSV (solo administrador). El Excel de RF21 está en
 * exportacionesService.exportarRegistrosExcel().
 */
export function exportarCsv(periodo) {
  return descargar('/exportar/csv', { periodo })
}
