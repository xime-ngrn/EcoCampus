import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { MOCK_PASSWORD, USUARIOS_MOCK } from '@/mocks/usuarios'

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

export async function logout() {
  if (USE_MOCKS) {
    return respuestaMock({ mensaje: 'Sesión cerrada.' })
  }
  return api.post('/auth/logout')
}

export async function solicitarRecuperacion(correo) {
  if (USE_MOCKS) {
    return respuestaMock({
      mensaje: 'Si el correo está registrado, recibirás un enlace válido por 30 minutos.',
      codigo: '123456',
    })
  }
  return api.post('/auth/recuperar', { correo })
}

export async function validarCodigoRecuperacion({ token, codigo }) {
  if (USE_MOCKS) {
    return respuestaMock({ mensaje: 'Código aceptado.', token: token || 'mock-reset-token' })
  }
  return api.post('/auth/validar-codigo', { token, codigo })
}

export async function restablecerContrasena({ token, codigo, nuevaContrasena }) {
  if (USE_MOCKS) {
    return respuestaMock({ mensaje: 'Tu contraseña se actualizó correctamente.' })
  }
  return api.post('/auth/restablecer', {
    token,
    codigo,
    nueva_contrasena: nuevaContrasena,
  })
}
