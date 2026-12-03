<script setup>
/**
 * Usuarios y roles (RF4) · solo administrador.
 *
 * Registra, consulta, modifica y da de baja cuentas, y asigna su rol. "Dar de baja" deja la
 * cuenta inactiva (no se borra, para conservar la autoría de sus registros) y cierra sus sesiones.
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { CircleExclamationPoint, Pencil, Plus, UserCheck, UserX } from '@lucide/vue'

import UsuarioFormDialog from '@/components/usuarios/UsuarioFormDialog.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { ROL_ETIQUETAS } from '@/constants/roles'
import { ESTADOS_CUENTA } from '@/constants/usuarios'
import { cambiarEstadoUsuario, listarUsuarios } from '@/services/usuariosService'
import { useAuthStore } from '@/stores/auth'

const RETRASO_BUSQUEDA_MS = 300
const FORMATO_FECHA = new Intl.DateTimeFormat('es-MX', { dateStyle: 'medium', timeStyle: 'short' })

const auth = useAuthStore()

// ---------- 1. Filtros ----------
const filtros = reactive({ buscar: '', rol: '', estado: '' })

// ---------- 2. Datos y estados ----------
const usuarios = ref([])
const cargando = ref(false)
const error = ref('')
const aviso = ref(null) // { tipo: 'success' | 'danger', texto }

let ultimaPeticion = 0

async function cargarUsuarios() {
  const peticion = ++ultimaPeticion
  cargando.value = true
  error.value = ''
  try {
    const datos = await listarUsuarios({ ...filtros, buscar: filtros.buscar.trim() })
    if (peticion === ultimaPeticion) usuarios.value = datos
  } catch (e) {
    if (peticion === ultimaPeticion) error.value = e.message
  } finally {
    if (peticion === ultimaPeticion) cargando.value = false
  }
}

onMounted(cargarUsuarios)

// Rol y estado recargan al instante; la búsqueda espera a que se deje de escribir
let temporizador
watch(
  () => [filtros.rol, filtros.estado],
  () => cargarUsuarios(),
)
watch(
  () => filtros.buscar,
  () => {
    clearTimeout(temporizador)
    temporizador = setTimeout(cargarUsuarios, RETRASO_BUSQUEDA_MS)
  },
)

const resumen = computed(() => {
  const n = usuarios.value.length
  const activos = usuarios.value.filter((u) => u.estado === 'activa').length
  return `${n} ${n === 1 ? 'cuenta' : 'cuentas'} · ${activos} ${activos === 1 ? 'activa' : 'activas'}`
})

const esPropio = (usuario) => usuario?.id === auth.usuario?.id
const formatearFecha = (iso) => (iso ? FORMATO_FECHA.format(new Date(iso)) : 'Nunca')

// ---------- 3. Alta y edición ----------
const dialogoFormulario = ref(false)
const usuarioEditado = ref(null)

function abrirFormulario(usuario = null) {
  usuarioEditado.value = usuario
  dialogoFormulario.value = true
}

function alGuardar(guardado) {
  const verbo = usuarioEditado.value ? 'Se actualizó' : 'Se registró'
  aviso.value = { tipo: 'success', texto: `${verbo} la cuenta de ${guardado.nombre}.` }
  cargarUsuarios()
}

// ---------- 4. Baja y reactivación ----------
const dialogoEstado = ref(false)
const porCambiar = ref(null)
const cambiando = ref(false)

const dandoDeBaja = computed(() => porCambiar.value?.estado === 'activa')

function pedirCambioEstado(usuario) {
  porCambiar.value = usuario
  dialogoEstado.value = true
}

async function confirmarCambioEstado() {
  const { id, nombre } = porCambiar.value
  const nuevoEstado = dandoDeBaja.value ? 'inactiva' : 'activa'
  cambiando.value = true
  try {
    await cambiarEstadoUsuario(id, nuevoEstado)
    aviso.value = {
      tipo: 'success',
      texto:
        nuevoEstado === 'inactiva'
          ? `Se dio de baja la cuenta de ${nombre}.`
          : `Se reactivó la cuenta de ${nombre}.`,
    }
    cargarUsuarios()
  } catch (e) {
    aviso.value = { tipo: 'danger', texto: e.message }
  } finally {
    cambiando.value = false
    dialogoEstado.value = false
  }
}
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Usuarios y roles"
      subtitulo="Registra, consulta, modifica y da de baja cuentas, y asigna su rol."
    >
      <template #acciones>
        <button type="button" class="btn btn-primary" @click="abrirFormulario()">
          <Plus :size="18" aria-hidden="true" />
          Nuevo usuario
        </button>
      </template>
    </PageHeader>

    <!-- Filtros -->
    <section class="card card-body filtros" aria-label="Filtros">
      <div class="field buscar">
        <label class="label" for="f-buscar">Buscar</label>
        <input
          id="f-buscar"
          v-model="filtros.buscar"
          class="input"
          type="search"
          placeholder="Nombre o correo"
        />
      </div>

      <div class="field">
        <label class="label" for="f-rol">Rol</label>
        <select id="f-rol" v-model="filtros.rol" class="select">
          <option value="">Todos</option>
          <option v-for="(etiqueta, valor) in ROL_ETIQUETAS" :key="valor" :value="valor">
            {{ etiqueta }}
          </option>
        </select>
      </div>

      <div class="field">
        <label class="label" for="f-estado">Estado</label>
        <select id="f-estado" v-model="filtros.estado" class="select">
          <option value="">Todos</option>
          <option v-for="(estado, valor) in ESTADOS_CUENTA" :key="valor" :value="valor">
            {{ estado.etiqueta }}
          </option>
        </select>
      </div>
    </section>

    <div v-if="aviso" class="alert" :class="`alert-${aviso.tipo}`" role="status">
      {{ aviso.texto }}
    </div>

    <!-- Tabla con sus estados -->
    <section class="card" aria-label="Usuarios">
      <div v-if="error" class="estado">
        <div class="alert alert-danger" role="alert">
          <CircleExclamationPoint :size="18" aria-hidden="true" />
          {{ error }}
        </div>
        <button type="button" class="btn btn-secondary btn-sm" @click="cargarUsuarios">
          Reintentar
        </button>
      </div>

      <p v-else-if="cargando && !usuarios.length" class="estado text-muted">Cargando usuarios…</p>

      <p v-else-if="!usuarios.length" class="estado text-muted">
        No hay cuentas con estos filtros.
      </p>

      <template v-else>
        <div class="table-wrapper" :class="{ 'is-loading': cargando }" :aria-busy="cargando">
          <table class="table">
            <thead>
              <tr>
                <th scope="col">Nombre</th>
                <th scope="col">Correo</th>
                <th scope="col">Rol</th>
                <th scope="col">Área</th>
                <th scope="col">Estado</th>
                <th scope="col">Último acceso</th>
                <th scope="col" class="num">Acciones</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="usuario in usuarios" :key="usuario.id">
                <td class="nombre">
                  {{ usuario.nombre }}
                  <span v-if="esPropio(usuario)" class="text-muted">(tú)</span>
                </td>
                <td>{{ usuario.correo }}</td>
                <td>{{ ROL_ETIQUETAS[usuario.rol] ?? usuario.rol }}</td>
                <td>{{ usuario.area || '—' }}</td>
                <td>
                  <span :class="ESTADOS_CUENTA[usuario.estado]?.clase ?? 'badge badge-neutral'">
                    {{ ESTADOS_CUENTA[usuario.estado]?.etiqueta ?? usuario.estado }}
                  </span>
                </td>
                <td class="text-muted">{{ formatearFecha(usuario.ultimoAcceso) }}</td>
                <td>
                  <div class="acciones">
                    <button
                      type="button"
                      class="btn-icon"
                      title="Modificar"
                      :aria-label="`Modificar a ${usuario.nombre}`"
                      @click="abrirFormulario(usuario)"
                    >
                      <Pencil :size="16" />
                    </button>

                    <button
                      v-if="usuario.estado === 'activa'"
                      type="button"
                      class="btn-icon is-danger"
                      :disabled="esPropio(usuario)"
                      :title="esPropio(usuario) ? 'No puedes darte de baja' : 'Dar de baja'"
                      :aria-label="`Dar de baja a ${usuario.nombre}`"
                      @click="pedirCambioEstado(usuario)"
                    >
                      <UserX :size="16" />
                    </button>
                    <button
                      v-else
                      type="button"
                      class="btn-icon"
                      title="Reactivar"
                      :aria-label="`Reactivar a ${usuario.nombre}`"
                      @click="pedirCambioEstado(usuario)"
                    >
                      <UserCheck :size="16" />
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <footer class="tabla-footer">
          <p class="text-muted">{{ resumen }}</p>
        </footer>
      </template>
    </section>

    <UsuarioFormDialog
      v-model:open="dialogoFormulario"
      :usuario="usuarioEditado"
      :es-propio="esPropio(usuarioEditado)"
      @guardado="alGuardar"
    />

    <ConfirmDialog
      v-model:open="dialogoEstado"
      :titulo="dandoDeBaja ? '¿Dar de baja la cuenta?' : '¿Reactivar la cuenta?'"
      :texto-confirmar="dandoDeBaja ? 'Dar de baja' : 'Reactivar'"
      :peligro="dandoDeBaja"
      :cargando="cambiando"
      @confirmar="confirmarCambioEstado"
    >
      <template #icono>
        <UserX v-if="dandoDeBaja" :size="20" />
        <UserCheck v-else :size="20" />
      </template>
      <template v-if="porCambiar">
        <template v-if="dandoDeBaja">
          <strong>{{ porCambiar.nombre }}</strong> ya no podrá iniciar sesión y se cerrarán sus
          sesiones abiertas. Sus registros se conservan y puedes reactivarla después.
        </template>
        <template v-else>
          <strong>{{ porCambiar.nombre }}</strong> podrá volver a iniciar sesión con su contraseña
          actual.
        </template>
      </template>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.filtros {
  display: grid;
  grid-template-columns: minmax(220px, 2fr) repeat(2, minmax(160px, 1fr));
  gap: var(--space-4);
}

.nombre {
  font-weight: 600;
}

.acciones {
  display: flex;
  justify-content: flex-end;
  gap: 2px;
}

.table-wrapper.is-loading {
  opacity: 0.6;
  transition: opacity 0.15s;
}

.tabla-footer {
  padding: var(--space-3) var(--space-4);
  font-size: var(--text-xs);
}

.estado {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-3);
  padding: var(--space-8) var(--space-5);
}

@media (max-width: 720px) {
  .filtros {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
