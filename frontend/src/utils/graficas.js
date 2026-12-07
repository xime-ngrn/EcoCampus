/** Cálculos de las gráficas SVG (escalas y formas). Sin dependencias: el SVG lo arma Vue. */

/** Colores de las series en el orden validado (ver --serie-* en tokens.css). */
export const COLORES_SERIE = [
  'var(--serie-1)',
  'var(--serie-2)',
  'var(--serie-3)',
  'var(--serie-4)',
]

/**
 * Marcas "redondas" del eje: escalaNice(23_456) → { maximo: 25_000, marcas: [0, 5000, …, 25000] }.
 * Con todo en cero regresa una escala de 0 a 1 para que la gráfica no se colapse.
 */
export function escalaNice(maximo, cantidad = 4) {
  if (!(maximo > 0)) return { maximo: 1, marcas: [0, 1] }
  const crudo = maximo / cantidad
  const potencia = 10 ** Math.floor(Math.log10(crudo))
  const paso = [1, 2, 2.5, 5, 10].map((m) => m * potencia).find((p) => p >= crudo)
  const tope = Math.ceil(maximo / paso) * paso
  const marcas = []
  for (let v = 0; v <= tope + paso / 2; v += paso) marcas.push(Math.round(v * 1e6) / 1e6)
  return { maximo: tope, marcas }
}

/** Rectángulo con las esquinas de ARRIBA redondeadas (columna que crece desde la base). */
export function columnaRedondeada(x, y, ancho, alto, radio = 4) {
  if (alto <= 0) return ''
  const r = Math.min(radio, ancho / 2, alto)
  return [
    `M${x},${y + alto}`,
    `V${y + r}`,
    `Q${x},${y} ${x + r},${y}`,
    `H${x + ancho - r}`,
    `Q${x + ancho},${y} ${x + ancho},${y + r}`,
    `V${y + alto}`,
    'Z',
  ].join(' ')
}
