<script setup>
/**
 * Reportes y exportación · Administrador y Directivo.
 *  - RF20 (ambos roles): reporte PDF de un periodo y reporte trimestral PIECC-IPN, con la vista
 *    previa de sus indicadores contra la línea base 2025.
 *  - RF21 (Administrador): exporta los registros de un periodo a Excel (.xlsx).
 */
import { computed, onMounted, ref } from 'vue'
import { CircleExclamationPoint, FileSpreadsheet, FileText } from '@lucide/vue'

import PageHeader from '@/components/ui/PageHeader.vue'
import { ESTADOS_PIECC, TRIMESTRES, unidadLegible } from '@/constants/analitica'
import { ROLES } from '@/constants/roles'
import { ESTADOS_PERIODO } from '@/constants/periodos'
import {
  descargarReportePdf,
  obtenerIndicadoresPiecc,
  obtenerTendencias,
} from '@/services/analiticaService'
import { guardarArchivo } from '@/services/api'
import { exportarRegistrosExcel } from '@/services/exportacionesService'
import { listarPeriodos } from '@/services/periodosService'
import { useAuthStore } from '@/stores/auth'
import { formatearCantidad, formatearNumero, formatearVariacion } from '@/utils/format'

const auth = useAuthStore()
const puedeExportar = computed(() => auth.rol === ROLES.ADMIN)

const periodos = ref([])
const periodoId = ref('')
const cargando = ref(false)
const errorCarga = ref('')

async function cargarPeriodos() {
  cargando.value = true
  errorCarga.value = ''
  try {
    periodos.value = await listarPeriodos() // del más reciente al más antiguo
    periodoId.value = periodos.value[0]?.id ?? ''
    periodoPdf.value = await periodoConRegistros()
  } catch (e) {
    errorCarga.value = e.message
  } finally {
    cargando.value = false
  }
}

onMounted(cargarPeriodos)

// ---------- RF21 · Exportar a Excel ----------
const exportando = ref(false)
const resultado = ref(null) // { tipo: 'success' | 'danger', texto }

async function exportar() {
  if (!periodoId.value) {
    resultado.value = { tipo: 'danger', texto: 'Elige el periodo que quieres exportar.' }
    return
  }
  exportando.value = true
  resultado.value = null
  try {
    const archivo = await exportarRegistrosExcel(periodoId.value)
    guardarArchivo(archivo)
    const registros =
      archivo.total === 1 ? '1 registro' : `${formatearNumero(archivo.total)} registros`
    resultado.value = {
      tipo: 'success',
      texto: `Se descargó «${archivo.nombre}» con ${registros}.`,
    }
  } catch (e) {
    resultado.value = { tipo: 'danger', texto: e.message }
  } finally {
    exportando.value = false
  }
}

// ---------- RF20 · Reporte PDF de un periodo ----------
const periodoPdf = ref('')

/** Para el PDF se propone el periodo más reciente (ya iniciado) que tiene registros. */
async function periodoConRegistros() {
  const hoyIso = new Date().toLocaleDateString('en-CA')
  const candidatos = periodos.value.filter((p) => p.fechaInicio <= hoyIso).slice(0, 6)
  if (!candidatos.length) return periodos.value[0]?.id ?? ''
  try {
    const { periodos: serie } = await obtenerTendencias({
      periodos: candidatos.map((p) => p.id).join(','),
    })
    return serie.filter((s) => s.registros > 0).at(-1)?.periodo.id ?? candidatos[0].id
  } catch {
    return candidatos[0].id
  }
}
const generandoPdf = ref(false)
const resultadoPdf = ref(null)

async function descargarPdfPeriodo() {
  const id = periodoPdf.value
  if (!id) {
    resultadoPdf.value = { tipo: 'danger', texto: 'Elige el periodo del reporte.' }
    return
  }
  generandoPdf.value = true
  resultadoPdf.value = null
  try {
    const archivo = await descargarReportePdf({ periodo: id })
    resultadoPdf.value = { tipo: 'success', texto: `Se descargó «${archivo.nombre}».` }
  } catch (e) {
    resultadoPdf.value = { tipo: 'danger', texto: e.message }
  } finally {
    generandoPdf.value = false
  }
}

// ---------- RF20 · Reporte trimestral PIECC-IPN ----------
const hoy = new Date()
const anioActual = hoy.getFullYear()
const anio = ref(anioActual)
const trimestre = ref(Math.floor(hoy.getMonth() / 3) + 1)
const anios = computed(() => {
  const desdePeriodos = periodos.value.map((p) => Number(p.fechaInicio.slice(0, 4)))
  const lista = new Set([anioActual, ...desdePeriodos])
  return [...lista].sort((a, b) => b - a)
})

const piecc = ref(null)
const consultandoPiecc = ref(false)
const errorPiecc = ref('')
const generandoTrimestral = ref(false)
const resultadoTrimestral = ref(null)

function limpiarPiecc() {
  piecc.value = null
  errorPiecc.value = ''
  resultadoTrimestral.value = null
}

async function verIndicadores() {
  consultandoPiecc.value = true
  limpiarPiecc()
  try {
    piecc.value = await obtenerIndicadoresPiecc(anio.value, trimestre.value)
  } catch (e) {
    errorPiecc.value = e.status === 404 ? `${e.message} Elige otro trimestre.` : e.message
  } finally {
    consultandoPiecc.value = false
  }
}

async function descargarTrimestral() {
  generandoTrimestral.value = true
  resultadoTrimestral.value = null
  try {
    const archivo = await descargarReportePdf({ anio: anio.value, trimestre: trimestre.value })
    resultadoTrimestral.value = { tipo: 'success', texto: `Se descargó «${archivo.nombre}».` }
  } catch (e) {
    const texto = e.status === 404 ? `${e.message} Elige otro trimestre.` : e.message
    resultadoTrimestral.value = { tipo: 'danger', texto }
  } finally {
    generandoTrimestral.value = false
  }
}

const valorPiecc = (valor, unidad) =>
  valor === null || valor === undefined
    ? '—'
    : `${formatearCantidad(valor, unidad === '%' ? 1 : 3)} ${unidadLegible(unidad)}`
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Reportes y exportación"
      subtitulo="Descarga los datos capturados para analizarlos o respaldarlos."
    />

    <section v-if="puedeExportar" class="card card-body tarjeta" aria-labelledby="titulo-excel">
      <FileSpreadsheet :size="28" class="icono" aria-hidden="true" />
      <div class="contenido">
        <h2 id="titulo-excel">Exportar registros a Excel</h2>
        <p class="text-muted">
          Un archivo .xlsx con todos los registros del periodo (consumos y residuos): folio, fecha,
          área, cantidad, emisiones, capturista y evidencias.
        </p>

        <div v-if="errorCarga" class="alert alert-danger" role="alert">
          <CircleExclamationPoint :size="18" aria-hidden="true" />
          {{ errorCarga }}
          <button type="button" class="btn btn-secondary btn-sm" @click="cargarPeriodos">
            Reintentar
          </button>
        </div>

        <form v-else class="exportar" novalidate @submit.prevent="exportar">
          <div class="field">
            <label class="label" for="e-periodo">Periodo</label>
            <select
              id="e-periodo"
              v-model="periodoId"
              class="select"
              :disabled="cargando || !periodos.length"
            >
              <option v-if="cargando" value="">Cargando periodos…</option>
              <option v-else-if="!periodos.length" value="">No hay periodos</option>
              <option v-for="p in periodos" :key="p.id" :value="p.id">
                {{ p.nombre }} · {{ ESTADOS_PERIODO[p.estado]?.etiqueta }}
              </option>
            </select>
          </div>
          <button type="submit" class="btn btn-primary" :disabled="exportando || !periodoId">
            {{ exportando ? 'Generando…' : 'Descargar Excel' }}
          </button>
        </form>

        <div v-if="resultado" class="alert" :class="`alert-${resultado.tipo}`" role="status">
          {{ resultado.texto }}
        </div>
      </div>
    </section>

    <section class="card card-body tarjeta" aria-labelledby="titulo-pdf">
      <FileText :size="28" class="icono" aria-hidden="true" />
      <div class="contenido">
        <h2 id="titulo-pdf">Reporte en PDF</h2>
        <p class="text-muted">
          Indicadores del periodo, gráficas de consumo, huella de carbono por fuente, avance de
          metas y recomendaciones prioritarias.
        </p>

        <div v-if="errorCarga" class="alert alert-danger" role="alert">
          <CircleExclamationPoint :size="18" aria-hidden="true" />
          {{ errorCarga }}
          <button type="button" class="btn btn-secondary btn-sm" @click="cargarPeriodos">
            Reintentar
          </button>
        </div>

        <form v-else class="exportar" novalidate @submit.prevent="descargarPdfPeriodo">
          <div class="field">
            <label class="label" for="pdf-periodo">Periodo</label>
            <select
              id="pdf-periodo"
              v-model="periodoPdf"
              class="select"
              :disabled="cargando || !periodos.length"
            >
              <option v-if="cargando" value="">Cargando periodos…</option>
              <option v-else-if="!periodos.length" value="">No hay periodos</option>
              <option v-for="p in periodos" :key="p.id" :value="p.id">
                {{ p.nombre }} · {{ ESTADOS_PERIODO[p.estado]?.etiqueta }}
              </option>
            </select>
          </div>
          <button type="submit" class="btn btn-primary" :disabled="generandoPdf || !periodoPdf">
            {{ generandoPdf ? 'Generando…' : 'Descargar PDF' }}
          </button>
        </form>

        <div v-if="resultadoPdf" class="alert" :class="`alert-${resultadoPdf.tipo}`" role="status">
          {{ resultadoPdf.texto }}
        </div>

        <hr class="separador" />

        <h3 id="titulo-piecc">Reporte trimestral PIECC-IPN</h3>
        <p class="text-muted">
          Los indicadores del Programa Institucional de Eficiencia y Cambio Climático del trimestre,
          contra el mismo trimestre de la línea base 2025.
        </p>

        <form
          class="exportar"
          novalidate
          aria-labelledby="titulo-piecc"
          @submit.prevent="verIndicadores"
        >
          <div class="field campo-corto">
            <label class="label" for="piecc-anio">Año</label>
            <select id="piecc-anio" v-model="anio" class="select" @change="limpiarPiecc">
              <option v-for="a in anios" :key="a" :value="a">{{ a }}</option>
            </select>
          </div>
          <div class="field">
            <label class="label" for="piecc-trimestre">Trimestre</label>
            <select id="piecc-trimestre" v-model="trimestre" class="select" @change="limpiarPiecc">
              <option v-for="(nombre, t) in TRIMESTRES" :key="t" :value="Number(t)">
                {{ nombre }}
              </option>
            </select>
          </div>
          <button type="submit" class="btn btn-secondary" :disabled="consultandoPiecc">
            {{ consultandoPiecc ? 'Consultando…' : 'Ver indicadores' }}
          </button>
          <button
            type="button"
            class="btn btn-primary"
            :disabled="generandoTrimestral"
            @click="descargarTrimestral"
          >
            {{ generandoTrimestral ? 'Generando…' : 'Descargar PDF trimestral' }}
          </button>
        </form>

        <div v-if="errorPiecc" class="alert alert-warning" role="status">{{ errorPiecc }}</div>
        <div
          v-if="resultadoTrimestral"
          class="alert"
          :class="`alert-${resultadoTrimestral.tipo}`"
          role="status"
        >
          {{ resultadoTrimestral.texto }}
        </div>

        <div v-if="piecc" class="table-wrapper">
          <table class="table">
            <caption class="leyenda-tabla">
              T{{
                piecc.trimestre
              }}
              {{
                piecc.anio
              }}:
              {{
                piecc.periodos.join(', ')
              }}
              <template v-if="piecc.periodosBase.length">
                · línea base {{ piecc.anioBase }}: {{ piecc.periodosBase.join(', ') }}
              </template>
              <template v-else> · sin periodos de {{ piecc.anioBase }} para la línea base</template>
            </caption>
            <thead>
              <tr>
                <th scope="col">Indicador</th>
                <th scope="col" class="num">Valor</th>
                <th scope="col" class="num">Línea base</th>
                <th scope="col" class="num">Variación</th>
                <th scope="col">Estado</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="fila in piecc.indicadores" :key="fila.clave">
                <th scope="row">{{ fila.indicador }}</th>
                <td class="num">{{ valorPiecc(fila.valor, fila.unidad) }}</td>
                <td class="num">{{ valorPiecc(fila.lineaBase, fila.unidad) }}</td>
                <td class="num">{{ formatearVariacion(fila.variacionPorcentaje) }}</td>
                <td>
                  <span :class="ESTADOS_PIECC[fila.estado]?.clase ?? 'badge badge-neutral'">
                    {{ fila.estado }}
                  </span>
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
.tarjeta {
  display: flex;
  gap: var(--space-4);
  align-items: flex-start;
}

.icono {
  flex-shrink: 0;
  color: var(--color-primary);
}

.contenido {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  flex: 1;
}

.exportar {
  display: flex;
  gap: var(--space-3);
  align-items: flex-end;
  flex-wrap: wrap;
}

.exportar .field {
  min-width: 16rem;
}

.exportar .campo-corto {
  min-width: 7rem;
}

.separador {
  margin: var(--space-2) 0;
  border: none;
  border-top: 1px solid var(--color-border);
}

h3 {
  font-size: var(--text-md);
}

.leyenda-tabla {
  padding-bottom: var(--space-2);
  color: var(--color-text-muted);
  font-size: var(--text-xs);
  text-align: left;
}
</style>
