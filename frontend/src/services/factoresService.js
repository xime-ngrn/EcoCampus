
//import { api, USE_MOCKS, respuestaMock } from './api'

///temporal para poder consultar flask y ver los datos de la base de datos independientemente de mocks



import { api } from './api'

export async function listarFactores() {
  return api.get('/factores/')
}

export async function crearFactor(datos) {
  return api.post('/factores/', datos)
}

export async function editarFactor(idFactor, datos) {
  return api.put(`/factores/${idFactor}`, datos)
}

export async function desactivarFactor(idFactor) {
  return api.patch(`/factores/${idFactor}/desactivar`, {})
}

export async function reactivarFactor(idFactor) {
  return api.post(`/factores/${idFactor}/reactivar`, {})
}


/**
 * Consulta el factor vigente de un recurso.
 * @param {number} idRecurso - Identificador del recurso.
 */
export async function obtenerFactorVigente(idRecurso) {
  return api.get(`/factores/recurso/${idRecurso}/vigente`)
}


/*
// Lista los factores de emisión y conversión.
export async function listarFactores() {
  if (USE_MOCKS) {
    return respuestaMock({
      factores: [],
      total: 0,
    })
  }

  return api.get('/factores/')
}*/