/** Tipos de periodo de registro. La clave es la que viaja al backend. */
export const TIPOS_PERIODO = Object.freeze({
  mensual: 'Mensual',
  trimestral: 'Trimestral',
  semestral: 'Semestral',
})

/** Duración máxima (en días naturales) de cada tipo. El backend aplica la misma regla. */
export const DURACION_MAXIMA_DIAS = Object.freeze({
  mensual: 31,
  trimestral: 92,
  semestral: 184,
})

export const ESTADOS_PERIODO = Object.freeze({
  abierto: { etiqueta: 'Abierto', clase: 'badge badge-success' },
  cerrado: { etiqueta: 'Cerrado', clase: 'badge badge-neutral' },
})

/** Tipo de ingreso de un registro (RF7-RF9): lectura directa o estimación proxy. */
export const TIPOS_INGRESO = Object.freeze({
  medido: { etiqueta: 'Medido', clase: 'badge badge-success' },
  estimado: { etiqueta: 'Estimado', clase: 'badge badge-warning' },
})
