<script setup>
/**
 * Huella de carbono (RF14) · Administrador y Directivo.
 *
 * kg CO₂e del periodo por fuente (GET /api/huella) y su evolución en los últimos 6 periodos
 * (GET /api/indicadores/tendencias). El administrador puede recalcular la huella del periodo
 * después de corregir un factor de emisión (POST /api/huella/recalcular).
 */
import { computed, onMounted, ref, watch } from 'vue'
import { CircleExclamationPoint, RefreshCw } from '@lucide/vue'

import BarrasHorizontales from '@/components/graficas/BarrasHorizontales.vue'
import GraficaLinea from '@/components/graficas/GraficaLinea.vue'
import TarjetaGrafica from '@/components/graficas/TarjetaGrafica.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { RUBROS, nombreCorto } from '@/constants/analitica'
import { TIPOS_REGISTRO } from '@/constants/registros'
import { ROLES } from '@/constants/roles'
import { useCatalogosAnalitica } from '@/composables/useCatalogosAnalitica'
import { obtenerHuella, obtenerTendencias, recalcularHuella } from '@/services/analiticaService'
import { useAuthStore } from '@/stores/auth'
import { formatearCantidad, formatearNumero } from '@/utils/format'

const auth = useAuthStore()
const esAdmin = computed(() => auth.rol === ROLES.ADMIN)

const catalogos = useCatalogosAnalitica()
const { areas, recientesPrimero, periodos } = catalogos

const periodoId = ref('')
const areaId = ref('')
const huella = ref(null)
const tendencia = ref(null)
const cargando = ref(true)
const error = ref('')
let consulta = 0

async function cargarDatos() {
  if (!periodoId.value) return
  const numero = ++consulta
  cargando.value = true
  error.value = ''
  try {
    const filtrosArea = { area: areaId.value }
    const [porFuente, serie] = await Promise.all([
      obtenerHuella({ periodo: periodoId.value, ...filtrosArea }),
      obtenerTendencias({ periodos: catalogos.ventana(periodoId.value).join(','), ...filtrosArea }),
    ])
    if (numero !== consulta) return
    huella.value = porFuente
    tendencia.value = serie
  } catch (e) {
    if (numero === consulta) error.value = e.message
  } finally {
    if (numero === consulta) cargando.value = false
  }
}

async function iniciar() {
  cargando.value = true
  await catalogos.cargar()
  if (catalogos.error.value) {
    error.value = catalogos.error.value
    cargando.value = false
    return
  }
  periodoId.value = await catalogos.periodoConDatos()
  if (!periodoId.value) cargando.value = false
}

onMounted(iniciar)
watch([periodoId, areaId], cargarDatos)

// ---------- Datos derivados ----------
const periodo = computed(() => periodos.value.find((p) => p.id === Number(periodoId.value)))
const nombreArea = computed(
  () => areas.value.find((a) => a.id === Number(areaId.value))?.nombre ?? 'todo el campus',
)
const actual = computed(() => tendencia.value?.periodos.at(-1) ?? null)

const fuentes = computed(() =>
  RUBROS.map((rubro) => ({
    clave: rubro,
    etiqueta: TIPOS_REGISTRO[rubro].etiqueta,
    valor: huella.value?.porFuente[rubro] ?? 0,
  })),
)
const fuentesOrdenadas = computed(() => [...fuentes.value].sort((a, b) => b.valor - a.valor))
const total = computed(() => huella.value?.total ?? 0)
const porcentaje = (valor) => (total.value ? (valor / total.value) * 100 : 0)

const etiquetas = computed(() => tendencia.value?.etiquetas ?? [])
const valoresSerie = computed(() => tendencia.value?.series.huella.total ?? [])

const cantidad = (valor, decimales = 1) =>
  valor === null || valor === undefined ? '—' : formatearCantidad(valor, decimales)

// ---------- Recalcular (solo administrador) ----------
const confirmando = ref(false)
const recalculando = ref(false)
const aviso = ref(null) // { tipo, texto }

async function recalcular() {
  recalculando.value = true
  aviso.value = null
  try {
    const { recalculados } = await recalcularHuella(Number(periodoId.value))
    const registros =
      recalculados === 1 ? '1 registro' : `${formatearNumero(recalculados)} registros`
    aviso.value = {
      tipo: 'success',
      texto: `Se recalculó la huella de ${registros} de ${periodo.value?.nombre}.`,
    }
    confirmando.value = false
    await cargarDatos()
  } catch (e) {
    aviso.value = { tipo: 'danger', texto: e.message }
    confirmando.value = false
  } finally {
    recalculando.value = false
  }
}
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Huella de carbono"
      subtitulo="Emisiones en kg de CO₂ equivalente, calculadas con el factor de emisión vigente de cada recurso."
    >
      <template v-if="esAdmin" #acciones>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="!periodoId || cargando"
          @click="confirmando = true"
        >
          <RefreshCw :size="16" aria-hidden="true" />
          Recalcular huella
        </button>
      </template>
    </PageHeader>

    <section class="card card-body filtros" aria-label="Filtros">
      <div class="field">
        <label class="label" for="h-periodo">Periodo</label>
        <select
          id="h-periodo"
          v-model="periodoId"
          class="select"
          :disabled="catalogos.cargando.value"
        >
          <option v-if="!recientesPrimero.length" value="">Sin periodos</option>
          <option v-for="p in recientesPrimero" :key="p.id" :value="p.id">{{ p.nombre }}</option>
        </select>
      </div>
      <div class="field">
        <label class="label" for="h-area">Área</label>
        <select id="h-area" v-model="areaId" class="select" :disabled="catalogos.cargando.value">
          <option value="">Todo el campus</option>
          <option v-for="a in areas" :key="a.id" :value="a.id">{{ a.nombre }}</option>
        </select>
      </div>
    </section>

    <div v-if="aviso" class="alert" :class="`alert-${aviso.tipo}`" role="status">
      {{ aviso.texto }}
    </div>

    <div v-if="error" class="alert alert-danger" role="alert">
      <CircleExclamationPoint :size="18" aria-hidden="true" />
      {{ error }}
      <button
        type="button"
        class="btn btn-secondary btn-sm"
        @click="huella ? cargarDatos() : iniciar()"
      >
        Reintentar
      </button>
    </div>

    <p v-else-if="cargando && !huella" class="card card-body text-muted">Calculando la huella…</p>

    <p v-else-if="!recientesPrimero.length" class="card card-body text-muted">
      Todavía no hay periodos de registro.
    </p>

    <div
      v-else-if="huella"
      class="contenido"
      :class="{ 'is-loading': cargando }"
      :aria-busy="cargando"
    >
      <section class="card card-body hero" aria-labelledby="titulo-total">
        <h2 id="titulo-total" class="hero-titulo">
          Huella total · {{ periodo?.nombre }}
          <span class="text-muted">· {{ nombreArea }}</span>
        </h2>
        <p class="hero-cifra">
          {{ formatearCantidad(total, 1) }}
          <span class="hero-unidad">kg CO₂e</span>
        </p>
        <dl v-if="actual" class="hero-detalle">
          <div v-if="total >= 1000">
            <dt>En toneladas</dt>
            <dd>{{ formatearCantidad(total / 1000, 2) }} t CO₂e</dd>
          </div>
          <div>
            <dt>Por persona</dt>
            <dd>{{ cantidad(actual.porPersona.huella, 2) }} kg CO₂e</dd>
          </div>
          <div>
            <dt>Por día hábil</dt>
            <dd>{{ cantidad(actual.porDiaHabil.huella, 1) }} kg CO₂e</dd>
          </div>
          <div>
            <dt>Mayor fuente</dt>
            <dd>
              {{ total ? fuentesOrdenadas[0].etiqueta : '—' }}
              <span v-if="total" class="text-muted">
                ({{ formatearNumero(porcentaje(fuentesOrdenadas[0].valor), 1) }} %)
              </span>
            </dd>
          </div>
        </dl>
        <p v-if="!total" class="text-muted">
          No hay emisiones calculadas para este periodo y área (sin registros vigentes o sin factor
          de emisión).
        </p>
      </section>

      <div class="graficas">
        <TarjetaGrafica
          titulo="Huella por fuente"
          subtitulo="kg CO₂e del periodo, de mayor a menor"
        >
          <BarrasHorizontales titulo="Huella por fuente" unidad="kg CO₂e" :items="fuentes" />

          <template #tabla>
            <table class="table">
              <caption class="sr-only">
                Huella por fuente
              </caption>
              <thead>
                <tr>
                  <th scope="col">Fuente</th>
                  <th scope="col" class="num">kg CO₂e</th>
                  <th scope="col" class="num">% del total</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="f in fuentesOrdenadas" :key="f.clave">
                  <th scope="row">{{ f.etiqueta }}</th>
                  <td class="num">{{ formatearCantidad(f.valor, 2) }}</td>
                  <td class="num">{{ formatearNumero(porcentaje(f.valor), 1) }} %</td>
                </tr>
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">Total</th>
                  <td class="num">{{ formatearCantidad(total, 2) }}</td>
                  <td class="num">{{ total ? '100 %' : '—' }}</td>
                </tr>
              </tfoot>
            </table>
          </template>
        </TarjetaGrafica>

        <TarjetaGrafica
          titulo="Evolución de la huella"
          :subtitulo="`kg CO₂e por periodo · últimos ${etiquetas.length} periodos`"
        >
          <GraficaLinea
            titulo="Huella de carbono"
            unidad="kg CO₂e"
            :etiquetas="etiquetas"
            :etiquetas-eje="etiquetas.map(nombreCorto)"
            :valores="valoresSerie"
          />

          <template #tabla>
            <table class="table">
              <caption class="sr-only">
                Huella por periodo
              </caption>
              <thead>
                <tr>
                  <th scope="col">Periodo</th>
                  <th scope="col" class="num">kg CO₂e</th>
                  <th scope="col" class="num">Por persona</th>
                  <th scope="col" class="num">Registros</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in tendencia.periodos" :key="p.periodo.id">
                  <th scope="row">{{ p.periodo.nombre }}</th>
                  <td class="num">{{ formatearCantidad(p.huella.total, 2) }}</td>
                  <td class="num">{{ cantidad(p.porPersona.huella, 3) }}</td>
                  <td class="num">{{ formatearNumero(p.registros) }}</td>
                </tr>
              </tbody>
            </table>
          </template>
        </TarjetaGrafica>
      </div>
    </div>

    <ConfirmDialog
      v-model:open="confirmando"
      titulo="¿Recalcular la huella del periodo?"
      texto-confirmar="Recalcular"
      :cargando="recalculando"
      @confirmar="recalcular"
    >
      <template #icono><RefreshCw :size="22" aria-hidden="true" /></template>
      Se vuelven a calcular las emisiones de todos los registros vigentes de
      <strong>{{ periodo?.nombre }}</strong> con los factores de emisión vigentes. Úsalo después de
      corregir un factor; queda registrado en la bitácora.
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.filtros {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-4);
}

.filtros .field {
  min-width: 14rem;
}

.contenido {
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
  transition: opacity 0.15s;
}

.contenido.is-loading {
  opacity: 0.6;
}

.hero {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.hero-titulo {
  font-size: var(--text-md);
}

.hero-cifra {
  color: var(--color-heading);
  font-size: 3rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
  line-height: 1.1;
}

.hero-unidad {
  color: var(--color-text-muted);
  font-size: var(--text-lg);
  font-weight: 500;
  letter-spacing: 0;
}

.hero-detalle {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2) var(--space-6);
  margin: 0;
}

.hero-detalle dt {
  color: var(--color-text-muted);
  font-size: var(--text-xs);
}

.hero-detalle dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.graficas {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(380px, 100%), 1fr));
  gap: var(--space-5);
}
</style>
