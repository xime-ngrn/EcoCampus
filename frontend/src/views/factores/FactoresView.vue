
<script setup>
import { ref, computed, onMounted } from 'vue'
import { Plus, Pencil, Power, X } from '@lucide/vue'
import { RouterLink } from 'vue-router'

import PageHeader from '@/components/ui/PageHeader.vue'
import {
  listarFactores,
  crearFactor,
  editarFactor,
  desactivarFactor,
  reactivarFactor
} from '@/services/factoresService'

const filtro = ref('Todos')
const busqueda = ref('')
const factores = ref([])
const cargando = ref(false)
const error = ref('')

// Formulario
const mostrarFormulario = ref(false)
const factorEditando = ref(null)
const esEdicion = computed(() => factorEditando.value !== null)
const guardando = ref(false)
const mensaje = ref('')
const errorFormulario = ref('')
const desactivando = ref(null)

function obtenerFechaActual() {
  const fecha = new Date()
  const anio = fecha.getFullYear()
  const mes = String(fecha.getMonth() + 1).padStart(2, '0')
  const dia = String(fecha.getDate()).padStart(2, '0')

  return `${anio}-${mes}-${dia}`
}

function formularioInicial() {
  return {
    id_recurso: '',
    valor_factor: '',
    unidad_factor: '',
    alcance: '',
    fuente_oficial: '',
    fecha_vigencia: obtenerFechaActual(),
    parametros_proxy: ''
  }
}

const formulario = ref(formularioInicial())

const factoresFiltrados = computed(() => {
  return factores.value.filter((factor) => {
    const coincideFiltro =
      filtro.value === 'Todos' ||
      factor.recurso === filtro.value.toUpperCase()

    const coincideBusqueda =
      factor.recurso.toLowerCase().includes(busqueda.value.toLowerCase()) ||
      factor.fuente_oficial.toLowerCase().includes(busqueda.value.toLowerCase())

    return coincideFiltro && coincideBusqueda
  })
})

async function cargarFactores() {
  cargando.value = true
  error.value = ''

  try {
    const respuesta = await listarFactores()
    factores.value = respuesta.factores
  } catch (err) {
    error.value = err.message || 'No fue posible cargar los factores.'
  } finally {
    cargando.value = false
  }
}

function abrirFormulario() {
  factorEditando.value = null
  formulario.value = formularioInicial()
  mensaje.value = ''
  errorFormulario.value = ''
  mostrarFormulario.value = true
}

function abrirEdicion(factor) {
  factorEditando.value = factor.id_factor

  formulario.value = {
    id_recurso: String(factor.id_recurso),
    valor_factor: String(factor.valor_factor),
    unidad_factor: factor.unidad_factor,
    alcance: factor.alcance,
    fuente_oficial: factor.fuente_oficial,
    fecha_vigencia: factor.fecha_vigencia,
    parametros_proxy: factor.parametros_proxy
      ? JSON.stringify(JSON.parse(factor.parametros_proxy), null, 2)
      : ''
  }

  mensaje.value = ''
  errorFormulario.value = ''
  mostrarFormulario.value = true
}

function cerrarFormulario() {
  mostrarFormulario.value = false
  factorEditando.value = null
  errorFormulario.value = ''
}

async function guardarFactor() {
  mensaje.value = ''
  errorFormulario.value = ''

  if (
    !formulario.value.id_recurso ||
    !formulario.value.valor_factor ||
    !formulario.value.unidad_factor.trim() ||
    !formulario.value.alcance ||
    !formulario.value.fuente_oficial.trim() ||
    !formulario.value.fecha_vigencia
  ) {
    errorFormulario.value = 'Completa todos los campos obligatorios.'
    return
  }

  if (Number(formulario.value.valor_factor) <= 0) {
    errorFormulario.value = 'El valor del factor debe ser mayor que cero.'
    return
  }

  let parametrosProxy = null

  if (formulario.value.parametros_proxy.trim()) {
    try {
      parametrosProxy = JSON.parse(formulario.value.parametros_proxy)
    } catch {
      errorFormulario.value = 'Los parámetros proxy deben contener JSON válido.'
      return
    }

    if (
      parametrosProxy === null ||
      Array.isArray(parametrosProxy) ||
      typeof parametrosProxy !== 'object'
    ) {
      errorFormulario.value = 'Los parámetros proxy deben ser un objeto JSON.'
      return
    }
  }

  const datos = {
    valor_factor: Number(formulario.value.valor_factor),
    unidad_factor: formulario.value.unidad_factor.trim(),
    alcance: formulario.value.alcance,
    fuente_oficial: formulario.value.fuente_oficial.trim(),
    parametros_proxy: parametrosProxy
  }

  guardando.value = true

  try {
    if (esEdicion.value) {
      await editarFactor(factorEditando.value, datos)
      mensaje.value = 'Factor actualizado correctamente.'
    } else {
      await crearFactor({
        ...datos,
        id_recurso: Number(formulario.value.id_recurso),
        fecha_vigencia: formulario.value.fecha_vigencia
      })
      mensaje.value = 'Factor registrado correctamente.'
    }

    cerrarFormulario()
    await cargarFactores()
  } catch (err) {
    errorFormulario.value =
      err.datos?.error ||
      err.message ||
      'No fue posible guardar el factor.'
  } finally {
    guardando.value = false
  }
}


async function desactivarFactorConfirmado(factor) {
  const confirmar = window.confirm(
    `¿Estás seguro de desactivar el factor de ${factor.recurso}?\n\n` +
    'El registro se conservará en el historial.'
  )

  if (!confirmar) return

  mensaje.value = ''
  error.value = ''
  desactivando.value = factor.id_factor

  try {
    await desactivarFactor(factor.id_factor)

    mensaje.value = `El factor de ${factor.recurso} fue desactivado correctamente.`

    await cargarFactores()
  } catch (err) {
    error.value =
      err.datos?.error ||
      err.message ||
      'No fue posible desactivar el factor.'
  } finally {
    desactivando.value = null
  }
}


async function reactivarFactorConfirmado(factor) {
  const confirmar = window.confirm(
    `¿Deseas reactivar el factor de ${factor.recurso}?\n\n` +
    'Se creará un nuevo registro conservando el historial anterior.'
  )

  if (!confirmar) return

  mensaje.value = ''
  error.value = ''
  desactivando.value = factor.id_factor

  try {
    await reactivarFactor(factor.id_factor)

    mensaje.value =
      `El factor de ${factor.recurso} fue reactivado correctamente.`

    await cargarFactores()
  } catch (err) {
    error.value =
      err.datos?.error ||
      err.message ||
      'No fue posible reactivar el factor.'
  } finally {
    desactivando.value = null
  }
}


onMounted(cargarFactores)
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Factores de emisión"
      subtitulo="Administra los factores de emisión y conversión del sistema."
    >
      <template #acciones>
        <button
          type="button"
          class="btn btn-primary"
          @click="abrirFormulario"
        >
          <Plus :size="17" />
          Nuevo factor
        </button>

         <RouterLink
  :to="{ name: 'historial-factores' }"
  class="btn-historial"
>
  Ver historial
</RouterLink>

      </template>
    </PageHeader>

    <!-- Mensaje general -->
    <div v-if="mensaje" class="alert alert-success">
      {{ mensaje }}
    </div>

    <!-- Formulario de nuevo factor -->
    <section v-if="mostrarFormulario" class="card card-body formulario-card">
      <div class="formulario-header">
        <div>
          <h2 class="titulo-seccion">
  {{ esEdicion ? 'Editar factor' : 'Registrar nuevo factor' }}
</h2>
          <p class="text-muted">
            Ingresa la información del factor de emisión o conversión.
          </p>
        </div>

        <button
          type="button"
          class="btn-icon"
          aria-label="Cerrar formulario"
          @click="cerrarFormulario"
        >
          <X :size="19" />
        </button>
      </div>

      <form @submit.prevent="guardarFactor">
        <div class="form-grid">
          <div class="field">
            <label class="label" for="recurso">Recurso *</label>
            <select
              id="recurso"
  v-model="formulario.id_recurso"
  class="select"
  required
  :disabled="esEdicion"
            >
              <option value="" disabled>Selecciona un recurso</option>
              <option value="1">Electricidad</option>
              <option value="2">Agua</option>
              <option value="3">Papel</option>
              <option value="4">Residuo</option>
            </select>
          </div>

          <div class="field">
            <label class="label" for="valor">Valor del factor *</label>
            <input
              id="valor"
              v-model="formulario.valor_factor"
              class="input"
              type="number"
              min="0.000001"
              step="0.000001"
              placeholder="Ej. 0.444"
              required
            />
          </div>

          <div class="field">
            <label class="label" for="unidad">Unidad del factor *</label>
            <input
              id="unidad"
              v-model="formulario.unidad_factor"
              class="input"
              type="text"
              maxlength="25"
              placeholder="Ej. kg CO2e/kWh"
              required
            />
          </div>

          <div class="field">
            <label class="label" for="alcance">Alcance *</label>
            <select
              id="alcance"
              v-model="formulario.alcance"
              class="select"
              required
            >
              <option value="" disabled>Selecciona un alcance</option>
              <option value="ALCANCE_1">Alcance 1</option>
              <option value="ALCANCE_2">Alcance 2</option>
              <option value="ALCANCE_3">Alcance 3</option>
            </select>
          </div>

          <div class="field">
            <label class="label" for="fuente">Fuente oficial *</label>
            <input
              id="fuente"
              v-model="formulario.fuente_oficial"
              class="input"
              type="text"
              maxlength="120"
              placeholder="Institución o fuente de referencia"
              required
            />
          </div>

          <div class="field">
            <label class="label" for="fecha">Fecha de vigencia *</label>
            <input
               id="fecha"
  v-model="formulario.fecha_vigencia"
  class="input"
  type="date"
  :max="obtenerFechaActual()"
  required
  :disabled="esEdicion"
            />
          </div>

          <div class="field campo-completo">
            <label class="label" for="proxy">
              Parámetros proxy (opcional)
            </label>
            <textarea
              id="proxy"
              v-model="formulario.parametros_proxy"
              class="input textarea"
              rows="4"
              placeholder='Ej. {"potencia_pc_w": 200, "potencia_proyector_w": 300}'
            ></textarea>
            <small class="text-muted">
              Introduce un objeto JSON válido. Puedes dejarlo vacío si no aplica.
            </small>
          </div>
        </div>

        <div v-if="errorFormulario" class="alert alert-danger">
          {{ errorFormulario }}
        </div>
<div class="formulario-acciones">
  <button
    type="button"
    class="btn btn-secondary"
    :disabled="guardando"
    @click="cerrarFormulario"
  >
    Cancelar
  </button>

  <button
    type="submit"
    class="btn btn-primary"
    :disabled="guardando"
  >
    {{
      guardando
        ? 'Guardando...'
        : esEdicion
          ? 'Guardar cambios'
          : 'Guardar factor'
    }}
  </button>
</div>

      </form>
    </section>

    <!-- Filtros -->
    <section class="card card-body">
      <div class="filtros">
        <div class="field busqueda">
          <label class="label" for="buscar-factor">Buscar factor</label>
          <input
            id="buscar-factor"
            v-model="busqueda"
            class="input"
            type="search"
            placeholder="Buscar por recurso o fuente..."
          />
        </div>

        <div class="field">
          <label class="label" for="filtro-recurso">Recurso</label>
          <select id="filtro-recurso" v-model="filtro" class="select">
            <option>Todos</option>
            <option>Electricidad</option>
            <option>Agua</option>
            <option>Papel</option>
            <option>Residuo</option>
          </select>
        </div>
      </div>
    </section>

    <!-- Tabla de factores -->
    <section class="card">
      <div class="card-body">
        <h2 class="titulo-seccion">Factores registrados</h2>
        <p class="text-muted">
          Consulta y administra los factores disponibles.
        </p>

        <div class="table-wrapper">
          <table class="table">
            <thead>
              <tr>
                <th>Recurso</th>
                <th>Valor</th>
                <th>Unidad</th>
                <th>Fuente</th>
                <th>Vigencia</th>
                <th>Estado</th>
                <th>Acciones</th>
              </tr>
            </thead>

            <tbody>
              <tr v-if="cargando">
                <td colspan="7" class="text-muted">
                  Cargando factores...
                </td>
              </tr>

              <tr v-else-if="error">
                <td colspan="7">
                  <div class="alert alert-danger">
                    {{ error }}
                    <button
                      class="btn btn-secondary"
                      @click="cargarFactores"
                    >
                      Reintentar
                    </button>
                  </div>
                </td>
              </tr>

              <tr
                v-else
                v-for="factor in factoresFiltrados"
                :key="factor.id_factor"
              >
                <td>{{ factor.recurso }}</td>
                <td class="num">{{ factor.valor_factor }}</td>
                <td>{{ factor.unidad_factor }}</td>
                <td>{{ factor.fuente_oficial }}</td>
                <td>{{ factor.fecha_vigencia }}</td>
                <td>
                  <span
                    class="badge badge-success"
                    v-if="factor.es_vigente"
                  >
                    Vigente
                  </span>
                  <span class="badge badge-neutral" v-else>
                    Inactivo
                  </span>
                </td>
                <td>
                  <button
  class="btn-icon"
  aria-label="Editar factor"
  :disabled="!factor.es_vigente"
  @click="abrirEdicion(factor)"
>
  <Pencil :size="17" />
</button>
                  <button
  class="btn-icon"
  :aria-label="factor.es_vigente ? 'Desactivar factor' : 'Reactivar factor'"
  :title="factor.es_vigente ? 'Desactivar factor' : 'Reactivar factor'"
  :disabled="desactivando !== null"
  @click="
    factor.es_vigente
      ? desactivarFactorConfirmado(factor)
      : reactivarFactorConfirmado(factor)
  "
>
  <Power :size="17" />
</button>
                </td>
              </tr>

              <tr
                v-if="
                  !cargando &&
                  !error &&
                  factoresFiltrados.length === 0
                "
              >
                <td colspan="7" class="text-muted">
                  No se encontraron factores.
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.filtros {
  display: flex;
  align-items: flex-end;
  gap: var(--space-4);
  flex-wrap: wrap;
}

.busqueda {
  flex: 1;
  min-width: 220px;
}

.filtros .field:not(.busqueda) {
  width: 200px;
}

.titulo-seccion {
  font-size: var(--text-md);
  margin-bottom: var(--space-1);
}

.titulo-seccion + p {
  margin-bottom: var(--space-4);
}

.formulario-card {
  margin-bottom: var(--space-4);
}

.formulario-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-4);
}

.campo-completo {
  grid-column: 1 / -1;
}

.textarea {
  width: 100%;
  resize: vertical;
  font-family: monospace;
}

.formulario-acciones {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-3);
  margin-top: var(--space-4);
}

@media (max-width: 600px) {
  .filtros .field:not(.busqueda) {
    width: 100%;
  }

  .form-grid {
    grid-template-columns: 1fr;
  }

  .campo-completo {
    grid-column: auto;
  }
}
</style>
