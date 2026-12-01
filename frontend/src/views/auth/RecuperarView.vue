<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  solicitarRecuperacion,
  validarCodigoRecuperacion,
  restablecerContrasena,
} from '@/services/authService'

const router = useRouter()
const paso = ref(1)
const correo = ref('')
const codigo = ref('')
const tokenReset = ref('')
const nuevaContrasena = ref('')
const confirmarContrasena = ref('')
const mensaje = ref('')
const error = ref('')
const cargando = ref(false)

const cumpleLongitud = computed(() => nuevaContrasena.value.length >= 8)
const cumpleMayuscula = computed(() => /[A-Z]/.test(nuevaContrasena.value))
const cumpleNumero = computed(() => /\d/.test(nuevaContrasena.value))
const coinciden = computed(
  () => nuevaContrasena.value.length > 0 && nuevaContrasena.value === confirmarContrasena.value,
)

async function enviarSolicitud() {
  error.value = ''
  cargando.value = true
  try {
    const res = await solicitarRecuperacion(correo.value)
    mensaje.value =
      res.mensaje || 'Si el correo está registrado, recibirás un enlace válido por 30 minutos.'
    if (res.token) tokenReset.value = res.token
    paso.value = 2
  } catch (e) {
    error.value = e.message || 'No se pudo procesar la solicitud.'
  } finally {
    cargando.value = false
  }
}

async function verificarCodigo() {
  error.value = ''
  cargando.value = true
  try {
    const res = await validarCodigoRecuperacion({ token: tokenReset.value, codigo: codigo.value })
    if (res.token) tokenReset.value = res.token
    paso.value = 3
  } catch (e) {
    error.value = e.message || 'El enlace o código no es válido o expiró.'
  } finally {
    cargando.value = false
  }
}

async function guardarNuevaContrasena() {
  error.value = ''
  if (!cumpleLongitud.value || !cumpleMayuscula.value || !cumpleNumero.value || !coinciden.value) {
    error.value = 'Verifica que la contraseña cumpla todos los requisitos y coincida.'
    return
  }
  cargando.value = true
  try {
    await restablecerContrasena({
      token: tokenReset.value,
      codigo: codigo.value,
      nuevaContrasena: nuevaContrasena.value,
    })
    router.push({ name: 'login' })
  } catch (e) {
    error.value = e.message || 'No se pudo actualizar la contraseña.'
  } finally {
    cargando.value = false
  }
}
</script>

<template>
  <div class="auth-card">
    <router-link to="/login">← Volver a iniciar sesión</router-link>
    <h1>Recuperar acceso a tu cuenta</h1>
    <p>Tres pasos: solicita el enlace, revisa tu correo y crea una contraseña nueva.</p>

    <p v-if="error" style="color: #b91c1c">{{ error }}</p>

    <form v-if="paso === 1" @submit.prevent="enviarSolicitud">
      <p><strong>Paso 1 de 3 · Solicita el enlace</strong></p>
      <label>Correo institucional</label>
      <input v-model="correo" type="email" placeholder="nombre@escuela.edu.mx" required />
      <button type="submit" :disabled="cargando">Enviar enlace</button>
    </form>

    <form v-else-if="paso === 2" @submit.prevent="verificarCodigo">
      <p><strong>Paso 2 de 3 · Revisa tu correo</strong></p>
      <p>{{ mensaje }}</p>
      <label>Código de verificación (6 dígitos)</label>
      <input v-model="codigo" type="text" maxlength="6" placeholder="000000" required />
      <button type="submit" :disabled="cargando">Validar código</button>
      <button type="button" @click="enviarSolicitud">Reenviar enlace</button>
    </form>

    <form v-else @submit.prevent="guardarNuevaContrasena">
      <p><strong>Paso 3 de 3 · Crea una contraseña nueva</strong></p>
      <label>Contraseña nueva</label>
      <input v-model="nuevaContrasena" type="password" required />
      <label>Confirmar contraseña</label>
      <input v-model="confirmarContrasena" type="password" required />
      <ul>
        <li>{{ cumpleLongitud ? '✔' : '○' }} Al menos 8 caracteres</li>
        <li>{{ cumpleMayuscula ? '✔' : '○' }} Una mayúscula</li>
        <li>{{ cumpleNumero ? '✔' : '○' }} Un número</li>
        <li>{{ coinciden ? '✔' : '○' }} Las contraseñas coinciden</li>
      </ul>
      <button type="submit" :disabled="cargando">Guardar e iniciar sesión</button>
    </form>
  </div>
</template>
