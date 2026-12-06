/** Constantes de la captura de consumo eléctrico (RF8). */

/** Formas de obtener los kWh. La clave es la que viaja al backend. */
export const TIPOS_INGRESO = Object.freeze({
  lectura: {
    etiqueta: 'Lectura directa',
    descripcion: 'Tomo los kWh del recibo de CFE o del medidor.',
  },
  estimacion: {
    etiqueta: 'Estimación proxy',
    descripcion: 'Calculo los kWh con el inventario de equipos del área.',
  },
})

export const EQUIPOS_ELECTRICOS = Object.freeze([
  { id: 'pc', nombre: 'Computadora de escritorio', potenciaW: 150 },
  { id: 'laptop', nombre: 'Laptop', potenciaW: 60 },
  { id: 'monitor', nombre: 'Monitor', potenciaW: 30 },
  { id: 'proyector', nombre: 'Proyector', potenciaW: 250 },
  { id: 'led', nombre: 'Luminaria LED (tubo)', potenciaW: 18 },
  { id: 'fluorescente', nombre: 'Luminaria fluorescente (tubo T8)', potenciaW: 32 },
  { id: 'minisplit', nombre: 'Aire acondicionado (minisplit 1 ton)', potenciaW: 1100 },
  { id: 'impresora', nombre: 'Impresora láser', potenciaW: 400 },
  { id: 'refrigerador', nombre: 'Refrigerador', potenciaW: 150 },
  { id: 'otro', nombre: 'Otro (especificar)', potenciaW: null },
])

export const LIMITES_ELECTRICIDAD = Object.freeze({
  kwhMax: 1_000_000,
  cantidadMax: 1000,
  potenciaMaxW: 20_000,
  horasMax: 24,
  equiposMax: 50,
  observacionesMax: 500,
})
