/** Metas de reducción (RF17, RF18). Las claves son las que viajan al backend. */

/** Semáforo de avance (RF18): verde ≥ 100 %, amarillo 50–99 %, rojo < 50 %. */
export const SEMAFOROS = Object.freeze({
  verde: { etiqueta: 'Verde', clase: 'badge badge-success' },
  amarillo: { etiqueta: 'Amarillo', clase: 'badge badge-warning' },
  rojo: { etiqueta: 'Rojo', clase: 'badge badge-danger' },
})

export const ESTADOS_META = Object.freeze({
  activa: { etiqueta: 'Activa', clase: 'badge badge-info' },
  cumplida: { etiqueta: 'Cumplida', clase: 'badge badge-success' },
  cancelada: { etiqueta: 'Cancelada', clase: 'badge badge-neutral' },
})
