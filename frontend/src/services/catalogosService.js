import { api, USE_MOCKS, respuestaMock } from './api'
import { AREAS_MOCK, CATALOGO_ELECTRICIDAD_MOCK, CATALOGO_PAPEL_MOCK } from '@/mocks/catalogos'

/**
 * Áreas y edificios del campus. Cualquier usuario con sesión.
 *
 *   GET /api/catalogos/areas
 *   200 → [{ "id", "nombre", "tipoEspacio" }]   (ordenadas por nombre)
 */
export async function listarAreas() {
  if (USE_MOCKS) return respuestaMock(AREAS_MOCK)
  return api.get('/catalogos/areas')
}

/**
 * Lo necesario para capturar electricidad (RF8): áreas (o medidores), rango esperado de kWh y
 * factor de emisión vigente.
 *
 *   GET /api/catalogos/electricidad
 *   200 → {
 *     "areas":    [{ "id", "nombre", "tipoEspacio" }],
 *     "rangoKwh": { "min": 100, "max": 80000 },
 *     "factor":   { "id", "valor": 0.444, "unidad": "kg CO2e/kWh", "fuente": "...", "vigenteDesde": "AAAA-MM-DD" }
 *   }
 *   503 → { "mensaje" }   (faltan el recurso o su factor vigente en los catálogos)
 */
export async function obtenerCatalogoElectricidad() {
  if (USE_MOCKS) return respuestaMock(CATALOGO_ELECTRICIDAD_MOCK)
  return api.get('/catalogos/electricidad')
}

/**
 * Lo necesario para capturar papel (RF9): áreas, rango esperado en kg, factor de emisión vigente
 * y peso de una resma (parámetro proxy del factor, RF6).
 *
 *   GET /api/catalogos/papel
 *   200 → { "areas": [...], "rangoKg": { "min": 1, "max": 2000 }, "factor": { ... }, "kgPorResma": 2.26 }
 *   503 → { "mensaje" }   (faltan el recurso o su factor vigente en los catálogos)
 */
export async function obtenerCatalogoPapel() {
  if (USE_MOCKS) return respuestaMock(CATALOGO_PAPEL_MOCK)
  return api.get('/catalogos/papel')
}
