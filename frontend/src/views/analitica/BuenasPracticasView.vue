<script setup>
/**
 * Buenas prácticas (RF19) · todos los roles.
 *
 * Recomendaciones del catálogo ya priorizadas por el backend: primero los rubros con una meta en
 * rojo, luego los que más aumentaron contra el periodo anterior y al final por impacto esperado.
 *   GET /api/recomendaciones?periodo=6[&rubro=agua]
 */
import { computed, onMounted, ref, watch } from 'vue'
import { CircleExclamationPoint, Droplet, FileText, Trash, TrendingUp, Zap } from '@lucide/vue'

import PageHeader from '@/components/ui/PageHeader.vue'
import { PRIORIDADES, RUBROS } from '@/constants/analitica'
import { TIPOS_REGISTRO } from '@/constants/registros'
import { useCatalogosAnalitica } from '@/composables/useCatalogosAnalitica'
import { listarRecomendaciones } from '@/services/analiticaService'
import { formatearNumero } from '@/utils/format'

const ICONOS = { agua: Droplet, electricidad: Zap, papel: FileText, residuos: Trash }

const catalogos = useCatalogosAnalitica()
const { recientesPrimero, iniciados } = catalogos

const periodoId = ref('')
const rubro = ref('')
const recomendaciones = ref([])
const cargando = ref(true)
const error = ref('')
let consulta = 0

async function cargar() {
  const numero = ++consulta
  cargando.value = true
  error.value = ''
  try {
    const lista = await listarRecomendaciones({ periodo: periodoId.value, rubro: rubro.value })
    if (numero === consulta) recomendaciones.value = lista
  } catch (e) {
    if (numero === consulta) error.value = e.message
  } finally {
    if (numero === consulta) cargando.value = false
  }
}

onMounted(async () => {
  await catalogos.cargar({ conAreas: false })
  // Por defecto, el periodo más reciente que ya empezó (sin periodos, el backend usa el último)
  periodoId.value = iniciados.value.at(-1)?.id ?? recientesPrimero.value[0]?.id ?? ''
  if (!periodoId.value) cargar()
})

watch([periodoId, rubro], cargar)

const enRojo = computed(() => recomendaciones.value.filter((r) => r.metaEnRojo).length)
const conAumento = computed(
  () =>
    recomendaciones.value.filter((r) => r.aumentoPorcentaje !== null && r.aumentoPorcentaje > 0)
      .length,
)
// El catálogo usa ALTO / MEDIO / BAJO; seed.py guarda IMPACTO_ALTO, etc.
const prioridad = (criterio) =>
  PRIORIDADES[
    String(criterio ?? '')
      .toUpperCase()
      .replace(/^IMPACTO_/, '')
  ] ?? {
    etiqueta: criterio,
    clase: 'badge badge-neutral',
  }
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Buenas prácticas"
      subtitulo="Acciones para reducir el consumo, ordenadas según las metas en rojo y lo que más aumentó en el periodo."
    />

    <section class="card card-body filtros" aria-label="Filtros">
      <div class="field">
        <label class="label" for="b-periodo">Periodo</label>
        <select
          id="b-periodo"
          v-model="periodoId"
          class="select"
          :disabled="catalogos.cargando.value"
        >
          <option v-if="!recientesPrimero.length" value="">El más reciente</option>
          <option v-for="p in recientesPrimero" :key="p.id" :value="p.id">{{ p.nombre }}</option>
        </select>
      </div>
      <div class="grupo">
        <span id="b-rubro" class="label">Rubro</span>
        <div class="chips" role="group" aria-labelledby="b-rubro">
          <button type="button" class="chip" :aria-pressed="rubro === ''" @click="rubro = ''">
            Todos
          </button>
          <button
            v-for="clave in RUBROS"
            :key="clave"
            type="button"
            class="chip"
            :aria-pressed="rubro === clave"
            @click="rubro = clave"
          >
            {{ TIPOS_REGISTRO[clave].etiqueta }}
          </button>
        </div>
      </div>
    </section>

    <div v-if="error" class="alert alert-danger" role="alert">
      <CircleExclamationPoint :size="18" aria-hidden="true" />
      {{ error }}
      <button type="button" class="btn btn-secondary btn-sm" @click="cargar">Reintentar</button>
    </div>

    <p v-else-if="cargando && !recomendaciones.length" class="card card-body text-muted">
      Cargando recomendaciones…
    </p>

    <p v-else-if="!recomendaciones.length" class="card card-body text-muted">
      No hay recomendaciones para este rubro. El administrador puede precargar el catálogo con
      <code>flask precargar-recomendaciones</code>.
    </p>

    <template v-else>
      <p class="resumen" role="status">
        <strong>{{ formatearNumero(recomendaciones.length) }}</strong>
        {{ recomendaciones.length === 1 ? 'recomendación' : 'recomendaciones' }}
        <template v-if="enRojo">
          · <strong>{{ enRojo }}</strong> por una meta en rojo
        </template>
        <template v-if="conAumento">
          · <strong>{{ conAumento }}</strong> porque el consumo aumentó
        </template>
      </p>

      <ol class="lista" :class="{ 'is-loading': cargando }" :aria-busy="cargando">
        <li v-for="rec in recomendaciones" :key="rec.id" class="card card-body practica">
          <div class="etiquetas">
            <span class="badge badge-neutral rubro">
              <component :is="ICONOS[rec.rubro]" :size="12" aria-hidden="true" />
              {{ TIPOS_REGISTRO[rec.rubro]?.etiqueta ?? rec.rubro }}
            </span>
            <span :class="prioridad(rec.criterioPrioridad).clase">
              {{ prioridad(rec.criterioPrioridad).etiqueta }}
            </span>
            <span v-if="rec.metaEnRojo" class="badge badge-danger">
              <CircleExclamationPoint :size="12" aria-hidden="true" />
              Meta en rojo
            </span>
            <span v-if="rec.aumentoPorcentaje > 0" class="badge badge-warning">
              <TrendingUp :size="12" aria-hidden="true" />
              Aumentó {{ formatearNumero(rec.aumentoPorcentaje, 1) }} %
            </span>
          </div>
          <h2 class="titulo">{{ rec.titulo }}</h2>
          <p class="descripcion">{{ rec.descripcion }}</p>
          <p v-if="rec.recurso" class="recurso text-muted">Recurso: {{ rec.recurso }}</p>
        </li>
      </ol>
    </template>
  </div>
</template>

<style scoped>
.filtros {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: var(--space-4) var(--space-6);
}

.filtros .field {
  min-width: 14rem;
}

.grupo {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.resumen {
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}

.lista {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(320px, 100%), 1fr));
  gap: var(--space-4);
  margin: 0;
  padding: 0;
  list-style: none;
  transition: opacity 0.15s;
}

.lista.is-loading {
  opacity: 0.6;
}

.practica {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.etiquetas {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.etiquetas .badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.titulo {
  font-size: var(--text-md);
}

.descripcion {
  font-size: var(--text-sm);
  line-height: 1.5;
}

.recurso {
  margin-top: auto;
  font-size: var(--text-xs);
}
</style>
