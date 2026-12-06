/**
 * Módulo 6 · Analítica (RF14-RF16, RF19, RF20). Etiquetas y unidades para mostrar; las claves son
 * las que manda el backend (backend/app/services/indicadores.py).
 */
import { TIPOS_REGISTRO } from './registros'

/** Rubros en el orden fijo de la app (también el orden de los colores de las gráficas). */
export const RUBROS = Object.freeze(['agua', 'electricidad', 'papel', 'residuos'])

/** Rubros + huella: lo que se puede comparar (RF16). */
export const METRICAS = Object.freeze({
  ...Object.fromEntries(
    RUBROS.map((r) => [
      r,
      { etiqueta: TIPOS_REGISTRO[r].etiqueta, unidad: TIPOS_REGISTRO[r].unidad },
    ]),
  ),
  huella: { etiqueta: 'Huella de carbono', unidad: 'kg CO₂e' },
})

/** Normalización de los comparativos (RF16). */
export const NORMALIZACIONES = Object.freeze({
  absoluto: { etiqueta: 'Absoluto', sufijo: '' },
  porPersona: { etiqueta: 'Por persona', sufijo: '/persona' },
  porDiaHabil: { etiqueta: 'Por día hábil', sufijo: '/día hábil' },
})

/** Impacto esperado de una buena práctica (criterioPrioridad, RF19). */
export const PRIORIDADES = Object.freeze({
  ALTO: { etiqueta: 'Impacto alto', clase: 'badge badge-info' },
  MEDIO: { etiqueta: 'Impacto medio', clase: 'badge badge-neutral' },
  BAJO: { etiqueta: 'Impacto bajo', clase: 'badge badge-neutral' },
})

/** Estado de un indicador PIECC-IPN contra la línea base (RF20). */
export const ESTADOS_PIECC = Object.freeze({
  Mejora: { clase: 'badge badge-success' },
  Empeora: { clase: 'badge badge-danger' },
  'Sin línea base': { clase: 'badge badge-neutral' },
})

export const TRIMESTRES = Object.freeze({
  1: 'T1 · enero a marzo',
  2: 'T2 · abril a junio',
  3: 'T3 · julio a septiembre',
  4: 'T4 · octubre a diciembre',
})

/** El backend escribe «kg CO2e»; en pantalla va con subíndice. */
export function unidadLegible(unidad = '') {
  return unidad.replace('CO2e', 'CO₂e')
}

const MESES =
  /(Enero|Febrero|Marzo|Abril|Mayo|Junio|Julio|Agosto|Septiembre|Octubre|Noviembre|Diciembre)/g

/** «Septiembre 2026» → «Sep 2026» (para el eje de las gráficas; el nombre completo va en el tooltip). */
export function nombreCorto(nombre = '') {
  return nombre.replace(MESES, (mes) => mes.slice(0, 3))
}
