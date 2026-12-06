<script setup>
/**
 * RF10 · Registrar generación y manejo de residuos   (diseño: "Registrar residuos", Ilustración 66)
 *
 * Entrada:  periodo abierto (RF5), punto de acopio (área), fecha de pesaje, una fila por categoría
 *           y destino con sus kg, observaciones y evidencia (RF11; obligatoria con manejo especial o
 *           peligrosos: el manifiesto de entrega del gestor autorizado).
 * Salida:   confirmación con un folio por fila, total y % de residuos valorizados.
 *
 * Flujo:
 *  1. Carga los periodos abiertos, el catálogo de residuos y el resumen del periodo
 *  2. El capturista agrega filas: categoría (con su clasificación), kg y destino
 *  3. Valida en vivo (el backend repite todo con RF12): kg > 0, rango por categoría (si sale,
 *     pide observaciones), sin repetir categoría + destino, fecha dentro del periodo
 *  4. Panel lateral: economía circular del periodo (lo ya registrado + esta captura)
 *  5. Guarda todas las filas juntas y muestra la confirmación; pregunta antes de salir sin guardar
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRouter } from 'vue-router'
import {
  CircleCheck,
  CircleExclamationPoint,
  Paperclip,
  Plus,
  TriangleExclamationPoint,
  X,
} from '@lucide/vue'

import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import FileDropzone from '@/components/ui/FileDropzone.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { VALIDACIONES } from '@/constants/registros'
import {
  CLASIFICACIONES,
  LIMITES_RESIDUOS as LIMITES,
  RENDIMIENTO_COMPOSTA,
} from '@/constants/residuos'
import { guardarArchivo } from '@/services/api'
import { obtenerCatalogoResiduos } from '@/services/catalogosService'
import { listarPeriodos } from '@/services/periodosService'
import {
  descargarEvidencia,
  obtenerResumenResiduos,
  registrarResiduos,
} from '@/services/registrosService'
import {
  formatearCantidad,
  formatearFecha,
  formatearNumero,
  formatearTamanoArchivo,
} from '@/utils/format'

const router = useRouter()

// ---------- 1. Datos de apoyo (periodos, catálogo y resumen del periodo) ----------
const periodos = ref([])
const catalogo = ref(null) // { areas, categorias, destinos }
const cargando = ref(true)
const errorCarga = ref('')

async function cargarDatos() {
  cargando.value = true
  errorCarga.value = ''
  try {
    const [abiertos, catalogoResiduos] = await Promise.all([
      listarPeriodos({ estado: 'abierto' }),
      obtenerCatalogoResiduos(),
    ])
    periodos.value = abiertos
    catalogo.value = catalogoResiduos
    Object.assign(form, formularioVacio())
  } catch (e) {
    errorCarga.value = e.message
  } finally {
    cargando.value = false
  }
}

onMounted(cargarDatos)

// Lo ya registrado en el periodo (todas las áreas); si falla, el panel muestra solo esta captura
const resumenGuardado = ref(null)

async function cargarResumen() {
  resumenGuardado.value = null
  if (!form.periodoId) return
  try {
    resumenGuardado.value = await obtenerResumenResiduos(form.periodoId)
  } catch {
    resumenGuardado.value = null
  }
}

// ---------- 2. Formulario ----------
let siguienteUid = 1
function crearFila() {
  return { uid: siguienteUid++, categoria: '', cantidad: null, destino: '' }
}

/** Fecha de hoy (local) como "AAAA-MM-DD", para comparar con las fechas del periodo. */
function hoyIso() {
  const hoy = new Date()
  const mes = String(hoy.getMonth() + 1).padStart(2, '0')
  const dia = String(hoy.getDate()).padStart(2, '0')
  return `${hoy.getFullYear()}-${mes}-${dia}`
}

/** Hoy, si cae dentro del periodo; si no, el día dentro del periodo más cercano a hoy. */
function fechaSugerida(periodo) {
  if (!periodo) return ''
  const hoy = hoyIso()
  if (hoy > periodo.fechaFin) return periodo.fechaFin
  if (hoy < periodo.fechaInicio) return periodo.fechaInicio
  return hoy
}

function formularioVacio() {
  const primerPeriodo = periodos.value[0]
  return {
    periodoId: primerPeriodo?.id ?? '',
    areaId: '',
    fechaPesaje: fechaSugerida(primerPeriodo),
    filas: [crearFila()],
    observaciones: '',
    evidencia: null,
  }
}

const form = reactive(formularioVacio())

const periodo = computed(() => periodos.value.find((p) => p.id === form.periodoId) ?? null)
const fechaMaxima = computed(() => {
  if (!periodo.value) return ''
  const hoy = hoyIso()
  return hoy < periodo.value.fechaFin ? hoy : periodo.value.fechaFin
})

// Al cambiar de periodo: fecha sugerida de ese periodo y su resumen
watch(
  () => form.periodoId,
  () => {
    form.fechaPesaje = fechaSugerida(periodo.value)
    cargarResumen()
  },
)

const ubicacion = computed(() => catalogo.value?.areas.find((a) => a.id === form.areaId) ?? null)
const categorias = computed(() => catalogo.value?.categorias ?? [])
const destinos = computed(() => catalogo.value?.destinos ?? [])

const categoriaDe = (clave) => categorias.value.find((c) => c.clave === clave) ?? null
const destinoDe = (clave) => destinos.value.find((d) => d.clave === clave) ?? null

/** Destinos que admite la categoría de la fila (solo los orgánicos van a composta). */
function destinosDe(fila) {
  const categoria = categoriaDe(fila.categoria)
  return categoria
    ? destinos.value.filter((d) => categoria.destinos.includes(d.clave))
    : destinos.value
}

function alCambiarCategoria(fila) {
  const categoria = categoriaDe(fila.categoria)
  if (categoria && fila.destino && !categoria.destinos.includes(fila.destino)) fila.destino = ''
}

function agregarFila() {
  if (form.filas.length < LIMITES.lineasMax) form.filas.push(crearFila())
}

function quitarFila(indice) {
  if (form.filas.length > 1) form.filas.splice(indice, 1)
}

// ---------- 3. Cálculos en vivo ----------
const kgDe = (fila) => (Number(fila.cantidad) > 0 ? Number(fila.cantidad) : 0)

const totalKg = computed(() => form.filas.reduce((suma, fila) => suma + kgDe(fila), 0))

const filasCompletas = computed(() =>
  form.filas.filter((f) => categoriaDe(f.categoria) && destinoDe(f.destino) && kgDe(f) > 0),
)

const filasFueraDeRango = computed(() =>
  form.filas.filter((fila) => {
    const categoria = categoriaDe(fila.categoria)
    const kg = kgDe(fila)
    return categoria && kg > 0 && (kg < categoria.rango.min || kg > categoria.rango.max)
  }),
)

// Manejo especial y peligrosos: comprobante del gestor autorizado (manifiesto de entrega)
const conManifiesto = computed(() => [
  ...new Set(
    form.filas
      .map((fila) => categoriaDe(fila.categoria))
      .filter((categoria) => categoria?.requiereManifiesto)
      .map((categoria) => categoria.nombre),
  ),
])

// Esta captura, por clasificación y valorizado (reutilización, reciclaje o composta)
const captura = computed(() => {
  const porClasificacion = Object.fromEntries(Object.keys(CLASIFICACIONES).map((c) => [c, 0]))
  let total = 0
  let valorizado = 0
  let organicosACompostar = 0
  for (const fila of filasCompletas.value) {
    const kg = kgDe(fila)
    porClasificacion[categoriaDe(fila.categoria).clasificacion] += kg
    total += kg
    if (destinoDe(fila.destino).valorizado) valorizado += kg
    if (fila.destino === 'COMPOSTA') organicosACompostar += kg
  }
  return { porClasificacion, total, valorizado, organicosACompostar }
})

// Economía circular del periodo = lo ya registrado + esta captura
const economia = computed(() => {
  const guardado = resumenGuardado.value
  const porClasificacion = {}
  for (const clave of Object.keys(CLASIFICACIONES)) {
    porClasificacion[clave] =
      (guardado?.porClasificacion?.[clave] ?? 0) + captura.value.porClasificacion[clave]
  }
  const total = (guardado?.totalKg ?? 0) + captura.value.total
  const valorizado = (guardado?.valorizadoKg ?? 0) + captura.value.valorizado
  return {
    porClasificacion,
    sinClasificar: guardado?.porClasificacion?.SIN_CLASIFICAR ?? 0,
    total,
    tasa: total > 0 ? (valorizado / total) * 100 : 0,
  }
})

const segmentos = computed(() => {
  const { porClasificacion, total } = economia.value
  if (!total) return []
  return Object.entries(CLASIFICACIONES)
    .map(([clave, { color }]) => ({
      clave,
      color,
      porcentaje: (porClasificacion[clave] / total) * 100,
    }))
    .filter((segmento) => segmento.porcentaje > 0)
})

// ---------- 4. Validación (se calcula siempre; se muestra después del primer intento) ----------
const intentado = ref(false)

const errores = computed(() => {
  const e = {}
  if (!periodo.value) e.periodoId = 'Elige el periodo.'
  if (!form.areaId) e.areaId = 'Elige el punto de acopio.'

  if (!form.fechaPesaje) e.fechaPesaje = 'Escribe la fecha de pesaje.'
  else if (
    periodo.value &&
    (form.fechaPesaje < periodo.value.fechaInicio || form.fechaPesaje > periodo.value.fechaFin)
  ) {
    e.fechaPesaje = 'Debe estar dentro del periodo.'
  } else if (form.fechaPesaje > hoyIso()) e.fechaPesaje = 'No puede ser una fecha futura.'

  const vistas = new Set()
  form.filas.forEach((fila, i) => {
    if (!fila.categoria) e[`lineas.${i}.categoria`] = 'Elige la categoría.'
    if (fila.cantidad === null || fila.cantidad === '')
      e[`lineas.${i}.cantidad`] = 'Escribe los kg.'
    else if (!(Number(fila.cantidad) > 0 && Number(fila.cantidad) <= LIMITES.cantidadMax)) {
      e[`lineas.${i}.cantidad`] =
        `Debe ser mayor que 0 y máximo ${formatearNumero(LIMITES.cantidadMax)} kg.`
    }
    if (!fila.destino) e[`lineas.${i}.destino`] = 'Elige el manejo o destino.'
    if (fila.categoria && fila.destino) {
      const llave = `${fila.categoria}|${fila.destino}`
      if (vistas.has(llave)) {
        e[`lineas.${i}.categoria`] =
          'Ya hay una fila con esta categoría y destino; suma los kg en una sola.'
      }
      vistas.add(llave)
    }
  })

  if (filasFueraDeRango.value.length && !form.observaciones.trim()) {
    e.observaciones = 'Explica por qué hay cantidades fuera del rango esperado.'
  }
  if (conManifiesto.value.length && !form.evidencia) {
    e.evidencia = 'Adjunta el manifiesto de entrega del gestor autorizado.'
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

// Errores de las filas, en una lista debajo de la tabla ("Fila 2: ...")
const mensajesFilas = computed(() => {
  if (!intentado.value) return []
  const mensajes = []
  form.filas.forEach((_, i) => {
    for (const campo of ['categoria', 'cantidad', 'destino']) {
      const mensaje = errorDe(`lineas.${i}.${campo}`)
      if (mensaje) mensajes.push(`Fila ${i + 1}: ${mensaje}`)
    }
  })
  const general = errorDe('lineas')
  if (general) mensajes.unshift(general)
  return mensajes
})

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
    const respuesta = await registrarResiduos(armarDatos(), form.evidencia)
    confirmacion.value = {
      ...respuesta,
      detalle: [
        periodo.value.nombre,
        ubicacion.value.nombre,
        `pesado el ${formatearFecha(form.fechaPesaje)}`,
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

function armarDatos() {
  return {
    periodoId: form.periodoId,
    areaId: form.areaId,
    fechaPesaje: form.fechaPesaje,
    observaciones: form.observaciones.trim(),
    lineas: form.filas.map(({ categoria, cantidad, destino }) => ({
      categoria,
      cantidad,
      destino,
    })),
  }
}

function registrarMas() {
  Object.assign(form, formularioVacio())
  intentado.value = false
  errorEnvio.value = ''
  errorEvidencia.value = ''
  confirmacion.value = null
  cargarResumen()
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
  const { areaId, observaciones, evidencia, filas } = form
  return Boolean(
    areaId ||
    observaciones.trim() ||
    evidencia ||
    filas.some((f) => f.categoria || f.cantidad || f.destino),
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
      titulo="Registrar residuos"
      subtitulo="Captura cuántos kilogramos se generaron por categoría y a dónde se enviaron."
    >
      <template v-if="periodo" #acciones>
        <span class="badge badge-success periodo-badge">
          <span class="punto" aria-hidden="true" />
          Periodo abierto: {{ periodo.nombre }} · termina el {{ formatearFecha(periodo.fechaFin) }}
        </span>
      </template>
    </PageHeader>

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

    <!-- Confirmación (salida del RF10) -->
    <section v-else-if="confirmacion" class="card card-body confirmacion" role="status">
      <CircleCheck :size="36" class="confirmacion-icono" aria-hidden="true" />
      <div>
        <h2 ref="tituloConfirmacion" tabindex="-1">Residuos registrados</h2>
        <p class="text-muted">{{ confirmacion.detalle }}</p>
        <p class="text-muted">
          Ya cuentan para los indicadores de economía circular, la huella de carbono y los reportes.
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
          <dt>Total</dt>
          <dd>{{ formatearCantidad(confirmacion.totalKg) }} kg</dd>
        </div>
        <div>
          <dt>Valorizados</dt>
          <dd>{{ formatearCantidad(confirmacion.valorizadoKg) }} kg</dd>
        </div>
        <div>
          <dt>Residuos valorizados</dt>
          <dd>{{ formatearCantidad(confirmacion.porcentajeValorizado) }} %</dd>
        </div>
      </dl>

      <div class="table-wrapper tabla-confirmacion">
        <table class="table">
          <caption class="sr-only">
            Registros guardados
          </caption>
          <thead>
            <tr>
              <th scope="col">Folio</th>
              <th scope="col">Categoría</th>
              <th scope="col">Destino</th>
              <th scope="col" class="num">Cantidad</th>
              <th scope="col">Validación</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="registro in confirmacion.registros" :key="registro.id">
              <td>{{ registro.folio }}</td>
              <td>{{ registro.categoriaNombre }}</td>
              <td>{{ destinoDe(registro.destino)?.nombre ?? registro.destino }}</td>
              <td class="num">{{ formatearCantidad(registro.cantidad) }} kg</td>
              <td>
                <span :class="VALIDACIONES[registro.validacion].clase">
                  {{ VALIDACIONES[registro.validacion].etiqueta }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="acciones">
        <button type="button" class="btn btn-primary" @click="registrarMas">
          Registrar más residuos
        </button>
        <RouterLink :to="{ name: 'mis-registros' }" class="link">Ver mis registros</RouterLink>
      </div>
    </section>

    <!-- Formulario -->
    <div v-else class="captura-grid">
      <form ref="formulario" class="card" novalidate @submit.prevent="guardar">
        <!-- Periodo, punto de acopio y fecha de pesaje -->
        <div class="card-body campos-grid">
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
            <label class="label" for="area">Punto de acopio</label>
            <select
              id="area"
              v-model="form.areaId"
              class="select"
              :aria-invalid="Boolean(errorDe('areaId'))"
              :aria-describedby="errorDe('areaId') ? 'area-error' : undefined"
            >
              <option value="" disabled>Selecciona el punto de acopio…</option>
              <option v-for="a in catalogo.areas" :key="a.id" :value="a.id">
                {{ a.nombre }} · {{ a.tipoEspacio }}
              </option>
            </select>
            <p v-if="errorDe('areaId')" id="area-error" class="field-error">
              {{ errorDe('areaId') }}
            </p>
          </div>

          <div class="field">
            <label class="label" for="fecha-pesaje">Fecha de pesaje</label>
            <input
              id="fecha-pesaje"
              v-model="form.fechaPesaje"
              type="date"
              class="input"
              :min="periodo?.fechaInicio"
              :max="fechaMaxima"
              :aria-invalid="Boolean(errorDe('fechaPesaje'))"
              :aria-describedby="errorDe('fechaPesaje') ? 'fecha-error' : undefined"
            />
            <p v-if="errorDe('fechaPesaje')" id="fecha-error" class="field-error">
              {{ errorDe('fechaPesaje') }}
            </p>
          </div>
        </div>

        <!-- Filas: categoría, clasificación, kg y destino -->
        <div class="separador">
          <div class="table-wrapper">
            <table class="table tabla-residuos">
              <caption class="sr-only">
                Residuos por categoría y destino
              </caption>
              <thead>
                <tr>
                  <th scope="col">Categoría</th>
                  <th scope="col">Clasificación</th>
                  <th scope="col" class="num">Cantidad (kg)</th>
                  <th scope="col">Manejo / destino</th>
                  <th scope="col"><span class="sr-only">Quitar</span></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(fila, i) in form.filas" :key="fila.uid">
                  <td class="col-categoria">
                    <select
                      v-model="fila.categoria"
                      class="select"
                      :aria-label="`Categoría, fila ${i + 1}`"
                      :aria-invalid="Boolean(errorDe(`lineas.${i}.categoria`))"
                      @change="alCambiarCategoria(fila)"
                    >
                      <option value="" disabled>Selecciona…</option>
                      <option v-for="c in categorias" :key="c.clave" :value="c.clave">
                        {{ c.nombre }}
                      </option>
                    </select>
                  </td>
                  <td>
                    <span
                      v-if="categoriaDe(fila.categoria)"
                      class="badge"
                      :class="CLASIFICACIONES[categoriaDe(fila.categoria).clasificacion]?.clase"
                    >
                      {{ CLASIFICACIONES[categoriaDe(fila.categoria).clasificacion]?.etiqueta }}
                    </span>
                    <span v-else class="text-muted">—</span>
                  </td>
                  <td>
                    <input
                      v-model.number="fila.cantidad"
                      type="number"
                      min="0"
                      step="any"
                      inputmode="decimal"
                      placeholder="0"
                      class="input input-num w-kg"
                      :aria-label="`Cantidad en kilogramos, fila ${i + 1}`"
                      :aria-invalid="Boolean(errorDe(`lineas.${i}.cantidad`))"
                    />
                  </td>
                  <td class="col-destino">
                    <select
                      v-model="fila.destino"
                      class="select"
                      :aria-label="`Manejo o destino, fila ${i + 1}`"
                      :aria-invalid="Boolean(errorDe(`lineas.${i}.destino`))"
                    >
                      <option value="" disabled>Selecciona…</option>
                      <option v-for="d in destinosDe(fila)" :key="d.clave" :value="d.clave">
                        {{ d.nombre }}
                      </option>
                    </select>
                  </td>
                  <td>
                    <button
                      type="button"
                      class="btn-icon"
                      :disabled="form.filas.length === 1"
                      :aria-label="`Quitar fila ${i + 1}`"
                      title="Quitar"
                      @click="quitarFila(i)"
                    >
                      <X :size="16" />
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="tabla-pie">
            <button
              type="button"
              class="btn btn-secondary btn-sm agregar"
              :disabled="form.filas.length >= LIMITES.lineasMax"
              @click="agregarFila"
            >
              <Plus :size="16" aria-hidden="true" />
              Agregar categoría
            </button>
            <p>
              Total: <strong>{{ formatearCantidad(totalKg) }} kg</strong>
            </p>
          </div>

          <ul v-if="mensajesFilas.length" role="list" class="errores-filas">
            <li v-for="mensaje in mensajesFilas" :key="mensaje">{{ mensaje }}</li>
          </ul>
        </div>

        <!-- Avisos, observaciones, evidencia y acciones -->
        <div class="card-body seccion separador">
          <div v-if="conManifiesto.length" class="alert alert-warning" role="status">
            <TriangleExclamationPoint :size="18" aria-hidden="true" />
            <p>
              <strong>Revisa «{{ conManifiesto.join('» y «') }}»:</strong>
              requieren comprobante del gestor autorizado. Adjunta el manifiesto de entrega.
            </p>
          </div>

          <div v-if="filasFueraDeRango.length" class="alert alert-warning" role="status">
            <TriangleExclamationPoint :size="18" aria-hidden="true" />
            <p>
              <strong>Cantidades fuera del rango esperado:</strong>
              <template v-for="(fila, i) in filasFueraDeRango" :key="fila.uid">
                {{ i ? '; ' : '' }}{{ categoriaDe(fila.categoria).nombre }} ({{
                  formatearCantidad(kgDe(fila))
                }}
                kg, se esperan {{ formatearCantidad(categoriaDe(fila.categoria).rango.min) }} –
                {{ formatearCantidad(categoriaDe(fila.categoria).rango.max) }} kg)</template
              >. Verifica la captura; si es correcta, explica el motivo en observaciones.
            </p>
          </div>

          <div class="field">
            <div class="fila-etiqueta">
              <label class="label" for="observaciones">
                Observaciones
                <span v-if="!filasFueraDeRango.length" class="opcional">(opcional)</span>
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
                filasFueraDeRango.length
                  ? 'Ej.: limpieza del almacén, poda de áreas verdes, evento en el campus…'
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
              conManifiesto.length
                ? 'Evidencia (manifiesto de entrega del gestor autorizado)'
                : 'Evidencia (bitácora de pesaje o comprobante del centro de acopio)'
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

      <!-- Panel lateral: economía circular del periodo -->
      <aside class="resumen" aria-label="Economía circular del periodo">
        <section class="card card-body">
          <h2 class="resumen-titulo">Economía circular del periodo</h2>
          <p class="field-hint">Tasa de aprovechamiento (residuos valorizados)</p>
          <p class="cifra" aria-live="polite">
            {{ economia.total > 0 ? formatearCantidad(economia.tasa) : '—' }} <span>%</span>
          </p>

          <div class="barra" aria-hidden="true">
            <span
              v-for="segmento in segmentos"
              :key="segmento.clave"
              :style="{ width: `${segmento.porcentaje}%`, background: segmento.color }"
            />
          </div>

          <ul role="list" class="clasificaciones">
            <li v-for="(clasificacion, clave) in CLASIFICACIONES" :key="clave">
              <span class="punto-color" :style="{ background: clasificacion.color }" />
              <span>{{ clasificacion.etiqueta }}</span>
              <strong>{{ formatearCantidad(economia.porClasificacion[clave]) }} kg</strong>
            </li>
            <li v-if="economia.sinClasificar > 0">
              <span class="punto-color" />
              <span>Sin clasificar</span>
              <strong>{{ formatearCantidad(economia.sinClasificar) }} kg</strong>
            </li>
          </ul>

          <p class="field-hint">
            Valorizados: reutilización, reciclaje o composta. Incluye lo ya registrado en
            {{ periodo?.nombre ?? 'el periodo' }} y esta captura.
          </p>
        </section>

        <section v-if="captura.total > 0" class="equivalencias">
          <h3>Equivalencias</h3>
          <p v-if="captura.valorizado > 0">
            <strong>{{ formatearCantidad(captura.valorizado) }} kg</strong> de esta captura no
            llegarán al relleno sanitario.
          </p>
          <p v-if="captura.organicosACompostar > 0">
            {{ formatearCantidad(captura.organicosACompostar) }} kg de orgánicos ≈
            <strong>
              {{ formatearCantidad(captura.organicosACompostar * RENDIMIENTO_COMPOSTA, 0) }} kg de
              composta
            </strong>
            para el huerto (aprox.).
          </p>
          <p v-if="captura.valorizado === 0">
            Nada de esta captura se valoriza: todo va a disposición final.
          </p>
        </section>
      </aside>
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
      Tienes un registro de residuos sin guardar. Si sales ahora, se perderá.
    </ConfirmDialog>
  </div>
</template>

<style scoped>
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

.campos-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: var(--space-4);
}

.seccion {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.separador {
  border-top: 1px solid var(--color-border);
}

/* Celdas más compactas que la tabla estándar para que quepan los campos */
.tabla-residuos th,
.tabla-residuos td {
  padding: 10px var(--space-2);
}

.tabla-residuos th:first-child,
.tabla-residuos td:first-child {
  padding-left: var(--space-5);
}

.tabla-residuos th:last-child,
.tabla-residuos td:last-child {
  padding-right: var(--space-4);
}

.col-categoria {
  min-width: 200px;
}

.col-destino {
  min-width: 170px;
}

.w-kg {
  width: 110px;
}

.tabla-pie {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-4) var(--space-5);
  font-size: var(--text-sm);
}

.agregar {
  border-style: dashed;
}

.errores-filas {
  display: grid;
  gap: var(--space-1);
  margin: 0 var(--space-5) var(--space-4);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-md);
  background: var(--color-danger-bg);
  font-size: var(--text-xs);
  color: var(--color-danger);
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

.estado {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-3);
}

/* Panel lateral */
.resumen {
  position: sticky;
  top: var(--space-6);
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.resumen-titulo {
  margin-bottom: var(--space-3);
  font-size: var(--text-md);
}

.cifra {
  font-family: var(--font-heading);
  font-size: 2rem;
  font-weight: 700;
  line-height: 1.15;
  color: var(--color-primary-dark);
}

.cifra span {
  font-family: var(--font-sans);
  font-size: var(--text-sm);
  font-weight: 500;
  color: var(--color-text-muted);
}

.barra {
  display: flex;
  gap: 2px;
  height: 10px;
  margin: var(--space-3) 0;
  overflow: hidden;
  border-radius: 999px;
  background: var(--color-neutral-bg);
}

.clasificaciones {
  display: grid;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
  font-size: var(--text-sm);
}

.clasificaciones li {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: var(--space-2);
}

.punto-color {
  width: 10px;
  height: 10px;
  border-radius: 3px;
  background: var(--color-text-subtle);
}

.equivalencias {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-4) var(--space-5);
  border-radius: var(--radius-lg);
  background: var(--color-primary-softer);
  font-size: var(--text-sm);
  color: var(--color-text);
}

.equivalencias h3 {
  font-size: var(--text-sm);
}

/* Confirmación */
.confirmacion {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-4);
  max-width: 860px;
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

.tabla-confirmacion {
  width: 100%;
}

.evidencia {
  display: flex;
  align-items: center;
  gap: var(--space-1);
  margin-top: var(--space-2);
}

@media (max-width: 1280px) {
  .captura-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .resumen {
    position: static;
  }
}
</style>
