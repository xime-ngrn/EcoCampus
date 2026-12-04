import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { FACTORES_MOCK, RECURSOS_MOCK } from '@/mocks/factores'

// En modo mocks solo se consultan datos; registrar o cambiar factores necesita el backend
const soloConBackend = () =>
  respuestaMock(null, {
    error: new ApiError('En modo mocks no se pueden modificar factores; usa el backend.', 503),
  })

/**
 * Forma de un factor en todas las respuestas (RF6):
 *   { "id", "recursoId", "recurso": "ELECTRICIDAD", "unidadMedida": "kWh", "valor": 0.444,
 *     "unidad": "kg CO2e/kWh", "alcance": "ALCANCE_1"|"ALCANCE_2"|"ALCANCE_3", "fuente",
 *     "vigenteDesde": "AAAA-MM-DD", "vigenteHasta": "AAAA-MM-DD" | null, "esVigente",
 *     "parametrosProxy": { ... } | null }
 *
 * Errores: { "mensaje", "errores"?: { "<campo>": "texto" } }
 */

/**
 * Lista factores vigentes e historial (por recurso, del más reciente al más antiguo).
 * Cualquier usuario con sesión.
 *
 *   GET /api/factores?recursoId=1&vigente=true|false   (ambos opcionales)
 *   200 → [factor]
 */
export async function listarFactores({ recursoId, vigente } = {}) {
  if (USE_MOCKS) {
    return respuestaMock(
      FACTORES_MOCK.filter(
        (f) =>
          (!recursoId || f.recursoId === recursoId) &&
          (vigente === undefined || f.esVigente === vigente),
      ),
    )
  }
  return api.get('/factores', { params: { recursoId, vigente } })
}

/**
 * Catálogo de recursos con su unidad y rango de validación. Cualquier usuario con sesión.
 *
 *   GET /api/factores/recursos
 *   200 → [{ "id", "nombre", "categoriaCircular", "unidadMedida", "rangoMin", "rangoMax" }]
 */
export async function listarRecursos() {
  if (USE_MOCKS) return respuestaMock(RECURSOS_MOCK)
  return api.get('/factores/recursos')
}

/**
 * Factor vigente de un recurso (para las pantallas de captura).
 *
 *   GET /api/factores/recurso/:idRecurso/vigente
 *   200 → factor + "recursoDetalle" · 404 → el recurso no existe o no tiene factor vigente
 */
export async function obtenerFactorVigente(idRecurso) {
  if (USE_MOCKS) {
    const factor = FACTORES_MOCK.find((f) => f.recursoId === idRecurso && f.esVigente)
    if (!factor) {
      return respuestaMock(null, {
        error: new ApiError('El recurso no tiene factor vigente.', 404),
      })
    }
    const recursoDetalle = RECURSOS_MOCK.find((r) => r.id === idRecurso)
    return respuestaMock({ ...factor, recursoDetalle })
  }
  return api.get(`/factores/recurso/${idRecurso}/vigente`)
}

/**
 * Registra un factor nuevo. El vigente del mismo recurso pasa al historial (vigente hasta el
 * día anterior). Solo Administrador.
 *
 *   POST /api/factores
 *   Body: { "recursoId", "valor", "unidad", "alcance", "fuente", "vigenteDesde": "AAAA-MM-DD"
 *           (hoy o antes, y posterior al inicio del vigente), "parametrosProxy"?: { ... } }
 *   201 → factor · 422 → datos inválidos · 409 → la vigencia se encima con el historial
 */
export async function crearFactor(datos) {
  if (USE_MOCKS) return soloConBackend()
  return api.post('/factores', datos)
}

/**
 * Edita valor, unidad, alcance, fuente y parámetros proxy de un factor VIGENTE que todavía no
 * se usa en la huella de carbono (el recurso y la vigencia no cambian). Solo Administrador.
 *
 *   PUT /api/factores/:id      Body: { "valor", "unidad", "alcance", "fuente", "parametrosProxy"? }
 *   200 → factor · 404 · 409 → está en el historial o ya se usó en cálculos · 422
 */
export async function editarFactor(idFactor, datos) {
  if (USE_MOCKS) return soloConBackend()
  return api.put(`/factores/${idFactor}`, datos)
}

/**
 * Desactiva un factor vigente (su vigencia termina ayer) sin borrarlo. Solo Administrador.
 *
 *   PATCH /api/factores/:id/desactivar      200 → factor · 404 · 409 → ya estaba desactivado
 */
export async function desactivarFactor(idFactor) {
  if (USE_MOCKS) return soloConBackend()
  return api.patch(`/factores/${idFactor}/desactivar`)
}

/**
 * Reactiva un factor: crea uno NUEVO, vigente desde hoy, con los mismos valores (el original se
 * queda en el historial). Solo Administrador.
 *
 *   POST /api/factores/:id/reactivar
 *   201 → factor nuevo + "factorOrigenId" · 409 → ya hay uno vigente o se encima con el historial
 */
export async function reactivarFactor(idFactor) {
  if (USE_MOCKS) return soloConBackend()
  return api.post(`/factores/${idFactor}/reactivar`)
}
