/** Metas de reducción (RF17, RF18). Las claves son las que viajan al backend. */

/**
 * Semáforo de avance (RF18): verde ≥ 100 %, amarillo 50–99 %, rojo < 50 %.
 *   Avance = (base − actual) / (base − objetivo) × 100   (lo calcula el backend)
 */
export const SEMAFOROS = Object.freeze({
  verde: { etiqueta: 'Verde', clase: 'badge badge-success', color: 'var(--color-success)' },
  amarillo: { etiqueta: 'Amarillo', clase: 'badge badge-warning', color: 'var(--color-warning)' },
  rojo: { etiqueta: 'Rojo', clase: 'badge badge-danger', color: 'var(--color-danger)' },
})

/** Meta cuyo periodo objetivo todavía no tiene registros: no hay avance que medir. */
export const SIN_DATOS = Object.freeze({ etiqueta: 'Sin registros', clase: 'badge badge-neutral' })

export const ESTADOS_META = Object.freeze({
  activa: { etiqueta: 'Activa', clase: 'badge badge-info' },
  cumplida: { etiqueta: 'Cumplida', clase: 'badge badge-success' },
  cancelada: { etiqueta: 'Cancelada', clase: 'badge badge-neutral' },
})
