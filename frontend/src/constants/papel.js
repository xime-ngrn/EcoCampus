/** Constantes de la captura de consumo de papel (RF9). Las claves son las que viajan al backend. */

/** Unidades de captura. Las resmas se convierten a kg con el peso configurado en RF6. */
export const UNIDADES_PAPEL = Object.freeze({
  kg: {
    etiqueta: 'Kilogramos',
    descripcion: 'Peso en báscula o el que indica la factura.',
  },
  resmas: {
    etiqueta: 'Resmas',
    descripcion: 'Paquetes carta de 500 hojas de 75 g/m². Se convierten a kg.',
  },
})

/** De dónde sale el dato. */
export const FUENTES_PAPEL = Object.freeze({
  compras: { etiqueta: 'Compras', descripcion: 'Facturas o pedidos del periodo' },
  almacen: { etiqueta: 'Almacén', descripcion: 'Salidas del almacén al área' },
  contador: { etiqueta: 'Contador de impresiones', descripcion: 'Reporte de los equipos' },
})

/** Resma carta de 75 g/m² (RF9). Solo si el catálogo no trae el peso configurado. */
export const KG_POR_RESMA_DEFECTO = 2.26

/** Los mismos límites que backend/app/services/consumo_papel.py */
export const LIMITES_PAPEL = Object.freeze({
  kgMax: 100_000,
  resmasMax: 40_000,
  observacionesMax: 500,
})
