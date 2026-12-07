<script setup>
/**
 * Panel general (RF15) · todos los roles.
 *
 * Abre en el periodo más reciente con registros. Muestra la huella del periodo como cifra
 * principal, una tarjeta por rubro (con el reparto medido / estimado) y la tendencia de los
 * últimos 6 periodos. Todo sale de UNA llamada: GET /api/indicadores/tendencias?periodos=…
 * (el último periodo de la serie es el seleccionado). Abajo de las tarjetas va el avance de las
 * metas activas (RF18, GET /api/metas/seguimiento), que no depende del filtro.
 */
import { computed, onMounted, ref, watch } from 'vue'
import { CircleExclamationPoint, Droplet, FileText, Trash, Zap } from '@lucide/vue'

import BarraSegmentada from '@/components/graficas/BarraSegmentada.vue'
import GraficaColumnas from '@/components/graficas/GraficaColumnas.vue'
import LeyendaGrafica from '@/components/graficas/LeyendaGrafica.vue'
import TarjetaGrafica from '@/components/graficas/TarjetaGrafica.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { RUBROS, nombreCorto, unidadLegible } from '@/constants/analitica'
import { SEMAFOROS, SIN_DATOS } from '@/constants/metas'
import { TIPOS_REGISTRO } from '@/constants/registros'
import { ROLES } from '@/constants/roles'
import { useCatalogosAnalitica } from '@/composables/useCatalogosAnalitica'
import { obtenerTendencias } from '@/services/analiticaService'
import { obtenerSeguimientoMetas } from '@/services/metasService'
import { useAuthStore } from '@/stores/auth'
import { formatearCantidad, formatearNumero } from '@/utils/format'

const ICONOS = { agua: Droplet, electricidad: Zap, papel: FileText, residuos: Trash }
const MEDIDO = { nombre: 'Medido', color: 'var(--serie-1)' }
const ESTIMADO = { nombre: 'Estimado', color: 'var(--serie-2)' }

const auth = useAuthStore()
const verHuella = computed(() => [ROLES.ADMIN, ROLES.DIRECTIVO].includes(auth.rol))
const verMetas = computed(() => auth.rol === ROLES.DIRECTIVO) // la pantalla de metas es del directivo

const catalogos = useCatalogosAnalitica()
const { areas, recientesPrimero } = catalogos

const periodoId = ref('')
const areaId = ref('')
const datos = ref(null)
const cargando = ref(true)
const error = ref('')
let consulta = 0

async function cargarDatos() {
  const ids = catalogos.ventana(periodoId.value)
  if (!ids.length) return
  const numero = ++consulta
  cargando.value = true
  error.value = ''
  try {
    const respuesta = await obtenerTendencias({ periodos: ids.join(','), area: areaId.value })
    if (numero === consulta) datos.value = respuesta
  } catch (e) {
    if (numero === consulta) error.value = e.message
  } finally {
    if (numero === consulta) cargando.value = false
  }
}

// ---------- RF18 · Metas activas ----------
const seguimiento = ref(null) // { metas, resumen }; si falla, la tarjeta no se muestra

async function cargarMetas() {
  try {
    seguimiento.value = await obtenerSeguimientoMetas()
  } catch {
    seguimiento.value = null
  }
}

async function iniciar() {
  cargando.value = true
  cargarMetas()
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
const actual = computed(() => datos.value?.periodos.at(-1) ?? null)
const sinRegistros = computed(() => actual.value && actual.value.registros === 0)
const hayTendencia = computed(() => datos.value?.periodos.some((p) => p.registros > 0))
const nombreArea = computed(
  () => areas.value.find((a) => a.id === Number(areaId.value))?.nombre ?? 'todo el campus',
)

const tarjetas = computed(() =>
  RUBROS.map((rubro) => {
    const t = actual.value.totales[rubro]
    const tipo = TIPOS_REGISTRO[rubro]
    return {
      rubro,
      etiqueta: tipo.etiqueta,
      unidad: t.unidad,
      decimales: tipo.decimales,
      icono: ICONOS[rubro],
      total: t.total,
      porPersona: actual.value.porPersona[rubro],
      partes: [
        { ...MEDIDO, valor: t.medido },
        { ...ESTIMADO, valor: t.estimado },
      ],
      pctEstimado: t.total ? (t.estimado / t.total) * 100 : 0,
    }
  }),
)

const etiquetas = computed(() => datos.value?.etiquetas ?? [])
const etiquetasEje = computed(() => etiquetas.value.map(nombreCorto))
const seriesDe = (rubro) => [
  { ...MEDIDO, valores: datos.value.series[rubro].medido },
  { ...ESTIMADO, valores: datos.value.series[rubro].estimado },
]

const tieneDatos = (rubro) =>
  [...datos.value.series[rubro].medido, ...datos.value.series[rubro].estimado].some((v) => v > 0)

const metas = computed(() => seguimiento.value?.metas.slice(0, 5) ?? [])
const resumenMetas = computed(() => {
  const r = seguimiento.value?.resumen ?? {}
  return [
    ...Object.entries(SEMAFOROS).map(([clave, s]) => ({ clave, ...s, total: r[clave] ?? 0 })),
    { clave: 'sinDatos', ...SIN_DATOS, total: r.sinDatos ?? 0 },
  ].filter((item) => item.total > 0)
})
const estadoMeta = (meta) => (meta.sinDatos ? SIN_DATOS : (SEMAFOROS[meta.semaforo] ?? SIN_DATOS))
const anchoAvance = (meta) =>
  meta.sinDatos ? 0 : Math.max(0, Math.min(100, meta.porcentajeAvance))

const cantidad = (valor, decimales = 1) =>
  valor === null || valor === undefined ? '—' : formatearCantidad(valor, decimales)
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Panel general"
      subtitulo="Consumo de recursos y huella de carbono del plantel, medido y estimado."
    />

    <section class="card card-body filtros" aria-label="Filtros">
      <div class="field">
        <label class="label" for="p-periodo">Periodo</label>
        <select
          id="p-periodo"
          v-model="periodoId"
          class="select"
          :disabled="catalogos.cargando.value"
        >
          <option v-if="!recientesPrimero.length" value="">Sin periodos</option>
          <option v-for="p in recientesPrimero" :key="p.id" :value="p.id">{{ p.nombre }}</option>
        </select>
      </div>
      <div class="field">
        <label class="label" for="p-area">Área</label>
        <select id="p-area" v-model="areaId" class="select" :disabled="catalogos.cargando.value">
          <option value="">Todo el campus</option>
          <option v-for="a in areas" :key="a.id" :value="a.id">{{ a.nombre }}</option>
        </select>
      </div>
    </section>

    <div v-if="error" class="alert alert-danger" role="alert">
      <CircleExclamationPoint :size="18" aria-hidden="true" />
      {{ error }}
      <button
        type="button"
        class="btn btn-secondary btn-sm"
        @click="datos ? cargarDatos() : iniciar()"
      >
        Reintentar
      </button>
    </div>

    <p v-else-if="cargando && !datos" class="card card-body text-muted">Cargando indicadores…</p>

    <p v-else-if="!recientesPrimero.length" class="card card-body text-muted">
      Todavía no hay periodos de registro. El administrador los da de alta en «Periodos de
      registro».
    </p>

    <template v-else-if="actual">
      <div :class="{ 'is-loading': cargando }" :aria-busy="cargando" class="contenido">
        <div v-if="sinRegistros" class="alert alert-info" role="status">
          No hay registros vigentes de {{ nombreArea }} en {{ actual.periodo.nombre }}. Elige otro
          periodo o área.
        </div>

        <template v-else>
          <section class="card card-body hero" aria-labelledby="titulo-hero">
            <h2 id="titulo-hero" class="hero-titulo">
              Huella de carbono · {{ actual.periodo.nombre }}
              <span class="text-muted">· {{ nombreArea }}</span>
            </h2>
            <p class="hero-cifra">
              {{ formatearCantidad(actual.huella.total, 1) }}
              <span class="hero-unidad">{{ unidadLegible(actual.huella.unidad) }}</span>
            </p>
            <dl class="hero-detalle">
              <div>
                <dt>Por persona</dt>
                <dd>{{ cantidad(actual.porPersona.huella, 2) }} kg CO₂e</dd>
              </div>
              <div>
                <dt>Por día hábil</dt>
                <dd>{{ cantidad(actual.porDiaHabil.huella, 1) }} kg CO₂e</dd>
              </div>
              <div>
                <dt>Población</dt>
                <dd>{{ formatearNumero(actual.poblacion) }} personas</dd>
              </div>
              <div>
                <dt>Registros</dt>
                <dd>{{ formatearNumero(actual.registros) }}</dd>
              </div>
            </dl>
            <RouterLink v-if="verHuella" :to="{ name: 'huella' }" class="link">
              Ver la huella por fuente →
            </RouterLink>
          </section>

          <section class="tarjetas" aria-label="Consumo por rubro">
            <article v-for="t in tarjetas" :key="t.rubro" class="card card-body kpi">
              <h3 class="kpi-titulo">
                <component :is="t.icono" :size="16" aria-hidden="true" />
                {{ t.etiqueta }}
              </h3>
              <p class="kpi-cifra">
                {{ formatearCantidad(t.total, t.decimales) }}
                <span class="kpi-unidad">{{ t.unidad }}</span>
              </p>
              <p v-if="!t.total" class="kpi-nota text-muted">Sin registros en el periodo.</p>
              <template v-else>
                <BarraSegmentada :etiqueta="t.etiqueta" :partes="t.partes" />
                <p class="kpi-reparto">
                  <span><i class="muestra" :style="{ background: MEDIDO.color }" />Medido</span>
                  <span><i class="muestra" :style="{ background: ESTIMADO.color }" />Estimado</span>
                  <span class="text-muted">{{ formatearNumero(t.pctEstimado, 0) }} % estimado</span>
                </p>
                <p class="kpi-nota text-muted">
                  {{ cantidad(t.porPersona, 3) }} {{ t.unidad }} por persona
                </p>
              </template>
              <p v-if="t.rubro === 'residuos' && t.total" class="kpi-nota">
                <strong>{{ cantidad(actual.residuos.porcentajeValorizado, 1) }} %</strong>
                valorizado (reciclaje y composta)
              </p>
            </article>
          </section>
        </template>

        <section v-if="metas.length" class="card card-body metas" aria-labelledby="titulo-metas">
          <header class="metas-encabezado">
            <div>
              <h2 id="titulo-metas" class="metas-titulo">Metas de reducción</h2>
              <p class="text-muted metas-subtitulo">
                Avance de las metas activas con el consumo de su periodo objetivo.
              </p>
            </div>
            <ul class="metas-resumen" aria-label="Metas por color del semáforo">
              <li v-for="item in resumenMetas" :key="item.clave" :class="item.clase">
                {{ item.etiqueta }}: {{ item.total }}
              </li>
            </ul>
          </header>

          <ul class="metas-lista">
            <li v-for="meta in metas" :key="meta.id" class="meta">
              <div class="meta-nombre">
                <strong>{{ TIPOS_REGISTRO[meta.rubro]?.etiqueta ?? meta.rubro }}</strong>
                · {{ meta.area?.nombre ?? 'Todo el campus' }}
                <span class="text-muted meta-detalle">
                  −{{ formatearNumero(meta.porcentajeReduccion, 0) }} % ·
                  {{ meta.periodoBase.nombre }} → {{ meta.periodoObjetivo.nombre }}
                </span>
              </div>
              <span class="meta-pista" aria-hidden="true">
                <span
                  class="meta-barra"
                  :style="{
                    width: `${anchoAvance(meta)}%`,
                    background: SEMAFOROS[meta.semaforo]?.color,
                  }"
                />
              </span>
              <span class="meta-estado">
                <span :class="estadoMeta(meta).clase">
                  <template v-if="meta.sinDatos">{{ SIN_DATOS.etiqueta }}</template>
                  <template v-else>
                    {{ formatearNumero(meta.porcentajeAvance, 1) }} % ·
                    {{ estadoMeta(meta).etiqueta }}
                  </template>
                </span>
                <small v-if="meta.periodoObjetivoAbierto && !meta.sinDatos" class="text-muted">
                  parcial
                </small>
              </span>
            </li>
          </ul>

          <RouterLink v-if="verMetas" :to="{ name: 'metas' }" class="link">
            Ver todas las metas →
          </RouterLink>
        </section>

        <TarjetaGrafica
          v-if="hayTendencia"
          titulo="Tendencia por rubro"
          :subtitulo="`Últimos ${etiquetas.length} periodos hasta ${actual.periodo.nombre} · ${nombreArea}`"
        >
          <template #leyenda>
            <LeyendaGrafica :items="[MEDIDO, ESTIMADO]" />
          </template>

          <div class="multiples">
            <div v-for="rubro in RUBROS" :key="rubro" class="multiple">
              <h3 class="multiple-titulo">
                {{ TIPOS_REGISTRO[rubro].etiqueta }}
                <span class="text-muted">({{ datos.series[rubro].unidad }})</span>
              </h3>
              <GraficaColumnas
                v-if="tieneDatos(rubro)"
                :titulo="`${TIPOS_REGISTRO[rubro].etiqueta} por periodo`"
                :unidad="datos.series[rubro].unidad"
                :etiquetas="etiquetas"
                :etiquetas-eje="etiquetasEje"
                :series="seriesDe(rubro)"
                :alto="140"
                apilada
              />
              <p v-else class="vacio text-muted">Sin registros en estos periodos.</p>
            </div>
          </div>

          <template #tabla>
            <table class="table">
              <caption class="sr-only">
                Consumo por periodo y rubro (total y parte estimada)
              </caption>
              <thead>
                <tr>
                  <th scope="col">Periodo</th>
                  <th v-for="rubro in RUBROS" :key="rubro" scope="col" class="num">
                    {{ TIPOS_REGISTRO[rubro].etiqueta }} ({{ datos.series[rubro].unidad }})
                  </th>
                  <th scope="col" class="num">Huella (kg CO₂e)</th>
                  <th scope="col" class="num">Registros</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in datos.periodos" :key="p.periodo.id">
                  <th scope="row">{{ p.periodo.nombre }}</th>
                  <td v-for="rubro in RUBROS" :key="rubro" class="num">
                    {{ formatearCantidad(p.totales[rubro].total, 1) }}
                    <small v-if="p.totales[rubro].estimado" class="text-muted">
                      <br />est. {{ formatearCantidad(p.totales[rubro].estimado, 1) }}
                    </small>
                  </td>
                  <td class="num">{{ formatearCantidad(p.huella.total, 1) }}</td>
                  <td class="num">{{ formatearNumero(p.registros) }}</td>
                </tr>
              </tbody>
            </table>
          </template>
        </TarjetaGrafica>
      </div>
    </template>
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

.tarjetas {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(230px, 100%), 1fr));
  gap: var(--space-4);
}

.kpi {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.kpi-titulo {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--color-text-muted);
  font-size: var(--text-sm);
  font-weight: 600;
}

.kpi-cifra {
  color: var(--color-heading);
  font-size: var(--text-xl);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.kpi-unidad {
  color: var(--color-text-muted);
  font-size: var(--text-sm);
  font-weight: 500;
}

.kpi-reparto {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1) var(--space-3);
  font-size: var(--text-xs);
}

.kpi-reparto span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.muestra {
  width: 10px;
  height: 10px;
  border-radius: 2px;
}

.kpi-nota {
  font-size: var(--text-sm);
}

.metas {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.metas-encabezado {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
}

.metas-titulo {
  font-size: var(--text-md);
}

.metas-subtitulo {
  margin-top: 2px;
  font-size: var(--text-sm);
}

.metas-resumen,
.metas-lista {
  margin: 0;
  padding: 0;
  list-style: none;
}

.metas-resumen {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.metas-lista {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.meta {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(80px, 1fr) auto;
  align-items: center;
  gap: var(--space-2) var(--space-4);
  font-size: var(--text-sm);
}

.meta-detalle {
  display: block;
  font-size: var(--text-xs);
}

.meta-pista {
  display: block;
  height: 8px;
  border-radius: var(--radius-full);
  background: var(--color-neutral-bg);
  overflow: hidden;
}

.meta-barra {
  display: block;
  height: 100%;
  border-radius: var(--radius-full);
}

.meta-estado {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  white-space: nowrap;
}

@media (max-width: 560px) {
  .meta {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .meta-pista {
    grid-column: 1 / -1;
    grid-row: 2;
  }
}

.multiples {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(360px, 100%), 1fr));
  gap: var(--space-5) var(--space-6);
}

.multiple {
  min-width: 0;
}

.vacio {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 188px; /* lo mismo que una gráfica: 140 px + márgenes */
  border: 1px dashed var(--color-border);
  border-radius: var(--radius-md);
  font-size: var(--text-sm);
}

.multiple-titulo {
  margin-bottom: var(--space-1);
  font-size: var(--text-sm);
  font-weight: 600;
}
</style>
