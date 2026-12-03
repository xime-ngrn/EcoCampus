<script setup>
/**
 * RF8 · Registrar consumo eléctrico   (diseño basado en "Registrar residuos", Ilustración 66)
 *
 * Entrada:  tipo de ingreso (lectura directa o estimación proxy), kWh o inventario de equipos,
 *           periodo abierto (RF5), área, observaciones y evidencia (RF11).
 * Salida:   confirmación del registro con folio, kWh y kg CO₂e.
 *
 * Flujo:
 *  1. Carga los periodos abiertos (RF5) y el catálogo (áreas, rango esperado y factor de emisión)
 *  2. Lectura directa → kWh del recibo/medidor.
 *     Estimación     → kWh = Σ (cantidad × potencia × horas × días) / 1,000
 *  3. Valida en vivo; si el consumo sale del rango esperado, pide justificación
 *  4. Envía al servicio (el backend recalcula kWh y emisiones) y muestra la confirmación
 *  5. Si hay cambios sin guardar, pregunta antes de salir de la pantalla
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRouter } from 'vue-router'
import {
  CircleCheck,
  CircleExclamationPoint,
  Paperclip,
  TriangleExclamationPoint,
} from '@lucide/vue'

import InventarioEquipos from '@/components/captura/InventarioEquipos.vue'
import ResumenEmisiones from '@/components/captura/ResumenEmisiones.vue'
import TiposConsumoNav from '@/components/captura/TiposConsumoNav.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import FileDropzone from '@/components/ui/FileDropzone.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { LIMITES_ELECTRICIDAD as LIMITES, TIPOS_INGRESO } from '@/constants/electricidad'
import { VALIDACIONES } from '@/constants/registros'
import { obtenerCatalogoElectricidad } from '@/services/catalogosService'
import { listarPeriodos } from '@/services/periodosService'
import { guardarArchivo } from '@/services/api'
import { descargarEvidencia, registrarConsumoElectrico } from '@/services/registrosService'
import { calcularEmisiones, diasNaturales } from '@/utils/calculos'
import {
  crearEquipo,
  kwhDeEquipo,
  kwhEstimado,
  nombreEquipo,
  validarEquipo,
} from '@/utils/electricidad'
import {
  formatearCantidad,
  formatearFecha,
  formatearNumero,
  formatearTamanoArchivo,
} from '@/utils/format'

const router = useRouter()

// ---------- 1. Datos de apoyo (periodos y catálogo) ----------
const periodos = ref([])
const catalogo = ref(null) // { areas, rangoKwh, factor }
const cargando = ref(true)
const errorCarga = ref('')

async function cargarDatos() {
  cargando.value = true
  errorCarga.value = ''
  try {
    const [abiertos, catalogoElectricidad] = await Promise.all([
      listarPeriodos({ estado: 'abierto' }),
      obtenerCatalogoElectricidad(),
    ])
    periodos.value = abiertos
    catalogo.value = catalogoElectricidad
    Object.assign(form, formularioVacio())
  } catch (e) {
    errorCarga.value = e.message
  } finally {
    cargando.value = false
  }
}

onMounted(cargarDatos)

// ---------- 2. Formulario ----------
function formularioVacio() {
  const primerPeriodo = periodos.value[0]
  return {
    tipoIngreso: 'lectura',
    periodoId: primerPeriodo?.id ?? '',
    areaId: '',
    // Lectura directa
    kwh: null,
    // Estimación proxy (días de uso sugeridos = días hábiles del periodo)
    equipos: [crearEquipo(primerPeriodo?.diasHabiles ?? null)],
    // Comunes
    observaciones: '',
    evidencia: null,
  }
}

const form = reactive(formularioVacio())

const esLectura = computed(() => form.tipoIngreso === 'lectura')
const periodo = computed(() => periodos.value.find((p) => p.id === form.periodoId) ?? null)
const diasPorDefecto = computed(() => periodo.value?.diasHabiles ?? null)
// Un equipo no puede usarse más días de los que dura el periodo (el backend aplica la misma regla)
const diasMax = computed(() =>
  periodo.value ? diasNaturales(periodo.value.fechaInicio, periodo.value.fechaFin) : 31,
)

// Área (o medidor) elegida y rango esperado de kWh del catálogo
const ubicacion = computed(() => catalogo.value?.areas.find((a) => a.id === form.areaId) ?? null)
const rangoKwh = computed(() => catalogo.value?.rangoKwh ?? null)

// ---------- 3. Cálculos en vivo ----------
const kwhTotal = computed(() => {
  if (!esLectura.value) return kwhEstimado(form.equipos)
  return Number(form.kwh) > 0 ? Number(form.kwh) : 0
})

const emisiones = computed(() =>
  catalogo.value ? calcularEmisiones(kwhTotal.value, catalogo.value.factor.valor) : 0,
)

const desglose = computed(() =>
  esLectura.value
    ? []
    : form.equipos.map((e) => ({ etiqueta: nombreEquipo(e), valor: kwhDeEquipo(e) })),
)

const fueraDeRango = computed(() => {
  const rango = rangoKwh.value
  if (!rango || kwhTotal.value <= 0) return false
  return kwhTotal.value < rango.min || kwhTotal.value > rango.max
})

// ---------- 4. Validación (se calcula siempre; se muestra después del primer intento) ----------
const intentado = ref(false)

const erroresEquipos = computed(() =>
  form.equipos.map((equipo) => validarEquipo(equipo, { diasMax: diasMax.value })),
)

const errores = computed(() => {
  const e = {}
  if (!periodo.value) e.periodoId = 'Elige el periodo.'
  if (!form.areaId) e.areaId = esLectura.value ? 'Elige el medidor o área.' : 'Elige el área.'

  if (esLectura.value) {
    if (form.kwh === null || form.kwh === '') e.kwh = 'Escribe el consumo del periodo.'
    else if (!(form.kwh > 0 && form.kwh <= LIMITES.kwhMax)) {
      e.kwh = `Debe ser mayor a 0 y máximo ${formatearNumero(LIMITES.kwhMax)} kWh.`
    }
    if (!form.evidencia) e.evidencia = 'Adjunta el recibo de CFE o la foto del medidor.'
  } else if (erroresEquipos.value.some((fila) => Object.keys(fila).length)) {
    e.equipos = 'Revisa los datos del inventario.'
  }

  if (fueraDeRango.value && !form.observaciones.trim()) {
    e.observaciones = 'Explica por qué el consumo está fuera del rango esperado.'
  }
  return e
})

const esValido = computed(() => Object.keys(errores.value).length === 0)

// Errores por campo que regresó el backend (422). Se borran en cuanto se cambia el formulario.
const erroresServidor = ref({})
watch(form, () => (erroresServidor.value = {}), { deep: true })

/** Mensaje de error de un campo, solo si ya se intentó guardar. */
function errorDe(campo) {
  if (!intentado.value) return ''
  return errores.value[campo] ?? erroresServidor.value[campo] ?? ''
}

// ---------- 5. Guardar ----------
const formulario = ref(null)
const tituloConfirmacion = ref(null)
const enviando = ref(false)
const errorEnvio = ref('')
const confirmacion = ref(null) // respuesta del servicio + resumen para mostrar

async function guardar() {
  intentado.value = true
  errorEnvio.value = ''
  erroresServidor.value = {}
  if (!esValido.value) {
    await nextTick()
    formulario.value?.querySelector('[aria-invalid="true"]')?.focus()
    return
  }

  enviando.value = true
  try {
    const respuesta = await registrarConsumoElectrico(armarDatos(), form.evidencia)
    confirmacion.value = {
      ...respuesta,
      detalle: [
        periodo.value.nombre,
        ubicacion.value.nombre,
        TIPOS_INGRESO[form.tipoIngreso].etiqueta,
      ].join(' · '),
    }
    await nextTick()
    tituloConfirmacion.value?.focus()
  } catch (e) {
    // 422: el backend marca los campos con error; se muestran junto a cada campo
    erroresServidor.value = e.datos?.errores ?? {}
    errorEnvio.value = e.message
  } finally {
    enviando.value = false
  }
}

// Solo se manda lo del tipo de ingreso elegido (ver contrato en registrosService.js)
function armarDatos() {
  const comunes = {
    periodoId: form.periodoId,
    tipoIngreso: form.tipoIngreso,
    areaId: form.areaId,
    observaciones: form.observaciones.trim(),
  }
  if (esLectura.value) return { ...comunes, kwh: form.kwh }

  return {
    ...comunes,
    equipos: form.equipos.map(({ tipo, descripcion, cantidad, potenciaW, horasDia, dias }) => ({
      tipo,
      descripcion: descripcion.trim(),
      cantidad,
      potenciaW,
      horasDia,
      dias,
    })),
  }
}

function registrarOtro() {
  Object.assign(form, formularioVacio())
  intentado.value = false
  errorEnvio.value = ''
  errorEvidencia.value = ''
  confirmacion.value = null
}

// RF11: el archivo guardado en el servidor (se descarga con el token de la sesión)
const errorEvidencia = ref('')
async function verEvidencia(evidencia) {
  errorEvidencia.value = ''
  try {
    guardarArchivo(await descargarEvidencia(evidencia))
  } catch (e) {
    errorEvidencia.value = e.message
  }
}

// ---------- 6. Cambios sin guardar ----------
const sucio = computed(() => {
  if (confirmacion.value) return false
  const { kwh, areaId, observaciones, evidencia, equipos } = form
  return Boolean(
    kwh ||
    areaId ||
    observaciones.trim() ||
    evidencia ||
    equipos.some((e) => e.tipo || e.cantidad || e.potenciaW || e.horasDia),
  )
})

const dialogoSalir = ref(false)
const destinoPendiente = ref(null)
let salirSinGuardar = false

onBeforeRouteLeave((to) => {
  // Cerrar sesión ya pidió confirmación en el menú lateral
  if (salirSinGuardar || !sucio.value || to.name === 'login') return true
  destinoPendiente.value = to.fullPath
  dialogoSalir.value = true
  return false
})

function descartarYSalir() {
  salirSinGuardar = true
  dialogoSalir.value = false
  router.push(destinoPendiente.value)
}

// Recargar o cerrar la pestaña del navegador
function avisarAntesDeCerrar(evento) {
  if (sucio.value) evento.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', avisarAntesDeCerrar))
onBeforeUnmount(() => window.removeEventListener('beforeunload', avisarAntesDeCerrar))
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Registrar consumo eléctrico"
      subtitulo="Captura los kWh del periodo con la lectura del medidor o estímalos con el inventario de equipos."
    >
      <template v-if="periodo" #acciones>
        <span class="badge badge-success periodo-badge">
          <span class="punto" aria-hidden="true" />
          Periodo abierto: {{ periodo.nombre }} · termina el {{ formatearFecha(periodo.fechaFin) }}
        </span>
      </template>
    </PageHeader>

    <TiposConsumoNav />

    <!-- Estados previos al formulario -->
    <p v-if="cargando" class="card card-body text-muted">Cargando periodo y catálogos…</p>

    <section v-else-if="errorCarga" class="card card-body estado">
      <div class="alert alert-danger" role="alert">
        <CircleExclamationPoint :size="18" aria-hidden="true" />
        {{ errorCarga }}
      </div>
      <button type="button" class="btn btn-secondary btn-sm" @click="cargarDatos">
        Reintentar
      </button>
    </section>

    <section v-else-if="!periodos.length" class="card card-body">
      <div class="alert alert-warning" role="status">
        <TriangleExclamationPoint :size="18" aria-hidden="true" />
        <p>
          <strong>No hay un periodo de captura abierto.</strong>
          El administrador debe abrirlo en «Periodos de registro».
        </p>
      </div>
    </section>

    <!-- Confirmación (salida del RF8) -->
    <section v-else-if="confirmacion" class="card card-body confirmacion" role="status">
      <CircleCheck :size="36" class="confirmacion-icono" aria-hidden="true" />
      <div>
        <h2 ref="tituloConfirmacion" tabindex="-1">Consumo eléctrico registrado</h2>
        <p class="text-muted">{{ confirmacion.detalle }}</p>
        <p class="text-muted">
          Ya está disponible para la huella de carbono, los indicadores y los reportes.
        </p>
        <p v-for="evidencia in confirmacion.evidencias" :key="evidencia.id" class="evidencia">
          <Paperclip :size="14" aria-hidden="true" />
          Evidencia adjunta:
          <button type="button" class="link" @click="verEvidencia(evidencia)">
            {{ evidencia.nombre }}
          </button>
          <span class="text-muted">({{ formatearTamanoArchivo(evidencia.bytes) }})</span>
        </p>
        <p v-if="errorEvidencia" class="field-error">{{ errorEvidencia }}</p>
      </div>
      <dl class="confirmacion-datos">
        <div>
          <dt>Folio</dt>
          <dd>{{ confirmacion.folio }}</dd>
        </div>
        <div>
          <dt>Consumo</dt>
          <dd>{{ formatearCantidad(confirmacion.kwh) }} kWh</dd>
        </div>
        <div>
          <dt>Emisiones</dt>
          <dd>{{ formatearNumero(confirmacion.kgCO2e) }} kg CO₂e</dd>
        </div>
        <div>
          <dt>Validación</dt>
          <dd>
            <span :class="VALIDACIONES[confirmacion.validacion].clase">
              {{ VALIDACIONES[confirmacion.validacion].etiqueta }}
            </span>
          </dd>
        </div>
      </dl>
      <div class="acciones">
        <button type="button" class="btn btn-primary" @click="registrarOtro">
          Registrar otro consumo
        </button>
        <RouterLink :to="{ name: 'mis-registros' }" class="link">Ver mis registros</RouterLink>
      </div>
    </section>

    <!-- Formulario -->
    <div v-else class="captura-grid">
      <form ref="formulario" class="card" novalidate @submit.prevent="guardar">
        <!-- Tipo de ingreso, periodo y medidor/área -->
        <div class="card-body seccion">
          <fieldset class="tipo-ingreso">
            <legend class="label">Tipo de ingreso</legend>
            <div class="option-cards">
              <label v-for="(tipo, clave) in TIPOS_INGRESO" :key="clave" class="option-card">
                <input v-model="form.tipoIngreso" type="radio" name="tipoIngreso" :value="clave" />
                <span>
                  <span class="option-card-title">{{ tipo.etiqueta }}</span>
                  <span class="option-card-desc">{{ tipo.descripcion }}</span>
                </span>
              </label>
            </div>
          </fieldset>

          <div class="campos-grid">
            <div class="field">
              <label class="label" for="periodo">Periodo</label>
              <select
                id="periodo"
                v-model="form.periodoId"
                class="select"
                :aria-invalid="Boolean(errorDe('periodoId'))"
              >
                <option v-for="p in periodos" :key="p.id" :value="p.id">
                  {{ p.nombre }}
                </option>
              </select>
              <p v-if="errorDe('periodoId')" class="field-error">{{ errorDe('periodoId') }}</p>
            </div>

            <div class="field">
              <label class="label" for="area">{{ esLectura ? 'Medidor o área' : 'Área' }}</label>
              <select
                id="area"
                v-model="form.areaId"
                class="select"
                :aria-invalid="Boolean(errorDe('areaId'))"
                :aria-describedby="errorDe('areaId') ? 'area-error' : undefined"
              >
                <option value="" disabled>
                  {{ esLectura ? 'Selecciona el medidor o área…' : 'Selecciona el área…' }}
                </option>
                <option v-for="a in catalogo.areas" :key="a.id" :value="a.id">
                  {{ a.nombre }}
                </option>
              </select>
              <p v-if="errorDe('areaId')" id="area-error" class="field-error">
                {{ errorDe('areaId') }}
              </p>
            </div>
          </div>
        </div>

        <!-- Lectura directa: kWh -->
        <div v-if="esLectura" class="card-body seccion separador">
          <div class="field campo-kwh">
            <label class="label" for="kwh">Consumo del periodo</label>
            <div class="input-unit">
              <input
                id="kwh"
                v-model.number="form.kwh"
                type="number"
                min="0"
                step="any"
                inputmode="decimal"
                placeholder="0"
                class="input input-num"
                :aria-invalid="Boolean(errorDe('kwh'))"
                aria-describedby="kwh-ayuda kwh-error"
              />
              <span>kWh</span>
            </div>
            <p id="kwh-ayuda" class="field-hint">
              Usa el «Consumo total (kWh)» del recibo de CFE o la diferencia entre la lectura actual
              y la anterior del medidor.
            </p>
            <p v-if="errorDe('kwh')" id="kwh-error" class="field-error">{{ errorDe('kwh') }}</p>
          </div>
        </div>

        <!-- Estimación proxy: inventario -->
        <div v-else class="separador">
          <InventarioEquipos
            v-model="form.equipos"
            :errores="erroresEquipos"
            :mostrar-errores="intentado"
            :dias-por-defecto="diasPorDefecto"
            :dias-max="diasMax"
          />
        </div>

        <!-- Observaciones, evidencia y acciones -->
        <div class="card-body seccion separador">
          <div v-if="fueraDeRango" class="alert alert-warning" role="status">
            <TriangleExclamationPoint :size="18" aria-hidden="true" />
            <p>
              <strong>Consumo fuera del rango esperado</strong> ({{
                formatearCantidad(rangoKwh.min)
              }}
              – {{ formatearCantidad(rangoKwh.max) }} kWh). Verifica la captura; si es correcta,
              explica el motivo en observaciones.
            </p>
          </div>

          <div class="field">
            <div class="fila-etiqueta">
              <label class="label" for="observaciones">
                Observaciones
                <span v-if="!fueraDeRango" class="opcional">(opcional)</span>
              </label>
              <span class="field-hint">
                {{ form.observaciones.length }}/{{ LIMITES.observacionesMax }}
              </span>
            </div>
            <textarea
              id="observaciones"
              v-model="form.observaciones"
              class="input textarea"
              :maxlength="LIMITES.observacionesMax"
              :placeholder="
                fueraDeRango
                  ? 'Ej.: se abrió un laboratorio nuevo, el medidor tuvo una falla…'
                  : 'Notas para el administrador'
              "
              :aria-invalid="Boolean(errorDe('observaciones'))"
              :aria-describedby="errorDe('observaciones') ? 'observaciones-error' : undefined"
            />
            <p v-if="errorDe('observaciones')" id="observaciones-error" class="field-error">
              {{ errorDe('observaciones') }}
            </p>
          </div>

          <FileDropzone
            v-model="form.evidencia"
            :label="
              esLectura
                ? 'Evidencia (recibo de CFE o foto del medidor)'
                : 'Evidencia (opcional: inventario o fotos de los equipos)'
            "
            :error="errorDe('evidencia')"
          />

          <div v-if="errorEnvio" class="alert alert-danger" role="alert">
            <CircleExclamationPoint :size="18" aria-hidden="true" />
            {{ errorEnvio }}
          </div>

          <div class="acciones">
            <button type="submit" class="btn btn-primary" :disabled="enviando">
              {{ enviando ? 'Guardando…' : 'Guardar registro' }}
            </button>
            <RouterLink :to="{ name: 'panel' }" class="link">Cancelar</RouterLink>
          </div>
        </div>
      </form>

      <ResumenEmisiones
        :cantidad="kwhTotal"
        unidad="kWh"
        :factor="catalogo.factor"
        :rango="rangoKwh"
        :desglose="desglose"
        titulo-desglose="Desglose por equipo"
      >
        <template #calculo>
          <template v-if="esLectura">
            <p v-if="kwhTotal > 0">
              {{ formatearCantidad(kwhTotal) }} kWh × {{ catalogo.factor.valor }} =
              <strong>{{ formatearCantidad(emisiones, 0) }} kg CO₂e</strong>
            </p>
            <p v-else>kWh del periodo × factor de emisión = kg CO₂e</p>
          </template>
          <template v-else>
            <p class="formula">kWh = Σ (cantidad × potencia × horas × días) / 1,000</p>
            <p v-if="kwhTotal > 0">
              {{ formatearCantidad(kwhTotal) }} kWh × {{ catalogo.factor.valor }} =
              <strong>{{ formatearCantidad(emisiones, 0) }} kg CO₂e</strong>
            </p>
            <p class="field-hint">
              Las potencias sugeridas son valores típicos: ajústalas con la placa del equipo.
            </p>
          </template>
        </template>
      </ResumenEmisiones>
    </div>

    <ConfirmDialog
      v-model:open="dialogoSalir"
      titulo="¿Salir sin guardar?"
      texto-confirmar="Salir sin guardar"
      peligro
      @confirmar="descartarYSalir"
    >
      <template #icono>
        <TriangleExclamationPoint :size="20" />
      </template>
      Tienes un registro de consumo eléctrico sin guardar. Si sales ahora, se perderá.
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.evidencia {
  display: flex;
  align-items: center;
  gap: var(--space-1);
  margin-top: var(--space-2);
}

.periodo-badge {
  padding: 6px var(--space-3);
}

.punto {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}

.captura-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 300px;
  gap: var(--space-5);
  align-items: start;
}

.seccion {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.separador {
  border-top: 1px solid var(--color-border);
}

.tipo-ingreso {
  min-width: 0;
  border: none;
}

.tipo-ingreso legend {
  margin-bottom: 6px;
}

.campos-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--space-4);
}

.campo-kwh {
  max-width: 340px;
}

.fila-etiqueta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
}

.opcional {
  font-weight: 400;
  color: var(--color-text-muted);
}

.acciones {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-5);
}

.formula {
  font-weight: 600;
}

.calculo-cuerpo p + p {
  margin-top: var(--space-1);
}

.estado {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-3);
}

.confirmacion {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-4);
  max-width: 720px;
}

.confirmacion h2 {
  margin-bottom: var(--space-1);
  font-size: var(--text-lg);
}

.confirmacion h2:focus {
  outline: none;
}

.confirmacion-icono {
  color: var(--color-primary);
}

.confirmacion-datos {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: var(--space-3);
  width: 100%;
}

.confirmacion-datos div {
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-md);
  background: var(--color-bg);
}

.confirmacion-datos dt {
  font-size: var(--text-xs);
  color: var(--color-text-muted);
}

.confirmacion-datos dd {
  font-size: var(--text-md);
  font-weight: 600;
}

@media (max-width: 1280px) {
  .captura-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
