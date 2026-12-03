import { api, USE_MOCKS, respuestaMock } from './api'
import { CATALOGO_ELECTRICIDAD_MOCK } from '@/mocks/catalogos'

/**
 * Lo necesario para capturar electricidad: medidores (lectura directa), áreas
 * (estimación proxy), su rango esperado de kWh y el factor de emisión vigente.
 *
 *   GET /api/catalogos/electricidad
 *   200 → {
 *     "medidores": [{ "id", "nombre", "rangoKwh": { "min", "max" } }],
 *     "areas":     [{ "id", "nombre", "rangoKwh": { "min", "max" } }],
 *     "factor":    { "valor": 0.444, "unidad": "kg CO₂e/kWh", "fuente": "...", "vigenteDesde": "AAAA-MM-DD" }
 *   }
 */
export async function obtenerCatalogoElectricidad() {
  if (USE_MOCKS) return respuestaMock(CATALOGO_ELECTRICIDAD_MOCK)
  return api.get('/catalogos/electricidad')
}
