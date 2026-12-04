import { api, USE_MOCKS, respuestaMock } from './api'
import { HISTORIAL_MOCK } from '@/mocks/historial'

/**
 * Historial de registros (RF22), del más reciente al más antiguo y paginado en el servidor.
 * Roles: Administrador y Capturista.
 *
 *   GET /api/historial?tipo=agua&periodoId=4&tipoIngreso=medido&pagina=1&porPagina=10
 *   (todos los parámetros son opcionales)
 *   200 → { "items": [{ "id", "folio", "tipo", "recurso", "periodo": { "id", "nombre" },
 *                       "tipoIngreso", "cantidad", "unidad", "estado",
 *                       "capturista": { "id", "nombre" }, "fechaRegistro" }],
 *           "total", "pagina", "porPagina", "paginas" }
 *   (tipo: agua|electricidad|papel|residuos; tipoIngreso: medido|estimado;
 *    fechaRegistro: fecha y hora en UTC)
 */
export async function consultarHistorial({
  tipo,
  periodoId,
  tipoIngreso,
  pagina = 1,
  porPagina = 10,
} = {}) {
  if (USE_MOCKS) {
    const filtrados = HISTORIAL_MOCK.filter(
      (r) =>
        (!tipo || r.tipo === tipo) &&
        (!periodoId || r.periodo.id === Number(periodoId)) &&
        (!tipoIngreso || r.tipoIngreso === tipoIngreso),
    )
    return respuestaMock({
      items: filtrados.slice((pagina - 1) * porPagina, pagina * porPagina),
      total: filtrados.length,
      pagina,
      porPagina,
      paginas: Math.max(1, Math.ceil(filtrados.length / porPagina)),
    })
  }
  return api.get('/historial', { params: { tipo, periodoId, tipoIngreso, pagina, porPagina } })
}
