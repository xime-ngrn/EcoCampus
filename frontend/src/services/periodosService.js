import { api, USE_MOCKS, respuestaMock } from './api'
import { PERIODOS_ABIERTOS_MOCK } from '@/mocks/periodos'

/**
 * Periodos en los que el capturista puede registrar. Opcionalmente, solo los que
 * tienen habilitado cierto tipo de registro.
 *
 *   GET /api/periodos?estado=abierto&tipo=electricidad
 *   200 → [{ "id", "mes": "AAAA-MM", "cierre": "AAAA-MM-DD", "tipos": ["agua", "electricidad", ...] }]
 */
export async function listarPeriodosAbiertos({ tipo } = {}) {
  if (USE_MOCKS) {
    return respuestaMock(PERIODOS_ABIERTOS_MOCK.filter((p) => !tipo || p.tipos.includes(tipo)))
  }
  return api.get('/periodos', { params: { estado: 'abierto', tipo } })
}
