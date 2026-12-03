/** Cálculos generales que usan varias pantallas de captura y de indicadores. */

/** Emisiones (kg CO₂e) = consumo × factor de emisión vigente en el periodo. */
export function calcularEmisiones(consumo, factor) {
  return consumo * factor
}

/** Días que tiene el mes: "2026-10" → 31 */
export function diasDelMes(anioMes) {
  const [anio, mes] = anioMes.split('-').map(Number)
  return new Date(anio, mes, 0).getDate()
}

/** Días hábiles (lunes a viernes) del mes: "2026-10" → 22. No descuenta días festivos. */
export function diasHabiles(anioMes) {
  const [anio, mes] = anioMes.split('-').map(Number)
  let total = 0
  for (let dia = 1; dia <= diasDelMes(anioMes); dia++) {
    const diaSemana = new Date(anio, mes - 1, dia).getDay()
    if (diaSemana !== 0 && diaSemana !== 6) total++
  }
  return total
}
