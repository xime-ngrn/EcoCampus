<script setup>
/**
 * Factores de emisión y conversión (RF6) · solo Administrador.
 * Registra, edita, desactiva y reactiva factores; el historial se conserva (ver HistorialFactoresView).
 */
import { ref, computed, onMounted } from 'vue'
import { Plus, Pencil, Power, X } from '@lucide/vue'
import { RouterLink } from 'vue-router'

import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import {
  listarFactores,
  listarRecursos,
  crearFactor,
  editarFactor,
  desactivarFactor,
  reactivarFactor,
} from '@/services/factoresService'

const filtro = ref('Todos') // 'Todos' o el nombre del recurso
const busqueda = ref('')
const factores = ref([])
const recursos = ref([]) // [{ id, nombre, unidadMedida, ... }]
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
    recursoId: '',
    valor: '',
    unidad: '',
    alcance: '',
    fuente: '',
    vigenteDesde: obtenerFechaActual(),
    parametrosProxy: '',
  }
}

const formulario = ref(formularioInicial())

const factoresFiltrados = computed(() => {
  return factores.value.filter((factor) => {
    const coincideFiltro = filtro.value === 'Todos' || factor.recurso === filtro.value

    const coincideBusqueda =
      factor.recurso.toLowerCase().includes(busqueda.value.toLowerCase()) ||
      factor.fuente.toLowerCase().includes(busqueda.value.toLowerCase())

    return coincideFiltro && coincideBusqueda
  })
})

async function cargarFactores() {
  cargando.value = true
  error.value = ''

  try {
    const [lista, catalogo] = await Promise.all([listarFactores(), listarRecursos()])
    factores.value = lista
    recursos.value = catalogo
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
  factorEditando.value = factor.id

  formulario.value = {
    recursoId: String(factor.recursoId),
    valor: String(factor.valor),
    unidad: factor.unidad,
    alcance: factor.alcance,
    fuente: factor.fuente,
    vigenteDesde: factor.vigenteDesde,
    parametrosProxy: factor.parametrosProxy ? JSON.stringify(factor.parametrosProxy, null, 2) : '',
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
    !formulario.value.recursoId ||
    !formulario.value.valor ||
    !formulario.value.unidad.trim() ||
    !formulario.value.alcance ||
    !formulario.value.fuente.trim() ||
    !formulario.value.vigenteDesde
  ) {
    errorFormulario.value = 'Completa todos los campos obligatorios.'
    return
  }

  if (Number(formulario.value.valor) <= 0) {
    errorFormulario.value = 'El valor del factor debe ser mayor que cero.'
    return
  }

  let parametrosProxy = null

  if (formulario.value.parametrosProxy.trim()) {
    try {
      parametrosProxy = JSON.parse(formulario.value.parametrosProxy)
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
    valor: Number(formulario.value.valor),
    unidad: formulario.value.unidad.trim(),
    alcance: formulario.value.alcance,
    fuente: formulario.value.fuente.trim(),
    parametrosProxy: parametrosProxy,
  }

  guardando.value = true

  try {
    if (esEdicion.value) {
      await editarFactor(factorEditando.value, datos)
      mensaje.value = 'Factor actualizado correctamente.'
    } else {
      await crearFactor({
        ...datos,
        recursoId: Number(formulario.value.recursoId),
        vigenteDesde: formulario.value.vigenteDesde,
      })
      mensaje.value = 'Factor registrado correctamente.'
    }

    cerrarFormulario()
    await cargarFactores()
  } catch (err) {
    // 422/409: el mensaje general y, si vienen, los errores de cada campo
    errorFormulario.value = [err.message, ...Object.values(err.datos?.errores ?? {})].join(' ')
  } finally {
    guardando.value = false
  }
}

// Desactivar o reactivar, con confirmación
const confirmacion = ref(null) // { factor, accion: 'desactivar' | 'reactivar' }
const errorAccion = ref('')
const dialogoAbierto = ref(false)

function pedirCambioDeEstado(factor) {
  confirmacion.value = { factor, accion: factor.esVigente ? 'desactivar' : 'reactivar' }
  dialogoAbierto.value = true
}

async function confirmarCambioDeEstado() {
  const { factor, accion } = confirmacion.value
  mensaje.value = ''
  errorAccion.value = ''
  desactivando.value = factor.id
  try {
    await (accion === 'desactivar' ? desactivarFactor(factor.id) : reactivarFactor(factor.id))
    mensaje.value = `El factor de ${factor.recurso} fue ${accion === 'desactivar' ? 'desactivado' : 'reactivado'} correctamente.`
    await cargarFactores()
  } catch (err) {
    errorAccion.value = err.message // p. ej. 409: ya hay otro factor vigente
  } finally {
    desactivando.value = null
    dialogoAbierto.value = false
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
        <button type="button" class="btn btn-primary" @click="abrirFormulario">
          <Plus :size="17" />
          Nuevo factor
        </button>

        <RouterLink :to="{ name: 'historial-factores' }" class="btn btn-secondary">
          Ver historial
        </RouterLink>
      </template>
    </PageHeader>

    <!-- Mensaje general -->
    <div v-if="mensaje" class="alert alert-success" role="status">
      {{ mensaje }}
    </div>
    <div v-if="errorAccion" class="alert alert-danger" role="alert">
      {{ errorAccion }}
    </div>

    <!-- Formulario de nuevo factor -->
    <section v-if="mostrarFormulario" class="card card-body formulario-card">
      <div class="formulario-header">
        <div>
          <h2 class="titulo-seccion">
            {{ esEdicion ? 'Editar factor' : 'Registrar nuevo factor' }}
          </h2>
          <p class="text-muted">Ingresa la información del factor de emisión o conversión.</p>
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
              v-model="formulario.recursoId"
              class="select"
              required
              :disabled="esEdicion"
            >
              <option value="" disabled>Selecciona un recurso</option>
              <option v-for="r in recursos" :key="r.id" :value="String(r.id)">
                {{ r.nombre }} ({{ r.unidadMedida }})
              </option>
            </select>
          </div>

          <div class="field">
            <label class="label" for="valor">Valor del factor *</label>
            <input
              id="valor"
              v-model="formulario.valor"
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
              v-model="formulario.unidad"
              class="input"
              type="text"
              maxlength="25"
              placeholder="Ej. kg CO2e/kWh"
              required
            />
          </div>

          <div class="field">
            <label class="label" for="alcance">Alcance *</label>
            <select id="alcance" v-model="formulario.alcance" class="select" required>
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
              v-model="formulario.fuente"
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
              v-model="formulario.vigenteDesde"
              class="input"
              type="date"
              :max="obtenerFechaActual()"
              required
              :disabled="esEdicion"
            />
          </div>

          <div class="field campo-completo">
            <label class="label" for="proxy"> Parámetros proxy (opcional) </label>
            <textarea
              id="proxy"
              v-model="formulario.parametrosProxy"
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

          <button type="submit" class="btn btn-primary" :disabled="guardando">
            {{ guardando ? 'Guardando...' : esEdicion ? 'Guardar cambios' : 'Guardar factor' }}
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
            <option v-for="r in recursos" :key="r.id" :value="r.nombre">{{ r.nombre }}</option>
          </select>
        </div>
      </div>
    </section>

    <!-- Tabla de factores -->
    <section class="card">
      <div class="card-body">
        <h2 class="titulo-seccion">Factores registrados</h2>
        <p class="text-muted">Consulta y administra los factores disponibles.</p>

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
                <td colspan="7" class="text-muted">Cargando factores...</td>
              </tr>

              <tr v-else-if="error">
                <td colspan="7">
                  <div class="alert alert-danger">
                    {{ error }}
                    <button class="btn btn-secondary" @click="cargarFactores">Reintentar</button>
                  </div>
                </td>
              </tr>

              <tr v-for="factor in factoresFiltrados" v-else :key="factor.id">
                <td>{{ factor.recurso }}</td>
                <td class="num">{{ factor.valor }}</td>
                <td>{{ factor.unidad }}</td>
                <td>{{ factor.fuente }}</td>
                <td>{{ factor.vigenteDesde }}</td>
                <td>
                  <span v-if="factor.esVigente" class="badge badge-success"> Vigente </span>
                  <span v-else class="badge badge-neutral"> Inactivo </span>
                </td>
                <td>
                  <button
                    class="btn-icon"
                    aria-label="Editar factor"
                    :disabled="!factor.esVigente"
                    @click="abrirEdicion(factor)"
                  >
                    <Pencil :size="17" />
                  </button>
                  <button
                    class="btn-icon"
                    :aria-label="factor.esVigente ? 'Desactivar factor' : 'Reactivar factor'"
                    :title="factor.esVigente ? 'Desactivar factor' : 'Reactivar factor'"
                    :disabled="desactivando !== null"
                    @click="pedirCambioDeEstado(factor)"
                  >
                    <Power :size="17" />
                  </button>
                </td>
              </tr>

              <tr v-if="!cargando && !error && factoresFiltrados.length === 0">
                <td colspan="7" class="text-muted">No se encontraron factores.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <ConfirmDialog
      v-model:open="dialogoAbierto"
      :titulo="confirmacion?.accion === 'desactivar' ? '¿Desactivar factor?' : '¿Reactivar factor?'"
      :texto-confirmar="confirmacion?.accion === 'desactivar' ? 'Desactivar' : 'Reactivar'"
      :peligro="confirmacion?.accion === 'desactivar'"
      :cargando="desactivando !== null"
      @confirmar="confirmarCambioDeEstado"
    >
      <template v-if="confirmacion">
        <template v-if="confirmacion.accion === 'desactivar'">
          El factor de <strong>{{ confirmacion.factor.recurso }}</strong> dejará de estar vigente
          desde hoy. El registro se conserva en el historial.
        </template>
        <template v-else>
          Se creará un factor nuevo de <strong>{{ confirmacion.factor.recurso }}</strong
          >, vigente desde hoy, con los mismos valores. El anterior se conserva en el historial.
        </template>
      </template>
    </ConfirmDialog>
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
