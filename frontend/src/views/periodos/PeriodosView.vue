<script setup>
/**
 * Periodos de registro (RF5) · solo Administrador.
 * Crear, modificar, abrir y cerrar periodos con su población escolar y sus días hábiles.
 */
import { computed, onMounted, ref, watch } from 'vue'
import { CircleExclamationPoint, Lock, LockOpen, Pencil, Plus } from '@lucide/vue'

import PeriodoFormDialog from '@/components/periodos/PeriodoFormDialog.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { ESTADOS_PERIODO, TIPOS_PERIODO } from '@/constants/periodos'
import { abrirPeriodo, cerrarPeriodo, listarPeriodos } from '@/services/periodosService'
import { formatearFecha, formatearNumero } from '@/utils/format'

// ---------- 1. Datos y estados ----------
const filtroEstado = ref('') // '' = Todos
const periodos = ref([])
const cargando = ref(false)
const error = ref('')
const aviso = ref(null) // { tipo: 'success' | 'danger', texto }

let ultimaPeticion = 0

async function cargar() {
  const peticion = ++ultimaPeticion
  cargando.value = true
  error.value = ''
  try {
    const datos = await listarPeriodos({ estado: filtroEstado.value })
    if (peticion === ultimaPeticion) periodos.value = datos
  } catch (e) {
    if (peticion === ultimaPeticion) error.value = e.message
  } finally {
    if (peticion === ultimaPeticion) cargando.value = false
  }
}

onMounted(cargar)
watch(filtroEstado, () => {
  aviso.value = null
  cargar()
})

// ---------- 2. Crear y editar ----------
const formularioAbierto = ref(false)
const periodoEnEdicion = ref(null) // null = nuevo

function nuevo() {
  periodoEnEdicion.value = null
  formularioAbierto.value = true
}

function editar(periodo) {
  periodoEnEdicion.value = periodo
  formularioAbierto.value = true
}

function alGuardar(periodo) {
  aviso.value = { tipo: 'success', texto: `Se guardó el periodo «${periodo.nombre}».` }
  cargar()
}

// ---------- 3. Abrir y cerrar ----------
const dialogoEstado = ref(false)
const cambio = ref(null) // { periodo, accion: 'abrir' | 'cerrar' }
const cambiando = ref(false)

const cerrando = computed(() => cambio.value?.accion === 'cerrar')

function pedirCambioDeEstado(periodo) {
  cambio.value = { periodo, accion: periodo.estado === 'abierto' ? 'cerrar' : 'abrir' }
  dialogoEstado.value = true
}

async function confirmarCambioDeEstado() {
  const { periodo, accion } = cambio.value
  cambiando.value = true
  try {
    await (accion === 'cerrar' ? cerrarPeriodo(periodo.id) : abrirPeriodo(periodo.id))
    aviso.value = {
      tipo: 'success',
      texto: `El periodo «${periodo.nombre}» quedó ${accion === 'cerrar' ? 'cerrado' : 'abierto'}.`,
    }
  } catch (e) {
    aviso.value = { tipo: 'danger', texto: e.message }
  } finally {
    cambiando.value = false
    dialogoEstado.value = false
    cargar()
  }
}

const detallePoblacion = (p) =>
  `Alumnos ${formatearNumero(p.poblacionAlumnos)} · Docentes ${formatearNumero(p.poblacionDocentes)} · PAAE ${formatearNumero(p.poblacionPaae)}`
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Periodos de registro"
      subtitulo="Solo se pueden capturar registros en periodos abiertos. Su población y sus días hábiles alimentan las estimaciones y los indicadores."
    >
      <template #acciones>
        <button type="button" class="btn btn-primary" @click="nuevo">
          <Plus :size="18" aria-hidden="true" />
          Nuevo periodo
        </button>
      </template>
    </PageHeader>

    <section class="card card-body" aria-label="Filtros">
      <div class="chips" role="group" aria-label="Estado del periodo">
        <button
          type="button"
          class="chip"
          :aria-pressed="filtroEstado === ''"
          @click="filtroEstado = ''"
        >
          Todos
        </button>
        <button
          v-for="(estado, clave) in ESTADOS_PERIODO"
          :key="clave"
          type="button"
          class="chip"
          :aria-pressed="filtroEstado === clave"
          @click="filtroEstado = clave"
        >
          {{ estado.etiqueta }}s
        </button>
      </div>
    </section>

    <div v-if="aviso" class="alert" :class="`alert-${aviso.tipo}`" role="status">
      {{ aviso.texto }}
    </div>

    <section class="card" aria-label="Periodos">
      <div v-if="error" class="estado">
        <div class="alert alert-danger" role="alert">
          <CircleExclamationPoint :size="18" aria-hidden="true" />
          {{ error }}
        </div>
        <button type="button" class="btn btn-secondary btn-sm" @click="cargar">Reintentar</button>
      </div>

      <p v-else-if="cargando && !periodos.length" class="estado text-muted">Cargando periodos…</p>

      <p v-else-if="!periodos.length" class="estado text-muted">
        {{
          filtroEstado
            ? 'No hay periodos con ese estado.'
            : 'Todavía no hay periodos. Crea el primero.'
        }}
      </p>

      <div v-else class="table-wrapper" :class="{ 'is-loading': cargando }" :aria-busy="cargando">
        <table class="table">
          <thead>
            <tr>
              <th scope="col">Periodo</th>
              <th scope="col">Tipo</th>
              <th scope="col">Fechas</th>
              <th scope="col" class="num">Población</th>
              <th scope="col" class="num">Días hábiles</th>
              <th scope="col">Estado</th>
              <th scope="col" class="num">Acciones</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="periodo in periodos" :key="periodo.id">
              <td class="nombre">{{ periodo.nombre }}</td>
              <td>{{ TIPOS_PERIODO[periodo.tipo] }}</td>
              <td>
                {{ formatearFecha(periodo.fechaInicio) }} – {{ formatearFecha(periodo.fechaFin) }}
              </td>
              <td class="num" :title="detallePoblacion(periodo)">
                {{ formatearNumero(periodo.poblacionTotal) }}
              </td>
              <td class="num">{{ periodo.diasHabiles }}</td>
              <td>
                <span :class="ESTADOS_PERIODO[periodo.estado].clase">
                  {{ ESTADOS_PERIODO[periodo.estado].etiqueta }}
                </span>
              </td>
              <td>
                <div class="acciones">
                  <button
                    type="button"
                    class="btn-icon"
                    :disabled="periodo.estado !== 'abierto'"
                    :title="
                      periodo.estado === 'abierto' ? 'Editar' : 'Abre el periodo para editarlo'
                    "
                    :aria-label="`Editar ${periodo.nombre}`"
                    @click="editar(periodo)"
                  >
                    <Pencil :size="16" />
                  </button>
                  <button
                    type="button"
                    class="btn-icon"
                    :class="{ 'is-danger': periodo.estado === 'abierto' }"
                    :title="periodo.estado === 'abierto' ? 'Cerrar periodo' : 'Abrir periodo'"
                    :aria-label="`${periodo.estado === 'abierto' ? 'Cerrar' : 'Abrir'} ${periodo.nombre}`"
                    @click="pedirCambioDeEstado(periodo)"
                  >
                    <component :is="periodo.estado === 'abierto' ? Lock : LockOpen" :size="16" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <PeriodoFormDialog
      v-model:open="formularioAbierto"
      :periodo="periodoEnEdicion"
      @guardado="alGuardar"
    />

    <ConfirmDialog
      v-model:open="dialogoEstado"
      :titulo="cerrando ? '¿Cerrar periodo?' : '¿Abrir periodo?'"
      :texto-confirmar="cerrando ? 'Cerrar periodo' : 'Abrir periodo'"
      :peligro="cerrando"
      :cargando="cambiando"
      @confirmar="confirmarCambioDeEstado"
    >
      <template #icono>
        <component :is="cerrando ? Lock : LockOpen" :size="20" />
      </template>
      <template v-if="cambio">
        <template v-if="cerrando">
          Al cerrar <strong>{{ cambio.periodo.nombre }}</strong> ya no se podrán capturar, editar ni
          eliminar registros en él. Podrás volver a abrirlo.
        </template>
        <template v-else>
          Al abrir <strong>{{ cambio.periodo.nombre }}</strong> los capturistas podrán registrar
          datos en él.
        </template>
      </template>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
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

.estado {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-3);
  padding: var(--space-8) var(--space-5);
}
</style>
