
import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { REGISTROS_MOCK } from '@/mocks/registros'
import { FACTORES_MOCK, RECURSOS_MOCK } from '@/mocks/factores'
import { PERIODOS_MOCK } from '@/mocks/periodos'
import { AREAS_MOCK } from '@/mocks/areas'

// Copia local para que los cambios en mocks persistan mientras no recargues la página.
let registrosMock = structuredClone(REGISTROS_MOCK)

/**
 * Obtiene los recursos disponibles para registrar consumos.
 * GET /api/registros/recursos
 */
export async function listarRecursos() {
  if (USE_MOCKS) return respuestaMock(RECURSOS_MOCK)

  return api.get('/registros/recursos')
}

/**
 * Obtiene las áreas o edificios disponibles.
 * GET /api/registros/areas
 */
export async function listarAreas() {
  if (USE_MOCKS) return respuestaMock(AREAS_MOCK)

  return api.get('/registros/areas')
}

/**
 * Obtiene los periodos que permiten capturar registros.
 * GET /api/registros/periodos-abiertos
 */
export async function listarPeriodosAbiertos() {
  if (USE_MOCKS) {
    const periodosAbiertos = PERIODOS_MOCK.filter(
      (periodo) => periodo.estado?.toLowerCase() === 'abierto',
    )

    return respuestaMock(periodosAbiertos)
  }

  return api.get('/registros/periodos-abiertos')
}

/**
 * Registra un consumo de agua.
 *
 * Body:
 * {
 *   periodoId: 4,
 *   recursoId: 2,
 *   areaId: 1,
 *   metodo: 'LECTURA_DIRECTA',
 *   lecturaInicial: 1250,
 *   lecturaFinal: 1280,
 *   observaciones: ''
 * }
 *
 * Para proxy:
 * {
 *   periodoId: 4,
 *   recursoId: 2,
 *   areaId: 1,
 *   metodo: 'PROXY',
 *   observaciones: ''
 * }
 *
 * POST /api/registros
 */
export async function registrarConsumoAgua(datos) {
  if (!USE_MOCKS) {
    return api.post('/registros', datos)
  }

  const periodo = PERIODOS_MOCK.find(
    (p) => p.id === Number(datos.periodoId),
  )

  if (!periodo || periodo.estado?.toLowerCase() !== 'abierto') {
    return respuestaMock(null, {
      error: new ApiError('El periodo no existe o está cerrado.', 409),
    })
  }

  const recurso = RECURSOS_MOCK.find(
    (r) => r.id === Number(datos.recursoId),
  )

  if (!recurso || recurso.nombre !== 'AGUA') {
    return respuestaMock(null, {
      error: new ApiError('El recurso seleccionado no es válido para RF7.', 422),
    })
  }

  const area = AREAS_MOCK.find(
    (a) => a.id === Number(datos.areaId),
  )

  if (!area) {
    return respuestaMock(null, {
      error: new ApiError('Selecciona un área válida.', 422),
    })
  }

  const metodo = datos.metodo?.toUpperCase()

  let cantidad
  let variablesActividadProxy

  if (metodo === 'LECTURA_DIRECTA') {
    const lecturaInicial = Number(datos.lecturaInicial)
    const lecturaFinal = Number(datos.lecturaFinal)

    if (
      !Number.isFinite(lecturaInicial) ||
      !Number.isFinite(lecturaFinal) ||
      lecturaInicial < 0 ||
      lecturaFinal <= lecturaInicial
    ) {
      return respuestaMock(null, {
        error: new ApiError(
          'La lectura final debe ser mayor que la lectura inicial y ambas deben ser válidas.',
          422,
        ),
      })
    }

    cantidad = lecturaFinal - lecturaInicial

    variablesActividadProxy = {
      metodo_calculo: 'LECTURA_DIRECTA',
      lectura_inicial: lecturaInicial,
      lectura_final: lecturaFinal,
    }
  } else if (metodo === 'PROXY') {
    const factor = FACTORES_MOCK.find(
      (f) => f.recursoId === recurso.id && f.esVigente,
    )

    const parametros = factor?.parametrosProxy
    const dotacion = Number(parametros?.dotacion_litros_alumno_dia)
    const alumnos = Number(periodo.poblacionAlumnos)
    const diasHabiles = Number(periodo.diasHabiles)

    if (
      !Number.isFinite(dotacion) ||
      !Number.isFinite(alumnos) ||
      !Number.isFinite(diasHabiles) ||
      dotacion <= 0 ||
      alumnos <= 0 ||
      diasHabiles <= 0
    ) {
      return respuestaMock(null, {
        error: new ApiError(
          'No hay parámetros suficientes para calcular el consumo por proxy.',
          422,
        ),
      })
    }

    cantidad = (dotacion * alumnos * diasHabiles) / 1000

    variablesActividadProxy = {
      metodo_calculo: 'PROXY',
      dotacion_litros_alumno_dia: dotacion,
      poblacion: {
        alumnos,
      },
      dias_habiles: diasHabiles,
    }
  } else {
    return respuestaMock(null, {
      error: new ApiError('Selecciona un método de cálculo válido.', 422),
    })
  }

  // Validación del rango configurado para el recurso.
  if (
    cantidad < Number(recurso.rangoMin) ||
    cantidad > Number(recurso.rangoMax)
  ) {
    return respuestaMock(null, {
      error: new ApiError(
        `El consumo calculado (${cantidad.toFixed(2)} m³) está fuera del rango permitido (${recurso.rangoMin} a ${recurso.rangoMax} m³).`,
        422,
      ),
    })
  }

  const nuevoRegistro = {
    id: Date.now(),
    folio: null,
    tipo: 'agua',
    periodo: periodo.fechaInicio.slice(0, 7),
    periodoAbierto: true,
    area: area.nombre,
    cantidad: Number(cantidad.toFixed(2)),
    kgCO2e: null,
    validacion: 'valido',
    capturistaId: datos.capturistaId ?? null,
    capturista: datos.capturista ?? 'Usuario de prueba',
    evidenciaUrl: null,
    metodo,
    unidad: recurso.unidadMedida,
    variablesActividadProxy,
    observaciones: datos.observaciones ?? '',
  }

  registrosMock.unshift(nuevoRegistro)

  return respuestaMock(nuevoRegistro)
}

/**
 * Lista registros de consumo con filtros.
 *
 * GET /api/registros
 */
export async function listarRegistros(filtros = {}) {
  if (USE_MOCKS) {
    const { tipo, desde, hasta, capturistaId } = filtros

    const resultado = registrosMock.filter(
      (r) =>
        (!tipo || r.tipo === tipo) &&
        (!desde || r.periodo >= desde) &&
        (!hasta || r.periodo <= hasta) &&
        (!capturistaId || r.capturistaId === Number(capturistaId)),
    )

    return respuestaMock(resultado)
  }

  return api.get('/registros', { params: filtros })
}

/**
 * Elimina un registro (solo si su periodo sigue abierto).
 *
 * DELETE /api/registros/:id
 */
export async function eliminarRegistro(id) {
  if (USE_MOCKS) {
    const registro = registrosMock.find((r) => r.id === Number(id))

    if (!registro) {
      return respuestaMock(null, {
        error: new ApiError('El registro no existe.', 404),
      })
    }

    if (!registro.periodoAbierto) {
      return respuestaMock(null, {
        error: new ApiError('El periodo ya está cerrado.', 409),
      })
    }

    registrosMock = registrosMock.filter((r) => r.id !== Number(id))

    return respuestaMock(null)
  }

  return api.delete(`/registros/${id}`)
}
