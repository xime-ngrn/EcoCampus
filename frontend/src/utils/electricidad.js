/** Lógica de la estimación proxy de consumo eléctrico (RF8). Funciones puras, sin Vue. */
import { EQUIPOS_ELECTRICOS, LIMITES_ELECTRICIDAD as LIMITES } from '@/constants/electricidad'
import { formatearNumero } from '@/utils/format'

let siguienteUid = 1

/** Fila vacía del inventario. `dias` = días de uso sugeridos (p. ej. los días hábiles del periodo). */
export function crearEquipo(dias = null) {
  return {
    uid: siguienteUid++, // solo para el :key de v-for, no se envía al backend
    tipo: '',
    descripcion: '',
    cantidad: null,
    potenciaW: null,
    horasDia: null,
    dias,
  }
}

/** kWh de una fila = cantidad × potencia (W) × horas/día × días / 1,000. Si falta un dato, 0. */
export function kwhDeEquipo({ cantidad, potenciaW, horasDia, dias }) {
  const valores = [cantidad, potenciaW, horasDia, dias].map(Number)
  if (valores.some((valor) => !Number.isFinite(valor) || valor <= 0)) return 0
  const [c, p, h, d] = valores
  return (c * p * h * d) / 1000
}

/** kWh = Σ (cantidad × potencia × horas × días) / 1,000 */
export function kwhEstimado(equipos) {
  return equipos.reduce((total, equipo) => total + kwhDeEquipo(equipo), 0)
}

/** Nombre para mostrar de una fila del inventario. */
export function nombreEquipo(equipo) {
  if (equipo.tipo === 'otro') return equipo.descripcion.trim() || 'Otro equipo'
  return EQUIPOS_ELECTRICOS.find((e) => e.id === equipo.tipo)?.nombre ?? 'Sin tipo'
}

/** Errores de una fila como { campo: 'mensaje' }. Objeto vacío = fila válida. */
export function validarEquipo(equipo, { diasMax = 31 } = {}) {
  const { tipo, descripcion, cantidad, potenciaW, horasDia, dias } = equipo
  const errores = {}

  if (!tipo) errores.tipo = 'elige el tipo de equipo'
  else if (tipo === 'otro' && !descripcion.trim()) errores.descripcion = 'describe el equipo'

  if (!Number.isInteger(cantidad) || cantidad < 1 || cantidad > LIMITES.cantidadMax) {
    errores.cantidad = `la cantidad debe ser un número entero de 1 a ${LIMITES.cantidadMax}`
  }
  if (!(potenciaW > 0 && potenciaW <= LIMITES.potenciaMaxW)) {
    errores.potenciaW = `la potencia debe ser mayor a 0 y máximo ${formatearNumero(LIMITES.potenciaMaxW)} W`
  }
  if (!(horasDia > 0 && horasDia <= LIMITES.horasMax)) {
    errores.horasDia = `las horas por día deben ser mayores a 0 y máximo ${LIMITES.horasMax}`
  }
  if (!Number.isInteger(dias) || dias < 1 || dias > diasMax) {
    errores.dias = `los días deben ser un número entero de 1 a ${diasMax}`
  }

  return errores
}
