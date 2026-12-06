import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { MOCK_PASSWORD, USUARIOS_MOCK } from '@/mocks/usuarios'

const MENSAJE_RECUPERACION =
  'Si el correo está registrado, recibirás un enlace y un código válidos por 30 minutos.'

/**
 * Inicia sesión (RF1).
 *
 * Contrato con el backend:
 *   POST /api/auth/login
 *   Body:          { "correo": "...", "password": "..." }
 *   200 →          { "token": "...", "expira_en": "ISO",
 *                    "usuario": { "id", "nombre", "correo", "rol", "area", "estado" } }
 *                  `rol` va en minúsculas: 'administrador' | 'capturista' | 'directivo'
 *   401 →          { "mensaje": "Correo o contraseña incorrectos." }
 *   403 →          { "mensaje": "La cuenta está inactiva o dada de baja." }
 */
export async function login(correo, password) {
  if (USE_MOCKS) {
    const usuario = USUARIOS_MOCK.find((u) => u.correo === correo)
    if (!usuario || password !== MOCK_PASSWORD) {
      return respuestaMock(null, {
        error: new ApiError('Correo o contraseña incorrectos.', 401),
      })
    }
    return respuestaMock({ token: `mock-token-${usuario.id}`, usuario })
  }

  return api.post('/auth/login', { correo, password })
}

/**
 * Cierra la sesión (RF2): el servidor revoca el token, que deja de servir en toda la API.
 *
 *   POST /api/auth/logout            (con el token de la sesión en Authorization)
 *   200 → { "mensaje": "Sesión cerrada correctamente." }
 *   401 → el token ya no era válido (vencido o ya cerrado)
 */
export async function logout() {
  if (USE_MOCKS) return respuestaMock(null, { retraso: 150 })
  return api.post('/auth/logout')
}

/**
 * RF3 · Paso 1: pide el correo de recuperación. Llega un enlace y un código de 6 dígitos.
 * La respuesta es la misma exista o no la cuenta, y NUNCA incluye el token ni el código.
 *
 *   POST /api/auth/recuperar
 *   Body: { "correo": "..." }
 *   200 → { "mensaje": "Si el correo está registrado, recibirás..." }
 *   400 → { "mensaje": "Ingresa un correo electrónico válido." }
 */
export async function solicitarRecuperacion(correo) {
  if (USE_MOCKS) return respuestaMock({ mensaje: MENSAJE_RECUPERACION })
  return api.post('/auth/recuperar', { correo })
}

/**
 * RF3 · Paso 2: valida el enlace del correo ({ token }) o el código escrito ({ correo, codigo }).
 * Con el código hay máximo 5 intentos; después hay que pedir uno nuevo.
 *
 *   POST /api/auth/validar-codigo
 *   Body: { "token": "..." }  ó  { "correo": "...", "codigo": "123456" }
 *   200 → { "mensaje": "...", "token": "..." }   (el token sirve para el paso 3)
 *   400 → { "mensaje": "El código no es correcto o ya expiró." }
 */
export async function validarCodigoRecuperacion({ token, correo, codigo }) {
  if (USE_MOCKS) {
    if (!token && codigo !== '123456') {
      return respuestaMock(null, {
        error: new ApiError('El código no es correcto o ya expiró. (Demo: usa 123456)', 400),
      })
    }
    return respuestaMock({ mensaje: 'Código aceptado.', token: token || 'mock-reset-token' })
  }
  return api.post('/auth/validar-codigo', token ? { token } : { correo, codigo })
}

/**
 * RF3 · Paso 3: guarda la contraseña nueva. La anterior y las sesiones abiertas dejan de servir.
 *
 *   POST /api/auth/restablecer
 *   Body: { "token": "...", "nueva_contrasena": "..." }
 *   200 → { "mensaje": "Tu contraseña se actualizó correctamente." }
 *   400 → { "mensaje": "El enlace no es válido o ya expiró..." | política de contraseña }
 */
export async function restablecerContrasena({ token, nuevaContrasena }) {
  if (USE_MOCKS) {
    return respuestaMock({ mensaje: 'Tu contraseña se actualizó correctamente.' })
  }
  return api.post('/auth/restablecer', { token, nueva_contrasena: nuevaContrasena })
}
