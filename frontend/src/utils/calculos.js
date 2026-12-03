/** Cálculos generales que usan varias pantallas de captura y de indicadores. */

/** Emisiones (kg CO₂e) = consumo × factor de emisión vigente en el periodo. */
export function calcularEmisiones(consumo, factor) {
  return consumo * factor
}

/** Días naturales de un periodo, contando ambos extremos: ("2026-01-04", "2026-01-29") → 26 */
export function diasNaturales(fechaInicio, fechaFin) {
  const aDia = (iso) => {
    const [anio, mes, dia] = iso.split('-').map(Number)
    return Date.UTC(anio, mes - 1, dia) / 86_400_000
  }
  return aDia(fechaFin) - aDia(fechaInicio) + 1
}
