<script setup>
/**
 * Comparar periodos y áreas (RF16) · Administrador y Directivo.
 *
 * Periodos: de 2 a 4 (el más antiguo es la base), opcionalmente de una sola área.
 * Áreas: de 2 a 4 dentro del mismo periodo (la primera que se elige es la base).
 * Cada indicador se puede ver en absoluto, por persona o por día hábil.
 *   GET /api/indicadores/comparar?periodos=1,2,3[&area=2]   ·   ?areas=1,2&periodo=3
 */
import { computed, onMounted, ref, watch } from 'vue'
import { CircleExclamationPoint, TrendingDown, TrendingUp } from '@lucide/vue'

import BarrasHorizontales from '@/components/graficas/BarrasHorizontales.vue'
import LeyendaGrafica from '@/components/graficas/LeyendaGrafica.vue'
import TarjetaGrafica from '@/components/graficas/TarjetaGrafica.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { METRICAS, NORMALIZACIONES } from '@/constants/analitica'
import { useCatalogosAnalitica } from '@/composables/useCatalogosAnalitica'
import { compararIndicadores } from '@/services/analiticaService'
import { formatearCantidad, formatearNumero, formatearVariacion } from '@/utils/format'
import { COLORES_SERIE } from '@/utils/graficas'

const MAXIMO = 4
const DECIMALES = { absoluto: 1, porPersona: 3, porDiaHabil: 2 }

const catalogos = useCatalogosAnalitica()
const { areas, periodos, iniciados } = catalogos

const modo = ref('periodos') // 'periodos' | 'areas'
const normalizacion = ref('absoluto')
const periodosElegidos = ref([]) // ids
const areaFiltro = ref('') // en modo periodos
const areasElegidas = ref([]) // ids, en el orden en que se eligen (la primera es la base)
const periodoAreas = ref('') // en modo áreas

const listo = ref(false) // ya cargaron los catálogos y los valores iniciales
const resultado = ref(null)
const cargando = ref(false)
const error = ref('')
let consulta = 0

// Periodos elegidos en orden cronológico: el primero es la base
const periodosOrdenados = computed(() =>
  periodos.value.filter((p) => periodosElegidos.value.includes(p.id)).map((p) => p.id),
)

const faltan = computed(() => {
  const elegidos = modo.value === 'periodos' ? periodosElegidos.value : areasElegidas.value
  if (elegidos.length >= 2) return ''
  return modo.value === 'periodos' ? 'Elige al menos 2 periodos.' : 'Elige al menos 2 áreas.'
})

function alternar(lista, id) {
  const i = lista.value.indexOf(id)
  if (i >= 0) lista.value = lista.value.filter((x) => x !== id)
  else if (lista.value.length < MAXIMO) lista.value = [...lista.value, id]
}

async function comparar() {
  if (faltan.value) {
    resultado.value = null
    return
  }
  if (modo.value === 'areas' && !periodoAreas.value) return
  const filtros =
    modo.value === 'periodos'
      ? { periodos: periodosOrdenados.value.join(','), area: areaFiltro.value }
      : { areas: areasElegidas.value.join(','), periodo: periodoAreas.value }
  const numero = ++consulta
  cargando.value = true
  error.value = ''
  try {
    const respuesta = await compararIndicadores(filtros)
    if (numero === consulta) resultado.value = respuesta
  } catch (e) {
    if (numero === consulta) error.value = e.message
  } finally {
    if (numero === consulta) cargando.value = false
  }
}

onMounted(async () => {
  await catalogos.cargar()
  if (catalogos.error.value) {
    error.value = catalogos.error.value
    return
  }
  // Por defecto: los 3 periodos más recientes ya iniciados y las 3 primeras áreas
  const base = iniciados.value.length ? iniciados.value : periodos.value
  periodosElegidos.value = base.slice(-3).map((p) => p.id)
  areasElegidas.value = areas.value.slice(0, 3).map((a) => a.id)
  periodoAreas.value = await catalogos.periodoConDatos()
  listo.value = true
})

watch([listo, modo, periodosOrdenados, areaFiltro, areasElegidas, periodoAreas], () => {
  if (listo.value) comparar()
})

// ---------- Presentación ----------
const columnas = computed(() =>
  (resultado.value?.columnas ?? []).map((c, i) => ({
    ...c,
    color: COLORES_SERIE[i % COLORES_SERIE.length],
    esBase: i === 0,
  })),
)
const leyenda = computed(() =>
  columnas.value.map((c) => ({
    nombre: c.esBase ? `${c.etiqueta} (base)` : c.etiqueta,
    color: c.color,
  })),
)

const unidad = (metrica) =>
  `${METRICAS[metrica].unidad}${NORMALIZACIONES[normalizacion.value].sufijo}`

const graficas = computed(() =>
  Object.keys(METRICAS).map((metrica) => ({
    metrica,
    titulo: METRICAS[metrica].etiqueta,
    unidad: unidad(metrica),
    items: columnas.value.map((c) => {
      const variacion = c.variacionVsBase[normalizacion.value][metrica]?.porcentaje
      return {
        clave: c.etiqueta,
        etiqueta: c.etiqueta,
        valor: c[normalizacion.value][metrica] ?? 0,
        color: c.color,
        nota: c.esBase
          ? 'base'
          : variacion === null || variacion === undefined
            ? 'sin valor base para comparar'
            : `${formatearVariacion(variacion)} vs. base`,
      }
    }),
  })),
)

const valorizado = computed(() =>
  columnas.value.map((c) => ({
    clave: c.etiqueta,
    etiqueta: c.etiqueta,
    valor: c.porcentajeValorizado ?? 0,
    color: c.color,
    nota: c.esBase ? 'base' : diferenciaPuntos(c),
  })),
)

function diferenciaPuntos(c) {
  const base = columnas.value[0]?.porcentajeValorizado
  if (c.porcentajeValorizado === null || base === null || base === undefined) return 'sin dato'
  const d = c.porcentajeValorizado - base
  return `${d > 0 ? '+' : d < 0 ? '−' : ''}${formatearNumero(Math.abs(d), 1)} pts vs. base`
}

const valor = (v) =>
  v === null || v === undefined ? '—' : formatearCantidad(v, DECIMALES[normalizacion.value])

/** Sentido de la variación: en consumo y huella bajar es bueno; en % valorizado, subir. */
function tendencia(porcentaje, subirEsBueno = false) {
  if (porcentaje === null || porcentaje === undefined || porcentaje === 0) return null
  const sube = porcentaje > 0
  const bueno = sube === subirEsBueno
  return {
    icono: sube ? TrendingUp : TrendingDown,
    clase: bueno ? 'mejora' : 'empeora',
    texto: `${sube ? 'Aumentó' : 'Disminuyó'} ${formatearNumero(Math.abs(porcentaje), 1)} %`,
  }
}

// Tabla: valor de cada columna y, fuera de la base, el sentido de la variación
const filasTabla = computed(() =>
  graficas.value.map((g) => ({
    ...g,
    celdas: columnas.value.map((c) => ({
      clave: c.etiqueta,
      esBase: c.esBase,
      valor: valor(c[normalizacion.value][g.metrica]),
      cambio: c.esBase
        ? null
        : tendencia(c.variacionVsBase[normalizacion.value][g.metrica]?.porcentaje),
    })),
  })),
)

const subtitulo = computed(() => {
  if (!resultado.value) return ''
  const norma = NORMALIZACIONES[normalizacion.value].etiqueta.toLowerCase()
  if (resultado.value.modo === 'areas') {
    const nombres = (resultado.value.periodos ?? []).map((p) => p.nombre).join(', ')
    return `Áreas en ${nombres} · ${norma}`
  }
  const area =
    areas.value.find((a) => a.id === Number(areaFiltro.value))?.nombre ?? 'Todo el campus'
  return `${area} · ${norma}`
})
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Comparar periodos y áreas"
      subtitulo="Pon lado a lado periodos o áreas, en absoluto o normalizado por persona y por día hábil."
    />

    <section class="card card-body filtros" aria-label="Filtros">
      <div class="fila">
        <div class="grupo">
          <span id="c-modo" class="label">Comparar</span>
          <div class="chips" role="group" aria-labelledby="c-modo">
            <button
              type="button"
              class="chip"
              :aria-pressed="modo === 'periodos'"
              @click="modo = 'periodos'"
            >
              Periodos
            </button>
            <button
              type="button"
              class="chip"
              :aria-pressed="modo === 'areas'"
              @click="modo = 'areas'"
            >
              Áreas
            </button>
          </div>
        </div>
        <div class="grupo">
          <span id="c-norma" class="label">Mostrar</span>
          <div class="chips" role="group" aria-labelledby="c-norma">
            <button
              v-for="(n, clave) in NORMALIZACIONES"
              :key="clave"
              type="button"
              class="chip"
              :aria-pressed="normalizacion === clave"
              @click="normalizacion = clave"
            >
              {{ n.etiqueta }}
            </button>
          </div>
        </div>
      </div>

      <div v-if="modo === 'periodos'" class="fila">
        <div class="grupo crece">
          <span id="c-periodos" class="label">Periodos (de 2 a {{ MAXIMO }})</span>
          <div class="chips" role="group" aria-labelledby="c-periodos">
            <button
              v-for="p in periodos"
              :key="p.id"
              type="button"
              class="chip"
              :aria-pressed="periodosElegidos.includes(p.id)"
              :disabled="!periodosElegidos.includes(p.id) && periodosElegidos.length >= MAXIMO"
              @click="alternar(periodosElegidos, p.id)"
            >
              {{ p.nombre }}
            </button>
          </div>
          <p class="field-hint">El más antiguo de los elegidos es la base de la variación.</p>
        </div>
        <div class="field">
          <label class="label" for="c-area">Área</label>
          <select id="c-area" v-model="areaFiltro" class="select">
            <option value="">Todo el campus</option>
            <option v-for="a in areas" :key="a.id" :value="a.id">{{ a.nombre }}</option>
          </select>
        </div>
      </div>

      <div v-else class="fila">
        <div class="grupo crece">
          <span id="c-areas" class="label">Áreas (de 2 a {{ MAXIMO }})</span>
          <div class="chips" role="group" aria-labelledby="c-areas">
            <button
              v-for="a in areas"
              :key="a.id"
              type="button"
              class="chip"
              :aria-pressed="areasElegidas.includes(a.id)"
              :disabled="!areasElegidas.includes(a.id) && areasElegidas.length >= MAXIMO"
              @click="alternar(areasElegidas, a.id)"
            >
              {{ a.nombre }}
            </button>
          </div>
          <p class="field-hint">La primera área que elijas es la base de la variación.</p>
        </div>
        <div class="field">
          <label class="label" for="c-periodo">Periodo</label>
          <select id="c-periodo" v-model="periodoAreas" class="select">
            <option v-for="p in [...periodos].reverse()" :key="p.id" :value="p.id">
              {{ p.nombre }}
            </option>
          </select>
        </div>
      </div>
    </section>

    <div v-if="error" class="alert alert-danger" role="alert">
      <CircleExclamationPoint :size="18" aria-hidden="true" />
      {{ error }}
      <button type="button" class="btn btn-secondary btn-sm" @click="comparar">Reintentar</button>
    </div>

    <p v-else-if="!listo" class="card card-body text-muted">Cargando periodos y áreas…</p>

    <p v-else-if="faltan" class="alert alert-info" role="status">{{ faltan }}</p>

    <p v-else-if="cargando && !resultado" class="card card-body text-muted">Comparando…</p>

    <TarjetaGrafica
      v-else-if="resultado"
      :class="{ 'is-loading': cargando }"
      :aria-busy="cargando"
      :titulo="resultado.modo === 'areas' ? 'Comparativo por área' : 'Comparativo por periodo'"
      :subtitulo="subtitulo"
    >
      <template #leyenda>
        <LeyendaGrafica :items="leyenda" />
      </template>

      <div class="multiples">
        <div v-for="g in graficas" :key="g.metrica" class="multiple">
          <h3 class="multiple-titulo">
            {{ g.titulo }} <span class="text-muted">({{ g.unidad }})</span>
          </h3>
          <BarrasHorizontales
            :titulo="`${g.titulo} (${g.unidad})`"
            :unidad="g.unidad"
            :items="g.items"
            :decimales="DECIMALES[normalizacion]"
            :ordenar="false"
            :participacion="false"
          />
        </div>
        <div class="multiple">
          <h3 class="multiple-titulo">Residuos valorizados <span class="text-muted">(%)</span></h3>
          <BarrasHorizontales
            titulo="Residuos valorizados (%)"
            unidad="%"
            :items="valorizado"
            :ordenar="false"
            :participacion="false"
          />
        </div>
      </div>

      <template #tabla>
        <table class="table">
          <caption class="sr-only">
            Comparativo con la variación contra la base
          </caption>
          <thead>
            <tr>
              <th scope="col">Indicador</th>
              <th v-for="c in columnas" :key="c.etiqueta" scope="col" class="num">
                {{ c.etiqueta }}<span v-if="c.esBase" class="text-muted"> (base)</span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="fila in filasTabla" :key="fila.metrica">
              <th scope="row">
                {{ fila.titulo }} <span class="text-muted">({{ fila.unidad }})</span>
              </th>
              <td v-for="celda in fila.celdas" :key="celda.clave" class="num">
                {{ celda.valor }}
                <template v-if="!celda.esBase">
                  <br />
                  <small v-if="celda.cambio" class="variacion" :class="celda.cambio.clase">
                    <component :is="celda.cambio.icono" :size="12" aria-hidden="true" />
                    {{ celda.cambio.texto }}
                  </small>
                  <small v-else class="text-muted">Sin cambio o sin base</small>
                </template>
              </td>
            </tr>
            <tr>
              <th scope="row">Residuos valorizados <span class="text-muted">(%)</span></th>
              <td v-for="c in columnas" :key="c.etiqueta" class="num">
                {{
                  c.porcentajeValorizado === null
                    ? '—'
                    : `${formatearNumero(c.porcentajeValorizado, 1)} %`
                }}
                <template v-if="!c.esBase">
                  <br />
                  <small class="text-muted">{{ diferenciaPuntos(c) }}</small>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
        <p class="field-hint nota-tabla">
          En consumo y huella, disminuir es mejora; en residuos valorizados, aumentar es mejora.
        </p>
      </template>
    </TarjetaGrafica>
  </div>
</template>

<style scoped>
.filtros {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.fila {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: var(--space-4) var(--space-6);
}

.grupo {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.crece {
  flex: 1 1 22rem;
}

.fila .field {
  min-width: 14rem;
}

.chip:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.multiples {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(340px, 100%), 1fr));
  gap: var(--space-5) var(--space-6);
}

.multiple {
  min-width: 0;
}

.multiple-titulo {
  margin-bottom: var(--space-2);
  font-size: var(--text-sm);
  font-weight: 600;
}

.is-loading {
  opacity: 0.6;
  transition: opacity 0.15s;
}

.variacion {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-weight: 600;
}

.mejora {
  color: var(--color-success);
}

.empeora {
  color: var(--color-danger);
}

.nota-tabla {
  margin-top: var(--space-2);
}
</style>
