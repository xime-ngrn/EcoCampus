import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { PERIODOS_MOCK } from '@/mocks/periodos'

// Copia local para que los cambios en modo mocks persistan mientras no recargues la página
let periodosMock = structuredClone(PERIODOS_MOCK)

const errorMock = (mensaje, status, errores) =>
  respuestaMock(null, {
    error: new ApiError(mensaje, status, errores ? { mensaje, errores } : null),
  })

/** Forma común de un periodo en todas las respuestas (ver `PERIODOS_MOCK`). */
function recalcular(periodo) {
  periodo.poblacionTotal =
    periodo.poblacionAlumnos + periodo.poblacionDocentes + periodo.poblacionPaae
  return periodo
}

function buscarTraslape(datos, excluirId) {
  return periodosMock.find(
    (p) => p.id !== excluirId && p.fechaInicio <= datos.fechaFin && p.fechaFin >= datos.fechaInicio,
  )
}

/**
 * Lista periodos, del más reciente al más antiguo. Cualquier usuario con sesión.
 *
 *   GET /api/periodos?estado=abierto&tipo=semestral   (ambos opcionales)
 *   200 → [{ "id", "nombre", "tipo", "fechaInicio", "fechaFin", "estado", "poblacionAlumnos",
 *            "poblacionDocentes", "poblacionPaae", "poblacionTotal", "diasHabiles" }]
 *   (fechas "AAAA-MM-DD"; tipo: mensual|trimestral|semestral; estado: abierto|cerrado)
 */
export async function listarPeriodos({ estado, tipo } = {}) {
  if (USE_MOCKS) {
    return respuestaMock(
      periodosMock.filter((p) => (!estado || p.estado === estado) && (!tipo || p.tipo === tipo)),
    )
  }
  return api.get('/periodos', { params: { estado, tipo } })
}

/**
 * Crea un periodo (siempre queda abierto). Solo Administrador.
 *
 *   POST /api/periodos
 *   Body: { "nombre", "tipo", "fechaInicio", "fechaFin", "poblacionAlumnos",
 *           "poblacionDocentes", "poblacionPaae", "diasHabiles" }
 *   201 → el periodo creado
 *   422 → { "mensaje", "errores": { "<campo>": "texto" } }   (datos incoherentes)
 *   409 → { "mensaje", "errores"? }                           (se traslapa o el nombre ya existe)
 */
export async function crearPeriodo(datos) {
  if (USE_MOCKS) {
    if (periodosMock.some((p) => p.nombre === datos.nombre)) {
      return errorMock('Ya existe un periodo con ese nombre.', 409, {
        nombre: 'Ya existe un periodo con ese nombre.',
      })
    }
    const traslape = buscarTraslape(datos)
    if (traslape) {
      return errorMock(`Las fechas se traslapan con el periodo «${traslape.nombre}».`, 409, {
        fechaInicio: 'Se traslapa con otro periodo.',
      })
    }
    const nuevo = recalcular({
      ...datos,
      id: Math.max(0, ...periodosMock.map((p) => p.id)) + 1,
      estado: 'abierto',
    })
    periodosMock = [nuevo, ...periodosMock].sort((a, b) =>
      b.fechaInicio.localeCompare(a.fechaInicio),
    )
    return respuestaMock(nuevo)
  }
  return api.post('/periodos', datos)
}

/**
 * Modifica un periodo ABIERTO. Solo Administrador. Basta con mandar los campos que cambian.
 *
 *   PUT /api/periodos/:id
 *   200 → el periodo actualizado
 *   409 → periodo cerrado, fechas que se traslapan, o fechas con registros ya capturados
 *   422 → { "mensaje", "errores": { "<campo>": "texto" } }
 */
export async function actualizarPeriodo(id, datos) {
  if (USE_MOCKS) {
    const periodo = periodosMock.find((p) => p.id === id)
    if (periodo?.estado !== 'abierto') {
      return errorMock('El periodo está cerrado. Ábrelo de nuevo para modificarlo.', 409)
    }
    const traslape = buscarTraslape({ ...periodo, ...datos }, id)
    if (traslape) {
      return errorMock(`Las fechas se traslapan con el periodo «${traslape.nombre}».`, 409, {
        fechaInicio: 'Se traslapa con otro periodo.',
      })
    }
    Object.assign(periodo, datos)
    return respuestaMock(recalcular(periodo))
  }
  return api.put(`/periodos/${id}`, datos)
}

/**
 * Abre un periodo cerrado. Solo Administrador.
 *
 *   POST /api/periodos/:id/abrir      200 → el periodo | 409 → ya estaba abierto
 */
export async function abrirPeriodo(id) {
  return cambiarEstado(id, 'abrir', 'abierto')
}

/**
 * Cierra un periodo: ya no se podrán capturar, editar ni eliminar registros en él. Solo Administrador.
 *
 *   POST /api/periodos/:id/cerrar     200 → el periodo | 409 → ya estaba cerrado
 */
export async function cerrarPeriodo(id) {
  return cambiarEstado(id, 'cerrar', 'cerrado')
}

async function cambiarEstado(id, accion, estadoNuevo) {
  if (USE_MOCKS) {
    const periodo = periodosMock.find((p) => p.id === id)
    if (!periodo || periodo.estado === estadoNuevo) {
      return errorMock(`El periodo ya está ${estadoNuevo}.`, 409)
    }
    periodo.estado = estadoNuevo
    return respuestaMock(periodo)
  }
  return api.post(`/periodos/${id}/${accion}`)
}
