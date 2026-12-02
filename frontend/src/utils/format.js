/** Funciones para mostrar datos con formato de México (es-MX). */

const LOCALE = 'es-MX'

/** 41200 → "41,200"   |   formatearNumero(52, 1) → "52.0" */
export function formatearNumero(valor, decimales = 0) {
  return new Intl.NumberFormat(LOCALE, {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
  }).format(valor)
}

/** "2026-10" → "Oct 2026" */
export function formatearMesCorto(anioMes) {
  const texto = new Intl.DateTimeFormat(LOCALE, { month: 'short', year: 'numeric' })
    .format(aFecha(anioMes))
    .replace('.', '')
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

/** "2026-10" → "octubre de 2026" */
export function formatearMesLargo(anioMes) {
  return new Intl.DateTimeFormat(LOCALE, { month: 'long', year: 'numeric' }).format(aFecha(anioMes))
}

/** Mes relativo a hoy en formato "AAAA-MM" (el que usa <input type="month">). mesRelativo(-1) → mes pasado */
export function mesRelativo(desplazamiento = 0) {
  const hoy = new Date()
  const fecha = new Date(hoy.getFullYear(), hoy.getMonth() + desplazamiento, 1)
  return `${fecha.getFullYear()}-${String(fecha.getMonth() + 1).padStart(2, '0')}`
}

/** "Dra. Patricia Vega" → "PV" (ignora títulos como Dra., Ing., Lic.) */
export function obtenerIniciales(nombre = '') {
  return nombre
    .split(/\s+/)
    .filter((palabra) => palabra && !palabra.endsWith('.'))
    .slice(0, 2)
    .map((palabra) => palabra[0].toUpperCase())
    .join('')
}

/** "2026-08-31" → "31 ago 2026" (fecha sin hora; no cambia de día por la zona horaria) */
export function formatearFecha(fechaIso) {
  const [anio, mes, dia] = fechaIso.split('-').map(Number)
  return new Intl.DateTimeFormat(LOCALE, { day: '2-digit', month: 'short', year: 'numeric' })
    .format(new Date(anio, mes - 1, dia))
    .replace(/\./g, '')
}

/** "2026-10-03T15:20:00" (UTC, como lo guarda el servidor) → fecha y hora en la zona del usuario */
export function formatearFechaHora(fechaIsoUtc) {
  if (!fechaIsoUtc) return '—'
  const conZona = /(Z|[+-]\d{2}:?\d{2})$/.test(fechaIsoUtc) ? fechaIsoUtc : `${fechaIsoUtc}Z`
  return new Intl.DateTimeFormat(LOCALE, { dateStyle: 'medium', timeStyle: 'short' }).format(
    new Date(conZona),
  )
}

// "2026-10" → Date del día 1 de ese mes (en hora local, para no brincar de mes por zona horaria)
function aFecha(anioMes) {
  const [anio, mes] = anioMes.split('-').map(Number)
  return new Date(anio, mes - 1, 1)
}
