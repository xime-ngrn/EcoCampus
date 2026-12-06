/**
 * Store de sesión (Pinia). Úsalo en cualquier componente:
 *
 *   import { useAuthStore } from '@/stores/auth'
 *   const auth = useAuthStore()
 *   auth.usuario?.nombre   auth.rol   auth.isAuthenticated   auth.logout()
 */
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import * as authService from '@/services/authService'
import { borrarSesion, guardarSesion, leerSesion } from '@/utils/session'

export const useAuthStore = defineStore('auth', () => {
  const sesionGuardada = leerSesion()
  const token = ref(sesionGuardada?.token ?? null)
  const usuario = ref(sesionGuardada?.usuario ?? null)

  const isAuthenticated = computed(() => Boolean(token.value))
  const rol = computed(() => usuario.value?.rol ?? null)

  async function login(correo, password) {
    const datos = await authService.login(correo, password)
    token.value = datos.token
    usuario.value = datos.usuario
    guardarSesion(datos)
  }

  /**
   * Cierra la sesión (RF2). Primero revoca el token en el servidor y SIEMPRE limpia la sesión
   * local, aunque el servidor no responda. Devuelve { confirmada }: false si no se pudo
   * confirmar la revocación (el token seguiría válido hasta que expire).
   */
  async function logout() {
    let confirmada = true
    try {
      await authService.logout() // debe ir antes de borrar el token: lo necesita para autenticarse
    } catch (error) {
      confirmada = error.status === 401 // 401 = el token ya no servía, nada que revocar
    }
    token.value = null
    usuario.value = null
    borrarSesion()
    return { confirmada }
  }

  return { token, usuario, isAuthenticated, rol, login, logout }
})
