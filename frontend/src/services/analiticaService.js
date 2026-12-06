/**
 * Módulo 6 · Analítica, huella de carbono y reportes (RF14, RF15, RF16, RF19, RF20, RF21).
 * Contratos completos en backend/app/routes/analitica.py y backend/app/routes/reportes.py.
 *
 * Selección de periodos (en todos los endpoints de indicadores):
 *   { periodo: 3 }  ·  { periodos: '1,2,3' }  ·  { desde: '2026-01', hasta: '2026-03' }
 *   Opcional: { area: 2 }
 *
 * Con VITE_USE_MOCKS=true responden los datos de src/mocks/analitica.js (misma forma).
 */
import { api, ApiError, guardarArchivo, respuestaMock, USE_MOCKS } from './api'
import {
  compararMock,
  huellaMock,
  periodosDe,
  pieccMock,
  recomendacionesMock,
  resumenMock,
  tendenciasMock,
} from '@/mocks/analitica'

const sinPeriodosMock = () =>
  respuestaMock(null, { error: new ApiError('No hay periodos en el rango indicado.', 404) })

/**
 * RF15 · Totales del dashboard.
 *   GET /api/indicadores/resumen?periodo=3
 *   200 → { periodos, totales: { agua|electricidad|papel|residuos: { total, medido, estimado, unidad } },
 *           residuos: { total, valorizado, porcentajeValorizado }, huella: { porFuente, total, unidad },
 *           porPersona, porDiaHabil, poblacion, diasHabiles, registros }
 */
export function obtenerResumen(filtros) {
  if (USE_MOCKS)
    return periodosDe(filtros).length ? respuestaMock(resumenMock(filtros)) : sinPeriodosMock()
  return api.get('/indicadores/resumen', { params: filtros })
}

/**
 * RF15 · Serie por periodo (orden cronológico) para las gráficas de tendencia (medido vs. estimado).
 *   GET /api/indicadores/tendencias?periodos=1,2,3
 *   200 → { etiquetas: [...], series: { agua: { medido: [], estimado: [], unidad }, ...,
 *           huella: { total: [], unidad }, porcentajeValorizado: [] },
 *           periodos: [{ periodo, totales, residuos, huella, porPersona, porDiaHabil, registros, ... }] }
 */
export function obtenerTendencias(filtros) {
  if (USE_MOCKS)
    return periodosDe(filtros).length ? respuestaMock(tendenciasMock(filtros)) : sinPeriodosMock()
  return api.get('/indicadores/tendencias', { params: filtros })
}

/**
 * RF16 · Comparar periodos ({ periodos: '4,5' }) o áreas ({ areas: '1,2', periodo: 5 }).
 * El primer elemento es la base de la variación. Administrador y Directivo.
 *   200 → { modo, base, columnas: [{ etiqueta, absoluto, porPersona, porDiaHabil, porcentajeValorizado,
 *           variacionVsBase: { absoluto|porPersona|porDiaHabil: { agua: { diferencia, porcentaje }, ... } } }] }
 */
export function compararIndicadores(filtros) {
  if (USE_MOCKS) return respuestaMock(compararMock(filtros))
  return api.get('/indicadores/comparar', { params: filtros })
}

/** RF14 · Huella por fuente.  GET /api/huella?periodo=3 → { porFuente, total, unidad, periodos } */
export function obtenerHuella(filtros) {
  if (USE_MOCKS)
    return periodosDe(filtros).length ? respuestaMock(huellaMock(filtros)) : sinPeriodosMock()
  return api.get('/huella', { params: filtros })
}

/** RF14 · Recalcular la huella (admin, tras cambiar un factor).  POST /api/huella/recalcular → { recalculados } */
export function recalcularHuella(periodo) {
  if (USE_MOCKS) return respuestaMock({ recalculados: 49 })
  return api.post('/huella/recalcular', periodo ? { periodo } : {})
}

/**
 * RF19 · Recomendaciones ya ordenadas por prioridad (sin periodo: el más reciente).
 *   GET /api/recomendaciones?periodo=6&rubro=agua
 *   200 → [{ id, rubro, recurso, titulo, descripcion, criterioPrioridad, metaEnRojo, aumentoPorcentaje, motivo }]
 */
export function listarRecomendaciones(filtros = {}) {
  if (USE_MOCKS) return respuestaMock(recomendacionesMock(filtros))
  return api.get('/recomendaciones', { params: filtros })
}

/**
 * RF20 · Indicadores PIECC-IPN del trimestre contra el mismo trimestre de la línea base (2025).
 *   GET /api/reportes/piecc?anio=2026&trimestre=1
 *   200 → { anio, trimestre, anioBase, periodos, periodosBase,
 *           indicadores: [{ clave, indicador, unidad, valor, lineaBase, variacionPorcentaje, estado }] }
 *   404 → no hay periodos en ese trimestre
 */
export function obtenerIndicadoresPiecc(anio, trimestre) {
  if (USE_MOCKS) {
    const datos = pieccMock(Number(anio), Number(trimestre))
    if (datos) return respuestaMock(datos)
    return respuestaMock(null, {
      error: new ApiError(
        `No hay periodos registrados en el trimestre ${trimestre} de ${anio}.`,
        404,
      ),
    })
  }
  return api.get('/reportes/piecc', { params: { anio, trimestre } })
}

/** Descarga un archivo con la sesión, abre el diálogo de guardar y devuelve { blob, nombre }. */
async function descargar(ruta, params) {
  const archivo = await api.descargar(ruta, { params })
  guardarArchivo(archivo)
  return archivo
}

/**
 * RF20 · Reporte PDF de un periodo ({ periodo }) o trimestral PIECC-IPN ({ anio, trimestre }).
 * Administrador y Directivo. Devuelve { blob, nombre } (ya se abrió el diálogo de guardar).
 */
export async function descargarReportePdf(filtros) {
  if (USE_MOCKS) {
    const blob = new Blob(['Modo mocks: el PDF lo genera el backend.'], { type: 'text/plain' })
    const archivo = { blob, nombre: 'ecocampus_reporte_mock.txt' }
    await respuestaMock(null)
    guardarArchivo(archivo)
    return archivo
  }
  return descargar('/reportes/pdf', filtros)
}

/**
 * Exporta los registros de un periodo a CSV (solo administrador). El Excel de RF21 está en
 * exportacionesService.exportarRegistrosExcel().
 */
export function exportarCsv(periodo) {
  return descargar('/exportar/csv', { periodo })
}
