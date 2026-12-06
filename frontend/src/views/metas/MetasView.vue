<script setup>
/**
 * Metas de reducción (RF17) y su seguimiento (RF18) · Directivo.
 * Define metas por rubro y área; el sistema calcula el valor objetivo con el consumo del
 * periodo base. RF18: el backend recalcula el avance con el consumo del periodo objetivo
 *   Avance = (base − actual) / (base − objetivo) × 100 · verde ≥ 100 %, amarillo 50–99 %, rojo < 50 %
 */
import { computed, onMounted, ref, watch } from 'vue'
import { CircleExclamationPoint, Plus } from '@lucide/vue'

import MetaFormDialog from '@/components/metas/MetaFormDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { ESTADOS_META, SEMAFOROS, SIN_DATOS } from '@/constants/metas'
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

// ---------- 2. Seguimiento (RF18) ----------
// Cuántas metas hay en cada color del semáforo (y cuántas sin registros en su periodo objetivo)
const resumen = computed(() => {
  const conteo = { verde: 0, amarillo: 0, rojo: 0, sinDatos: 0 }
  for (const meta of metas.value) {
    if (meta.sinDatos) conteo.sinDatos++
    else if (meta.semaforo in conteo) conteo[meta.semaforo]++
  }
  return conteo
})

/** Ancho de la barra de avance: de 0 a 100 % (un avance negativo o mayor a 100 se recorta). */
const anchoBarra = (avance) => `${Math.min(100, Math.max(0, avance))}%`

// ---------- 3. Nueva meta ----------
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
      subtitulo="Fija un porcentaje de reducción por rubro y área, y sigue su avance con el consumo del periodo objetivo."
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

    <!-- RF18: resumen del semáforo -->
    <section v-if="metas.length" class="card card-body resumen" aria-label="Resumen del semáforo">
      <p v-for="(semaforo, clave) in SEMAFOROS" :key="clave" class="resumen-item">
        <span class="punto" :style="{ background: semaforo.color }" aria-hidden="true" />
        {{ semaforo.etiqueta }}: <strong>{{ resumen[clave] }}</strong>
      </p>
      <p v-if="resumen.sinDatos" class="resumen-item">
        <span class="punto" aria-hidden="true" />
        {{ SIN_DATOS.etiqueta }}: <strong>{{ resumen.sinDatos }}</strong>
      </p>
    </section>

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
              <th scope="col" class="num">Consumo actual</th>
              <th scope="col">Avance</th>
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
                <template v-if="meta.sinDatos">—</template>
                <template v-else>
                  {{ formatearCantidad(meta.valorActual, 2) }} {{ meta.unidad }}
                </template>
              </td>
              <td class="col-avance">
                <span v-if="meta.sinDatos" :class="SIN_DATOS.clase">{{ SIN_DATOS.etiqueta }}</span>
                <template v-else>
                  <div class="avance">
                    <span
                      :class="SEMAFOROS[meta.semaforo]?.clase"
                      :title="`Semáforo ${SEMAFOROS[meta.semaforo]?.etiqueta.toLowerCase()}`"
                    >
                      {{ formatearNumero(meta.porcentajeAvance, 1) }} %
                    </span>
                    <span v-if="meta.periodoObjetivoAbierto" class="parcial">parcial</span>
                  </div>
                  <div
                    class="barra"
                    role="progressbar"
                    :aria-valuenow="meta.porcentajeAvance"
                    aria-valuemin="0"
                    aria-valuemax="100"
                    :aria-label="`Avance de la meta: ${formatearNumero(meta.porcentajeAvance, 1)} %`"
                  >
                    <span
                      :style="{
                        width: anchoBarra(meta.porcentajeAvance),
                        background: SEMAFOROS[meta.semaforo]?.color,
                      }"
                    />
                  </div>
                </template>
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

      <p v-if="metas.length" class="nota">
        Avance = (base − actual) / (base − objetivo) × 100. Verde: 100 % o más · amarillo: 50 a 99 %
        · rojo: menos de 50 %. «Parcial»: el periodo objetivo sigue abierto y el avance cambia con
        cada registro.
      </p>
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

.resumen {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-5);
  font-size: var(--text-sm);
}

.resumen-item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.punto {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--color-text-subtle);
}

.col-avance {
  min-width: 150px;
}

.avance {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.parcial {
  font-size: var(--text-xs);
  color: var(--color-text-muted);
}

.barra {
  height: 6px;
  margin-top: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--color-neutral-bg);
}

.barra span {
  display: block;
  height: 100%;
  border-radius: 999px;
}

.nota {
  padding: var(--space-3) var(--space-5) var(--space-4);
  font-size: var(--text-xs);
  color: var(--color-text-muted);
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
