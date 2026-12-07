/**
 * RF10 · Registrar residuos. Las categorías (con su clasificación, rango y destinos permitidos) y
 * los destinos vienen de GET /api/catalogos/residuos; aquí solo va cómo se muestran.
 */
export const CLASIFICACIONES = Object.freeze({
  APROVECHABLE: { etiqueta: 'Aprovechable', clase: 'badge-success', color: 'var(--color-primary)' },
  MANEJO_ESPECIAL: { etiqueta: 'Manejo especial', clase: 'badge-info', color: 'var(--color-info)' },
  NO_APROVECHABLE: {
    etiqueta: 'No aprovechable',
    clase: 'badge-neutral',
    color: 'var(--color-border-strong)',
  },
  PELIGROSO: { etiqueta: 'Peligroso', clase: 'badge-danger', color: 'var(--color-danger)' },
})

// Los mismos límites que backend/app/services/residuos.py
export const LIMITES_RESIDUOS = Object.freeze({
  lineasMax: 20,
  observacionesMax: 500,
  cantidadMax: 1_000_000,
})

// Kilos de composta por kilo de orgánicos (aproximado, como en el diseño: 160 kg → 64 kg)
export const RENDIMIENTO_COMPOSTA = 0.4
