<script setup>
/**
 * RF9 · Registrar consumo de papel   (mismo diseño que «Registrar consumo eléctrico», RF8)
 *
 * Entrada:  unidad (kg o resmas), cantidad, fuente del dato (compras, almacén o contador de
 *           impresiones), periodo abierto (RF5), área, observaciones y evidencia opcional (RF11).
 * Salida:   confirmación del registro con folio, kg y kg CO₂e.
 *
 * Las resmas se convierten a kg con el peso que da el catálogo (parámetro del factor, RF6;
 * 1 resma carta de 75 g/m² ≈ 2.26 kg). El backend vuelve a hacer la conversión y las emisiones.
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRouter } from 'vue-router'
import {
  CircleCheck,
  CircleExclamationPoint,
  Paperclip,
  TriangleExclamationPoint,
} from '@lucide/vue'

import ResumenEmisiones from '@/components/captura/ResumenEmisiones.vue'
import TiposConsumoNav from '@/components/captura/TiposConsumoNav.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import FileDropzone from '@/components/ui/FileDropzone.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import {
  FUENTES_PAPEL,
  KG_POR_RESMA_DEFECTO,
  LIMITES_PAPEL as LIMITES,
  UNIDADES_PAPEL,
} from '@/constants/papel'
import { VALIDACIONES } from '@/constants/registros'
import { guardarArchivo } from '@/services/api'
import { obtenerCatalogoPapel } from '@/services/catalogosService'
import { listarPeriodos } from '@/services/periodosService'
import { descargarEvidencia, registrarConsumoPapel } from '@/services/registrosService'
import { calcularEmisiones } from '@/utils/calculos'
import {
  formatearCantidad,
  formatearFecha,
  formatearNumero,
  formatearTamanoArchivo,
} from '@/utils/format'

const router = useRouter()

// ---------- 1. Datos de apoyo (periodos y catálogo) ----------
const periodos = ref([])
const catalogo = ref(null) // { areas, rangoKg, factor, kgPorResma }
const cargando = ref(true)
const errorCarga = ref('')

async function cargarDatos() {
  cargando.value = true
  errorCarga.value = ''
  try {
    const [abiertos, catalogoPapel] = await Promise.all([
      listarPeriodos({ estado: 'abierto' }),
      obtenerCatalogoPapel(),
    ])
    periodos.value = abiertos
    catalogo.value = catalogoPapel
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
  return {
    unidad: 'kg',
    periodoId: periodos.value[0]?.id ?? '',
    areaId: '',
    fuente: '',
    cantidad: null,
    observaciones: '',
    evidencia: null,
  }
}

const form = reactive(formularioVacio())

const enResmas = computed(() => form.unidad === 'resmas')
const periodo = computed(() => periodos.value.find((p) => p.id === form.periodoId) ?? null)
const area = computed(() => catalogo.value?.areas.find((a) => a.id === form.areaId) ?? null)
const kgPorResma = computed(() => catalogo.value?.kgPorResma ?? KG_POR_RESMA_DEFECTO)
const rangoKg = computed(() => catalogo.value?.rangoKg ?? null)

// ---------- 3. Cálculos en vivo ----------
const kgTotal = computed(() => {
  const cantidad = Number(form.cantidad)
  if (!(cantidad > 0)) return 0
  return enResmas.value ? Math.round(cantidad * kgPorResma.value * 100) / 100 : cantidad
})

const emisiones = computed(() =>
  catalogo.value ? calcularEmisiones(kgTotal.value, catalogo.value.factor.valor) : 0,
)

const fueraDeRango = computed(() => {
  const rango = rangoKg.value
  if (!rango || kgTotal.value <= 0) return false
  return kgTotal.value < rango.min || kgTotal.value > rango.max
})

// ---------- 4. Validación (se calcula siempre; se muestra después del primer intento) ----------
const intentado = ref(false)

const errores = computed(() => {
  const e = {}
  if (!periodo.value) e.periodoId = 'Elige el periodo.'
  if (!form.areaId) e.areaId = 'Elige el área.'
  if (!form.fuente) e.fuente = 'Elige de dónde sale el dato.'

  const maximo = enResmas.value ? LIMITES.resmasMax : LIMITES.kgMax
  const unidad = enResmas.value ? 'resmas' : 'kg'
  if (form.cantidad === null || form.cantidad === '') {
    e.cantidad = `Escribe la cantidad en ${unidad}.`
  } else if (!(form.cantidad > 0 && form.cantidad <= maximo)) {
    e.cantidad = `Debe ser mayor a 0 y máximo ${formatearNumero(maximo)} ${unidad}.`
  } else if (enResmas.value && !Number.isInteger(form.cantidad)) {
    e.cantidad = 'Las resmas se capturan en números enteros.'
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
const confirmacion = ref(null)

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
    const respuesta = await registrarConsumoPapel(
      {
        periodoId: form.periodoId,
        areaId: form.areaId,
        unidad: form.unidad,
        cantidad: form.cantidad,
        fuente: form.fuente,
        observaciones: form.observaciones.trim(),
      },
      form.evidencia,
    )
    confirmacion.value = {
      ...respuesta,
      detalle: [periodo.value.nombre, area.value.nombre, FUENTES_PAPEL[form.fuente].etiqueta].join(
        ' · ',
      ),
    }
    await nextTick()
    tituloConfirmacion.value?.focus()
  } catch (e) {
    erroresServidor.value = e.datos?.errores ?? {}
    errorEnvio.value = e.message
  } finally {
    enviando.value = false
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
  return Boolean(
    form.cantidad || form.areaId || form.fuente || form.observaciones.trim() || form.evidencia,
  )
})

const dialogoSalir = ref(false)
const destinoPendiente = ref(null)
let salirSinGuardar = false

onBeforeRouteLeave((to) => {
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

function avisarAntesDeCerrar(evento) {
  if (sucio.value) evento.preventDefault()
}
onMounted(() => window.addEventListener('beforeunload', avisarAntesDeCerrar))
onBeforeUnmount(() => window.removeEventListener('beforeunload', avisarAntesDeCerrar))
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Registrar consumo de papel"
      subtitulo="Captura el papel del periodo en kilogramos o en resmas, con la fuente del dato."
    >
      <template v-if="periodo" #acciones>
        <span class="badge badge-success periodo-badge">
          <span class="punto" aria-hidden="true" />
          Periodo abierto: {{ periodo.nombre }} · termina el {{ formatearFecha(periodo.fechaFin) }}
        </span>
      </template>
    </PageHeader>

    <TiposConsumoNav />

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

    <!-- Confirmación (salida del RF9) -->
    <section v-else-if="confirmacion" class="card card-body confirmacion" role="status">
      <CircleCheck :size="36" class="confirmacion-icono" aria-hidden="true" />
      <div>
        <h2 ref="tituloConfirmacion" tabindex="-1">Consumo de papel registrado</h2>
        <p class="text-muted">{{ confirmacion.detalle }}</p>
        <p v-if="confirmacion.unidad === 'resmas'" class="text-muted">
          {{ formatearNumero(confirmacion.cantidadCapturada) }} resmas ×
          {{ confirmacion.kgPorResma }} kg = {{ formatearCantidad(confirmacion.kg, 2) }} kg (dato
          estimado).
        </p>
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
          <dd>{{ formatearCantidad(confirmacion.kg, 2) }} kg</dd>
        </div>
        <div>
          <dt>Emisiones</dt>
          <dd>{{ formatearNumero(confirmacion.kgCO2e, 1) }} kg CO₂e</dd>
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
        <div class="card-body seccion">
          <fieldset class="grupo">
            <legend class="label">Unidad de captura</legend>
            <div class="option-cards">
              <label v-for="(unidad, clave) in UNIDADES_PAPEL" :key="clave" class="option-card">
                <input v-model="form.unidad" type="radio" name="unidad" :value="clave" />
                <span>
                  <span class="option-card-title">{{ unidad.etiqueta }}</span>
                  <span class="option-card-desc">{{ unidad.descripcion }}</span>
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
                <option v-for="p in periodos" :key="p.id" :value="p.id">{{ p.nombre }}</option>
              </select>
              <p v-if="errorDe('periodoId')" class="field-error">{{ errorDe('periodoId') }}</p>
            </div>

            <div class="field">
              <label class="label" for="area">Área</label>
              <select
                id="area"
                v-model="form.areaId"
                class="select"
                :aria-invalid="Boolean(errorDe('areaId'))"
                :aria-describedby="errorDe('areaId') ? 'area-error' : undefined"
              >
                <option value="" disabled>Selecciona el área…</option>
                <option v-for="a in catalogo.areas" :key="a.id" :value="a.id">
                  {{ a.nombre }}
                </option>
              </select>
              <p v-if="errorDe('areaId')" id="area-error" class="field-error">
                {{ errorDe('areaId') }}
              </p>
            </div>

            <div class="field">
              <label class="label" for="fuente">Fuente del dato</label>
              <select
                id="fuente"
                v-model="form.fuente"
                class="select"
                :aria-invalid="Boolean(errorDe('fuente'))"
                aria-describedby="fuente-ayuda fuente-error"
              >
                <option value="" disabled>Selecciona la fuente…</option>
                <option v-for="(fuente, clave) in FUENTES_PAPEL" :key="clave" :value="clave">
                  {{ fuente.etiqueta }}
                </option>
              </select>
              <p id="fuente-ayuda" class="field-hint">
                {{
                  form.fuente
                    ? FUENTES_PAPEL[form.fuente].descripcion
                    : 'Compras, almacén o contador de impresiones.'
                }}
              </p>
              <p v-if="errorDe('fuente')" id="fuente-error" class="field-error">
                {{ errorDe('fuente') }}
              </p>
            </div>
          </div>
        </div>

        <div class="card-body seccion separador">
          <div class="field campo-cantidad">
            <label class="label" for="cantidad">
              {{ enResmas ? 'Resmas del periodo' : 'Papel del periodo' }}
            </label>
            <div class="input-unit">
              <input
                id="cantidad"
                v-model.number="form.cantidad"
                type="number"
                min="0"
                :step="enResmas ? 1 : 'any'"
                inputmode="decimal"
                placeholder="0"
                class="input input-num"
                :aria-invalid="Boolean(errorDe('cantidad'))"
                aria-describedby="cantidad-ayuda cantidad-error"
              />
              <span>{{ enResmas ? 'resmas' : 'kg' }}</span>
            </div>
            <p id="cantidad-ayuda" class="field-hint">
              <template v-if="enResmas">
                Cada resma pesa {{ kgPorResma }} kg (carta, 75 g/m²). Al convertirse con un peso
                estándar, el registro cuenta como dato estimado.
              </template>
              <template v-else>
                Pesa el papel o usa los kg de la factura. Cuenta como dato medido.
              </template>
            </p>
            <p v-if="errorDe('cantidad')" id="cantidad-error" class="field-error">
              {{ errorDe('cantidad') }}
            </p>
          </div>
        </div>

        <div class="card-body seccion separador">
          <div v-if="fueraDeRango" class="alert alert-warning" role="status">
            <TriangleExclamationPoint :size="18" aria-hidden="true" />
            <p>
              <strong>Consumo fuera del rango esperado</strong> ({{
                formatearCantidad(rangoKg.min)
              }}
              – {{ formatearCantidad(rangoKg.max) }} kg). Verifica la captura; si es correcta,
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
                  ? 'Ej.: compra anual del semestre, inventario inicial…'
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
            label="Evidencia (opcional: factura, vale de almacén o reporte del contador)"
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

      <ResumenEmisiones :cantidad="kgTotal" unidad="kg" :factor="catalogo.factor" :rango="rangoKg">
        <template #calculo>
          <p v-if="enResmas" class="formula">kg = resmas × {{ kgPorResma }}</p>
          <p v-if="kgTotal > 0">
            <template v-if="enResmas">
              {{ formatearNumero(form.cantidad) }} resmas = {{ formatearCantidad(kgTotal, 2) }} kg
              <br />
            </template>
            {{ formatearCantidad(kgTotal, 2) }} kg × {{ catalogo.factor.valor }} =
            <strong>{{ formatearCantidad(emisiones, 1) }} kg CO₂e</strong>
          </p>
          <p v-else>kg del periodo × factor de emisión = kg CO₂e</p>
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
      Tienes un registro de consumo de papel sin guardar. Si sales ahora, se perderá.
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

.grupo {
  min-width: 0;
  border: none;
}

.grupo legend {
  margin-bottom: 6px;
}

.campos-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--space-4);
}

.campo-cantidad {
  max-width: 380px;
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
