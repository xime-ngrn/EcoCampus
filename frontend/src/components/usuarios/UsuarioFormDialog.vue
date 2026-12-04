<script setup>
/**
 * Diálogo para registrar o modificar una cuenta (RF4).
 *
 *   <UsuarioFormDialog v-model:open="abierto" :usuario="usuarioAEditar" :es-propio="false" @guardado="recargar" />
 *
 * `usuario = null` registra una cuenta nueva (pide contraseña inicial). Valida lo mismo que el
 * backend para avisar antes de enviar; los errores por campo del servidor se muestran en cada input.
 */
import { computed, reactive, ref, watch } from 'vue'
import { UserRound } from '@lucide/vue'

import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { ROL_ETIQUETAS } from '@/constants/roles'
import { REGLAS_CONTRASENA, cumplePoliticaContrasena } from '@/constants/usuarios'
import { actualizarUsuario, crearUsuario } from '@/services/usuariosService'

const abierto = defineModel('open', { type: Boolean, default: false })
const props = defineProps({
  usuario: { type: Object, default: null },
  // true si es la cuenta del administrador con sesión: no puede cambiarse el rol
  esPropio: { type: Boolean, default: false },
})
const emit = defineEmits(['guardado'])

const FORMATO_CORREO = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const vacio = () => ({ nombre: '', correo: '', rol: '', area: '', password: '' })

const form = reactive(vacio())
const errores = reactive({})
const errorGeneral = ref('')
const guardando = ref(false)

const editando = computed(() => Boolean(props.usuario))

// Cada vez que se abre, parte de los datos del usuario (o de un formulario vacío)
watch(abierto, (esAbierto) => {
  if (!esAbierto) return
  const origen = props.usuario ?? {}
  Object.assign(form, vacio(), {
    nombre: origen.nombre ?? '',
    correo: origen.correo ?? '',
    rol: origen.rol ?? '',
    area: origen.area ?? '',
  })
  Object.keys(errores).forEach((k) => delete errores[k])
  errorGeneral.value = ''
})

// Al corregir un campo se quita su mensaje de error
watch(
  () => ({ ...form }),
  (actual, anterior) => {
    for (const campo of Object.keys(actual)) {
      if (actual[campo] !== anterior[campo]) delete errores[campo]
    }
  },
)

function validar() {
  const e = {}
  const nombre = form.nombre.trim()
  const correo = form.correo.trim()

  if (!nombre) e.nombre = 'El nombre es obligatorio.'
  else if (nombre.length > 120) e.nombre = 'Máximo 120 caracteres.'

  if (!FORMATO_CORREO.test(correo)) e.correo = 'Escribe un correo válido.'
  else if (correo.length > 100) e.correo = 'Máximo 100 caracteres.'

  if (!form.rol) e.rol = 'Elige un rol.'
  if (form.area.trim().length > 80) e.area = 'Máximo 80 caracteres.'

  if (!editando.value && !cumplePoliticaContrasena(form.password)) {
    e.password = 'La contraseña no cumple los requisitos.'
  }
  return e
}

async function guardar() {
  errorGeneral.value = ''
  Object.keys(errores).forEach((k) => delete errores[k])
  Object.assign(errores, validar())
  if (Object.keys(errores).length) return

  const datos = {
    nombre: form.nombre.trim(),
    correo: form.correo.trim().toLowerCase(),
    rol: form.rol,
    area: form.area.trim(),
  }
  if (!editando.value) datos.password = form.password
  if (props.esPropio) delete datos.rol

  guardando.value = true
  try {
    const guardado = editando.value
      ? await actualizarUsuario(props.usuario.id, datos)
      : await crearUsuario(datos)
    abierto.value = false
    emit('guardado', guardado)
  } catch (error) {
    errorGeneral.value = error.message
    Object.assign(errores, error.datos?.errores ?? {})
  } finally {
    guardando.value = false
  }
}
</script>

<template>
  <ConfirmDialog
    v-model:open="abierto"
    :titulo="editando ? 'Modificar usuario' : 'Nuevo usuario'"
    texto-confirmar="Guardar"
    :cargando="guardando"
    @confirmar="guardar"
  >
    <template #icono>
      <UserRound :size="20" />
    </template>

    <form class="form" novalidate @submit.prevent="guardar">
      <div v-if="errorGeneral" class="alert alert-danger" role="alert">{{ errorGeneral }}</div>

      <div class="field">
        <label class="label" for="u-nombre">Nombre completo</label>
        <input
          id="u-nombre"
          v-model="form.nombre"
          class="input"
          maxlength="120"
          autocomplete="off"
          :aria-invalid="Boolean(errores.nombre)"
          :aria-describedby="errores.nombre ? 'u-nombre-error' : undefined"
        />
        <p v-if="errores.nombre" id="u-nombre-error" class="field-error">{{ errores.nombre }}</p>
      </div>

      <div class="field">
        <label class="label" for="u-correo">Correo institucional</label>
        <input
          id="u-correo"
          v-model="form.correo"
          class="input"
          type="email"
          maxlength="100"
          autocomplete="off"
          placeholder="nombre@escuela.edu.mx"
          :aria-invalid="Boolean(errores.correo)"
          :aria-describedby="errores.correo ? 'u-correo-error' : undefined"
        />
        <p v-if="errores.correo" id="u-correo-error" class="field-error">{{ errores.correo }}</p>
      </div>

      <div class="par">
        <div class="field">
          <label class="label" for="u-rol">Rol</label>
          <select
            id="u-rol"
            v-model="form.rol"
            class="select"
            :disabled="esPropio"
            :aria-invalid="Boolean(errores.rol)"
            :aria-describedby="errores.rol ? 'u-rol-error' : esPropio ? 'u-rol-ayuda' : undefined"
          >
            <option value="" disabled>Elige un rol</option>
            <option v-for="(etiqueta, valor) in ROL_ETIQUETAS" :key="valor" :value="valor">
              {{ etiqueta }}
            </option>
          </select>
          <p v-if="errores.rol" id="u-rol-error" class="field-error">{{ errores.rol }}</p>
          <p v-else-if="esPropio" id="u-rol-ayuda" class="ayuda">
            No puedes cambiar tu propio rol.
          </p>
        </div>

        <div class="field">
          <label class="label" for="u-area">Área de adscripción</label>
          <input
            id="u-area"
            v-model="form.area"
            class="input"
            maxlength="80"
            placeholder="Ej. Mantenimiento"
            :aria-invalid="Boolean(errores.area)"
            :aria-describedby="errores.area ? 'u-area-error' : undefined"
          />
          <p v-if="errores.area" id="u-area-error" class="field-error">{{ errores.area }}</p>
        </div>
      </div>

      <div v-if="!editando" class="field">
        <label class="label" for="u-password">Contraseña inicial</label>
        <input
          id="u-password"
          v-model="form.password"
          class="input"
          type="password"
          autocomplete="new-password"
          :aria-invalid="Boolean(errores.password)"
          aria-describedby="u-password-reglas"
        />
        <ul id="u-password-reglas" role="list" class="reglas">
          <li
            v-for="regla in REGLAS_CONTRASENA"
            :key="regla.texto"
            :class="{ cumple: regla.cumple(form.password) }"
          >
            {{ regla.cumple(form.password) ? '✓' : '○' }} {{ regla.texto }}
          </li>
        </ul>
        <p v-if="errores.password" class="field-error">{{ errores.password }}</p>
      </div>

      <!-- Permite enviar con Enter desde cualquier campo -->
      <button type="submit" hidden>Guardar</button>
    </form>
  </ConfirmDialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  margin-top: var(--space-2);
  text-align: left;
}

.par {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
}

.ayuda {
  font-size: var(--text-xs);
  color: var(--color-text-muted);
}

.reglas {
  display: grid;
  gap: 2px;
  margin-top: var(--space-1);
  font-size: var(--text-xs);
  color: var(--color-text-muted);
}

.reglas .cumple {
  color: var(--color-success);
}

@media (max-width: 480px) {
  .par {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
