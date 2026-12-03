<script setup>
/**
 * Metas de reducción (RF17) · Directivo.
 * Define metas por rubro y área; el sistema calcula el valor objetivo con el consumo del
 * periodo base. El avance y el semáforo (RF18) se actualizarán cuando exista ese cálculo.
 */
import { onMounted, ref, watch } from 'vue'
import { CircleExclamationPoint, Plus } from '@lucide/vue'

import MetaFormDialog from '@/components/metas/MetaFormDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { ESTADOS_META, SEMAFOROS } from '@/constants/metas'
import { TIPOS_REGISTRO } from '@/constants/registros'
import { listarAreas } from '@/services/catalogosService'
import { listarMetas } from '@/services/metasService'
import { listarPeriodos } from '@/services/periodosService'
import { formatearCantidad, formatearNumero } from '@/utils/format'

// ---------- 1. Datos ----------
const filtroEstado = ref('activa') // '' = Todas
const metas = ref([])
const periodos = ref([])
const areas = ref([])
const cargando = ref(false)
const error = ref('')
const aviso = ref('')

let ultimaPeticion = 0

async function cargar() {
  const peticion = ++ultimaPeticion
  cargando.value = true
  error.value = ''
  try {
    const datos = await listarMetas({ estado: filtroEstado.value })
    if (peticion === ultimaPeticion) metas.value = datos
  } catch (e) {
    if (peticion === ultimaPeticion) error.value = e.message
  } finally {
    if (peticion === ultimaPeticion) cargando.value = false
  }
}

// Periodos y áreas para el formulario
async function cargarCatalogos() {
  try {
    ;[periodos.value, areas.value] = await Promise.all([listarPeriodos(), listarAreas()])
  } catch (e) {
    error.value = e.message
  }
}

onMounted(() => {
  cargar()
  cargarCatalogos()
})
watch(filtroEstado, () => {
  aviso.value = ''
  cargar()
})

// ---------- 2. Nueva meta ----------
const formularioAbierto = ref(false)

function alGuardar(meta) {
  aviso.value = `Se definió la meta: ${TIPOS_REGISTRO[meta.rubro].etiqueta.toLowerCase()} de ${
    meta.area?.nombre ?? 'todo el campus'
  } a ${formatearCantidad(meta.valorObjetivo, 2)} ${meta.unidad} en «${meta.periodoObjetivo.nombre}».`
  if (filtroEstado.value && filtroEstado.value !== 'activa') filtroEstado.value = 'activa'
  else cargar()
}
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Metas de reducción"
      subtitulo="Fija un porcentaje de reducción por rubro y área. El valor objetivo se calcula con el consumo del periodo base."
    >
      <template #acciones>
        <button type="button" class="btn btn-primary" @click="formularioAbierto = true">
          <Plus :size="18" aria-hidden="true" />
          Nueva meta
        </button>
      </template>
    </PageHeader>

    <section class="card card-body" aria-label="Filtros">
      <div class="chips" role="group" aria-label="Estado de la meta">
        <button
          type="button"
          class="chip"
          :aria-pressed="filtroEstado === ''"
          @click="filtroEstado = ''"
        >
          Todas
        </button>
        <button
          v-for="(estado, clave) in ESTADOS_META"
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

    <div v-if="aviso" class="alert alert-success" role="status">{{ aviso }}</div>

    <section class="card" aria-label="Metas">
      <div v-if="error" class="estado">
        <div class="alert alert-danger" role="alert">
          <CircleExclamationPoint :size="18" aria-hidden="true" />
          {{ error }}
        </div>
        <button type="button" class="btn btn-secondary btn-sm" @click="cargar">Reintentar</button>
      </div>

      <p v-else-if="cargando && !metas.length" class="estado text-muted">Cargando metas…</p>

      <p v-else-if="!metas.length" class="estado text-muted">
        {{
          filtroEstado ? 'No hay metas con ese estado.' : 'Todavía no hay metas. Define la primera.'
        }}
      </p>

      <div v-else class="table-wrapper" :class="{ 'is-loading': cargando }" :aria-busy="cargando">
        <table class="table">
          <thead>
            <tr>
              <th scope="col">Rubro</th>
              <th scope="col">Área</th>
              <th scope="col" class="num">Reducción</th>
              <th scope="col">Base → objetivo</th>
              <th scope="col" class="num">Valor base</th>
              <th scope="col" class="num">Valor objetivo</th>
              <th scope="col" class="num">Avance</th>
              <th scope="col">Estado</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="meta in metas" :key="meta.id">
              <td class="nombre">{{ TIPOS_REGISTRO[meta.rubro]?.etiqueta ?? meta.rubro }}</td>
              <td>{{ meta.area?.nombre ?? 'Todo el campus' }}</td>
              <td class="num">{{ formatearCantidad(meta.porcentajeReduccion, 2) }} %</td>
              <td>{{ meta.periodoBase.nombre }} → {{ meta.periodoObjetivo.nombre }}</td>
              <td class="num">{{ formatearCantidad(meta.valorBase, 2) }} {{ meta.unidad }}</td>
              <td class="num objetivo">
                {{ formatearCantidad(meta.valorObjetivo, 2) }} {{ meta.unidad }}
              </td>
              <td class="num">
                <span :class="SEMAFOROS[meta.semaforo]?.clase" :title="`Semáforo ${meta.semaforo}`">
                  {{ formatearNumero(meta.porcentajeAvance) }} %
                </span>
              </td>
              <td>
                <span :class="ESTADOS_META[meta.estado]?.clase">
                  {{ ESTADOS_META[meta.estado]?.etiqueta ?? meta.estado }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <MetaFormDialog
      v-model:open="formularioAbierto"
      :periodos="periodos"
      :areas="areas"
      @guardado="alGuardar"
    />
  </div>
</template>

<style scoped>
.nombre {
  font-weight: 600;
}

.objetivo {
  font-weight: 600;
  color: var(--color-primary-dark);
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
