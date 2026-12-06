import { api, USE_MOCKS, respuestaMock } from './api'

/**
 * RF21 · Exporta los registros de un periodo a Excel. Solo Administrador.
 *
 *   GET /api/exportaciones/registros?periodoId=4
 *   200 → archivo .xlsx (hojas «Registros» y «Periodo»); el encabezado X-Total-Registros dice
 *         cuántos registros trae
 *   404 → el periodo no existe · 422 → falta el periodo
 *
 * Devuelve { blob, nombre, total }. Para guardarlo: guardarArchivo() de services/api.js.
 */
export async function exportarRegistrosExcel(periodoId) {
  if (USE_MOCKS) {
    const blob = new Blob(['Modo mocks: el Excel lo genera el backend.'], { type: 'text/plain' })
    return respuestaMock(null).then(() => ({ blob, nombre: 'registros_mock.txt', total: 0 }))
  }
  const { blob, nombre, headers } = await api.descargar('/exportaciones/registros', {
    params: { periodoId },
  })
  return { blob, nombre, total: Number(headers.get('X-Total-Registros') ?? 0) }
}
