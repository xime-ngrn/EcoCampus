<script setup>
/**
 * Recuperar acceso (RF3).
 *
 *   1. Solicitar: el usuario escribe su correo y le llega un enlace y un código de 6 dígitos.
 *   2. Verificar: abre el enlace (/recuperar?token=...) o escribe el código aquí.
 *   3. Nueva contraseña: al guardarla, la anterior y sus sesiones abiertas dejan de servir.
 *
 * El backend nunca devuelve el token en el paso 1: solo llega por correo.
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, CircleCheck, CircleExclamationPoint, Eye, EyeOff, MailCheck } from '@lucide/vue'

import AppLogo from '@/components/ui/AppLogo.vue'
import { REGLAS_CONTRASENA, cumplePoliticaContrasena } from '@/constants/usuarios'
import { USE_MOCKS } from '@/services/api'
import {
  restablecerContrasena,
  solicitarRecuperacion,
  validarCodigoRecuperacion,
} from '@/services/authService'
import { useAuthStore } from '@/stores/auth'

const FORMATO_CORREO = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const FORMATO_CODIGO = /^\d{6}$/
const PASOS = { solicitar: 1, codigo: 2, nueva: 3 }

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

// 'validando' (abrió el enlace) | 'solicitar' | 'codigo' | 'nueva' | 'listo'
const paso = ref('solicitar')
const form = reactive({ correo: '', codigo: '', password: '', confirmacion: '' })
const errorCampo = ref('')
const errorServidor = ref('')
const mensaje = ref('')
const cargando = ref(false)
const mostrarPassword = ref(false)
let tokenReset = ''

const numeroPaso = computed(() => PASOS[paso.value])
const coinciden = computed(() => form.password.length > 0 && form.password === form.confirmacion)

function limpiarErrores() {
  errorCampo.value = ''
  errorServidor.value = ''
}

async function ejecutar(accion) {
  cargando.value = true
  try {
    await accion()
  } catch (e) {
    errorServidor.value = e.message
  } finally {
    cargando.value = false
  }
}

// ---------- Paso 1 ----------
async function enviarSolicitud() {
  limpiarErrores()
  const correo = form.correo.trim().toLowerCase()
  if (!FORMATO_CORREO.test(correo)) {
    errorCampo.value = 'Escribe un correo válido.'
    return
  }
  await ejecutar(async () => {
    const res = await solicitarRecuperacion(correo)
    mensaje.value = res.mensaje
    form.codigo = ''
    paso.value = 'codigo'
  })
}

// ---------- Paso 2 ----------
async function verificarCodigo() {
  limpiarErrores()
  const codigo = form.codigo.trim()
  if (!FORMATO_CODIGO.test(codigo)) {
    errorCampo.value = 'El código tiene 6 dígitos.'
    return
  }
  await ejecutar(async () => {
    const res = await validarCodigoRecuperacion({
      correo: form.correo.trim().toLowerCase(),
      codigo,
    })
    tokenReset = res.token
    paso.value = 'nueva'
  })
}

function usarOtroCorreo() {
  limpiarErrores()
  paso.value = 'solicitar'
}

// Llegó desde el enlace del correo: se valida y se quita el token de la barra de direcciones
onMounted(async () => {
  const token = route.query.token
  if (typeof token !== 'string' || !token) return
  router.replace({ name: 'recuperar' })
  paso.value = 'validando'
  await ejecutar(async () => {
    try {
      const res = await validarCodigoRecuperacion({ token })
      tokenReset = res.token
      paso.value = 'nueva'
    } catch (e) {
      paso.value = 'solicitar'
      throw e
    }
  })
})

// ---------- Paso 3 ----------
async function guardarContrasena() {
  limpiarErrores()
  if (!cumplePoliticaContrasena(form.password)) {
    errorCampo.value = 'La contraseña no cumple los requisitos.'
    return
  }
  if (!coinciden.value) {
    errorCampo.value = 'Las contraseñas no coinciden.'
    return
  }
  await ejecutar(async () => {
    await restablecerContrasena({ token: tokenReset, nuevaContrasena: form.password })
    tokenReset = ''
    form.password = form.confirmacion = ''
    // El servidor cerró todas las sesiones de la cuenta; si había una aquí, ya no sirve
    if (auth.isAuthenticated) await auth.logout()
    paso.value = 'listo'
  })
}
</script>

<template>
  <main class="recuperar">
    <div class="tarjeta card">
      <AppLogo :size="36" />

      <RouterLink :to="{ name: 'login' }" class="volver">
        <ArrowLeft :size="16" aria-hidden="true" />
        Volver a iniciar sesión
      </RouterLink>

      <header>
        <h1>Recuperar acceso</h1>
        <p v-if="numeroPaso" class="text-muted">Paso {{ numeroPaso }} de 3</p>
      </header>

      <div v-if="errorServidor" class="alert alert-danger" role="alert">
        <CircleExclamationPoint :size="18" aria-hidden="true" />
        {{ errorServidor }}
      </div>

      <!-- Abrió el enlace del correo -->
      <p v-if="paso === 'validando'" class="text-muted" role="status">Verificando el enlace…</p>

      <!-- Paso 1 · Solicitar -->
      <form
        v-else-if="paso === 'solicitar'"
        class="form"
        novalidate
        @submit.prevent="enviarSolicitud"
      >
        <p class="text-muted">
          Escribe el correo de tu cuenta. Te enviaremos un enlace y un código para crear una
          contraseña nueva.
        </p>
        <div class="field">
          <label class="label" for="r-correo">Correo institucional</label>
          <input
            id="r-correo"
            v-model="form.correo"
            class="input"
            type="email"
            autocomplete="username"
            placeholder="nombre@escuela.edu.mx"
            :aria-invalid="Boolean(errorCampo)"
            :aria-describedby="errorCampo ? 'r-error' : undefined"
            @input="errorCampo = ''"
          />
          <p v-if="errorCampo" id="r-error" class="field-error">{{ errorCampo }}</p>
        </div>
        <button type="submit" class="btn btn-primary btn-block" :disabled="cargando">
          {{ cargando ? 'Enviando…' : 'Enviar enlace' }}
        </button>
      </form>

      <!-- Paso 2 · Código -->
      <form v-else-if="paso === 'codigo'" class="form" novalidate @submit.prevent="verificarCodigo">
        <div class="alert alert-info" role="status">
          <MailCheck :size="18" aria-hidden="true" />
          <span>
            {{ mensaje }} Abre el enlace del correo o escribe aquí el código.
            <template v-if="USE_MOCKS"> (Demo: el código es 123456.)</template>
          </span>
        </div>
        <div class="field">
          <label class="label" for="r-codigo">Código de verificación</label>
          <input
            id="r-codigo"
            v-model="form.codigo"
            class="input codigo"
            inputmode="numeric"
            autocomplete="one-time-code"
            maxlength="6"
            placeholder="000000"
            :aria-invalid="Boolean(errorCampo)"
            :aria-describedby="errorCampo ? 'r-error' : undefined"
            @input="errorCampo = ''"
          />
          <p v-if="errorCampo" id="r-error" class="field-error">{{ errorCampo }}</p>
        </div>
        <button type="submit" class="btn btn-primary btn-block" :disabled="cargando">
          {{ cargando ? 'Verificando…' : 'Continuar' }}
        </button>
        <div class="secundarias">
          <button type="button" class="link" :disabled="cargando" @click="enviarSolicitud">
            Reenviar correo
          </button>
          <button type="button" class="link" :disabled="cargando" @click="usarOtroCorreo">
            Usar otro correo
          </button>
        </div>
      </form>

      <!-- Paso 3 · Nueva contraseña -->
      <form
        v-else-if="paso === 'nueva'"
        class="form"
        novalidate
        @submit.prevent="guardarContrasena"
      >
        <div class="field">
          <label class="label" for="r-password">Contraseña nueva</label>
          <div class="input-group">
            <input
              id="r-password"
              v-model="form.password"
              class="input"
              :type="mostrarPassword ? 'text' : 'password'"
              autocomplete="new-password"
              aria-describedby="r-reglas"
              @input="errorCampo = ''"
            />
            <button
              type="button"
              class="btn-icon"
              :aria-label="mostrarPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'"
              :aria-pressed="mostrarPassword"
              @click="mostrarPassword = !mostrarPassword"
            >
              <component :is="mostrarPassword ? EyeOff : Eye" :size="18" />
            </button>
          </div>
        </div>
        <div class="field">
          <label class="label" for="r-confirmacion">Confirmar contraseña</label>
          <input
            id="r-confirmacion"
            v-model="form.confirmacion"
            class="input"
            :type="mostrarPassword ? 'text' : 'password'"
            autocomplete="new-password"
            :aria-invalid="Boolean(errorCampo)"
            :aria-describedby="errorCampo ? 'r-error' : undefined"
            @input="errorCampo = ''"
          />
        </div>
        <ul id="r-reglas" role="list" class="reglas">
          <li
            v-for="regla in REGLAS_CONTRASENA"
            :key="regla.texto"
            :class="{ cumple: regla.cumple(form.password) }"
          >
            {{ regla.cumple(form.password) ? '✓' : '○' }} {{ regla.texto }}
          </li>
          <li :class="{ cumple: coinciden }">
            {{ coinciden ? '✓' : '○' }} Las contraseñas coinciden
          </li>
        </ul>
        <p v-if="errorCampo" id="r-error" class="field-error">{{ errorCampo }}</p>
        <button type="submit" class="btn btn-primary btn-block" :disabled="cargando">
          {{ cargando ? 'Guardando…' : 'Guardar contraseña' }}
        </button>
      </form>

      <!-- Listo -->
      <div v-else-if="paso === 'listo'" class="form">
        <div class="alert alert-success" role="status">
          <CircleCheck :size="18" aria-hidden="true" />
          Tu contraseña se actualizó. La anterior ya no funciona y se cerraron tus sesiones
          abiertas.
        </div>
        <RouterLink :to="{ name: 'login' }" class="btn btn-primary btn-block">
          Iniciar sesión
        </RouterLink>
      </div>
    </div>
  </main>
</template>

<style scoped>
.recuperar {
  display: grid;
  place-items: center;
  min-height: 100vh;
  padding: var(--space-8) var(--space-4);
  background: var(--color-primary-softer);
}

.tarjeta {
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
  width: 100%;
  max-width: 420px;
  padding: var(--space-8);
}

.tarjeta h1 {
  font-size: var(--text-xl);
}

.volver {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  width: fit-content;
  font-size: var(--text-sm);
}

.form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.codigo {
  font-size: var(--text-lg);
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.4em;
}

.secundarias {
  display: flex;
  justify-content: space-between;
  gap: var(--space-3);
}

.link {
  padding: 0;
  border: none;
  background: none;
  color: var(--color-primary);
  font-size: var(--text-sm);
  font-weight: 600;
}

.link:disabled {
  opacity: 0.5;
}

.reglas {
  display: grid;
  gap: 2px;
  font-size: var(--text-xs);
  color: var(--color-text-muted);
}

.reglas .cumple {
  color: var(--color-success);
}

@media (max-width: 480px) {
  .tarjeta {
    padding: var(--space-6) var(--space-4);
  }
}
</style>
