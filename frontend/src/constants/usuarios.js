/** Estados de una cuenta (RF4), como los entrega la API. */
export const ESTADOS_CUENTA = Object.freeze({
  activa: { etiqueta: 'Activa', clase: 'badge badge-success' },
  inactiva: { etiqueta: 'Inactiva', clase: 'badge badge-neutral' },
})

/** Política de contraseñas: la misma que valida el backend (auth_service.py). */
export const REGLAS_CONTRASENA = Object.freeze([
  { texto: 'Entre 8 y 72 caracteres', cumple: (p) => p.length >= 8 && p.length <= 72 },
  { texto: 'Al menos una mayúscula', cumple: (p) => /[A-Z]/.test(p) },
  { texto: 'Al menos un número', cumple: (p) => /\d/.test(p) },
])

export const cumplePoliticaContrasena = (password) =>
  REGLAS_CONTRASENA.every((regla) => regla.cumple(password))
