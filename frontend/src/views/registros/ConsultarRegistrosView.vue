<script setup>
/**
 * RF13 · Consultar, corregir y eliminar registros.
 *
 * La misma pantalla sirve para dos rutas:
 *  - «Consultar registros» (Administrador): todos los registros, con filtro por capturista.
 *  - «Mis registros» (Capturista, `propios`): solo los que capturó; el backend lo garantiza.
 *
 * Solo se corrige o elimina en periodos abiertos (RF5). Corregir usa las reglas de RF12 y eliminar
 * es una baja lógica: el registro deja de contar en indicadores, huella y metas, pero queda en el
 * historial (RF22). Las evidencias (RF11) se consultan y se adjuntan desde aquí.
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { CircleExclamationPoint, Paperclip, Pencil, Trash } from '@lucide/vue'

import CorregirRegistroDialog from '@/components/registros/CorregirRegistroDialog.vue'
import EvidenciasDialog from '@/components/registros/EvidenciasDialog.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { TIPOS_REGISTRO, VALIDACIONES } from '@/constants/registros'
import { ROLES } from '@/constants/roles'
import { listarPeriodos } from '@/services/periodosService'
import { eliminarRegistro, listarRegistros } from '@/services/registrosService'
import { listarUsuarios } from '@/services/usuariosService'
import { formatearCantidad } from '@/utils/format'

const props = defineProps({ propios: { type: Boolean, default: false } })

const POR_PAGINA = 10

// ---------- Filtros ----------
const filtros = reactive({ tipo: '', periodoId: '', capturistaId: '' })
const periodos = ref([])
const capturistas = ref([])

// ---------- Datos y estados ----------
const registros = ref([])
const cargando = ref(false)
const error = ref('')
const aviso = ref(null) // { tipo: 'success' | 'danger', texto }
const pagina = ref(1)

let ultimaPeticion = 0

async function cargarRegistros() {
  // Si los filtros cambian rápido, solo importa la ÚLTIMA respuesta
  const peticion = ++ultimaPeticion
  cargando.value = true
  error.value = ''
  try {
    const datos = await listarRegistros({
      tipo: filtros.tipo,
      periodoId: filtros.periodoId,
      capturistaId: props.propios ? '' : filtros.capturistaId,
    })
    if (peticion !== ultimaPeticion) return
    registros.value = datos
    pagina.value = 1
  } catch (e) {
    if (peticion === ultimaPeticion) error.value = e.message
  } finally {
    if (peticion === ultimaPeticion) cargando.value = false
  }
}

onMounted(async () => {
  cargarRegistros()
  periodos.value = await listarPeriodos().catch(() => [])
  if (!props.propios) {
    capturistas.value = await listarUsuarios({ rol: ROLES.CAPTURISTA }).catch(() => [])
  }
})

watch(filtros, () => {
  aviso.value = null
  cargarRegistros()
})

// ---------- Paginación (en el cliente) ----------
const totalPaginas = computed(() => Math.max(1, Math.ceil(registros.value.length / POR_PAGINA)))
const registrosPagina = computed(() =>
  registros.value.slice((pagina.value - 1) * POR_PAGINA, pagina.value * POR_PAGINA),
)
const resumen = computed(() => {
  const n = registros.value.length
  return `${n} ${n === 1 ? 'registro vigente' : 'registros vigentes'}`
})

const titulo = computed(() => (props.propios ? 'Mis registros' : 'Consultar registros'))
const subtitulo = computed(() =>
  props.propios
    ? 'Los registros que capturaste. Puedes corregirlos, eliminarlos o adjuntarles evidencias mientras su periodo siga abierto.'
    : 'Todos los registros vigentes. Puedes corregir o eliminar los de periodos abiertos.',
)

const tipoDe = (registro) => TIPOS_REGISTRO[registro.tipo] ?? { etiqueta: registro.tipo }
const validacionDe = (registro) =>
  VALIDACIONES[registro.validacion] ?? { etiqueta: registro.validacion, clase: '' }
const motivoBloqueo = (registro) =>
  registro.periodo.abierto ? '' : `El periodo «${registro.periodo.nombre}» ya está cerrado`

function reemplazar(actualizado) {
  registros.value = registros.value.map((r) => (r.id === actualizado.id ? actualizado : r))
}

// ---------- Corregir ----------
const dialogoCorregir = ref(false)
const porCorregir = ref(null)

function corregir(registro) {
  porCorregir.value = registro
  aviso.value = null
  dialogoCorregir.value = true
}

function alCorregir(actualizado) {
  reemplazar(actualizado)
  aviso.value = {
    tipo: 'success',
    texto: `Se corrigió ${actualizado.folio}: ${formatearCantidad(actualizado.cantidad, 2)} ${actualizado.unidad}. La huella y las metas ya se recalcularon.`,
  }
}

// ---------- Evidencias ----------
const dialogoEvidencias = ref(false)
const conEvidencias = ref(null)

function verEvidencias(registro) {
  conEvidencias.value = registro
  dialogoEvidencias.value = true
}

function alAdjuntar(total) {
  reemplazar({ ...conEvidencias.value, evidencias: total })
}

// ---------- Eliminar ----------
const dialogoEliminar = ref(false)
const porEliminar = ref(null)
const eliminando = ref(false)

function pedirConfirmacion(registro) {
  porEliminar.value = registro
  dialogoEliminar.value = true
}

async function confirmarEliminacion() {
  const { id, folio } = porEliminar.value
  eliminando.value = true
  try {
    await eliminarRegistro(id)
    registros.value = registros.value.filter((r) => r.id !== id)
    pagina.value = Math.min(pagina.value, totalPaginas.value)
    aviso.value = {
      tipo: 'success',
      texto: `Se eliminó ${folio}. Ya no cuenta en indicadores, huella ni metas; sigue en el historial.`,
    }
  } catch (e) {
    aviso.value = { tipo: 'danger', texto: e.message }
  } finally {
    eliminando.value = false
    dialogoEliminar.value = false
  }
}
</script>

<template>
  <div class="page">
    <PageHeader :titulo="titulo" :subtitulo="subtitulo" />

    <!-- Filtros -->
    <section class="card card-body filtros" aria-label="Filtros">
      <div class="chips" role="group" aria-label="Tipo de registro">
        <button
          type="button"
          class="chip"
          :aria-pressed="filtros.tipo === ''"
          @click="filtros.tipo = ''"
        >
          Todos
        </button>
        <button
          v-for="(tipo, clave) in TIPOS_REGISTRO"
          :key="clave"
          type="button"
          class="chip"
          :aria-pressed="filtros.tipo === clave"
          @click="filtros.tipo = clave"
        >
          {{ tipo.etiqueta }}
        </button>
      </div>

      <div class="filtros-grid">
        <div class="field">
          <label class="label" for="f-periodo">Periodo</label>
          <select id="f-periodo" v-model="filtros.periodoId" class="select">
            <option value="">Todos los periodos</option>
            <option v-for="p in periodos" :key="p.id" :value="p.id">
              {{ p.nombre }}{{ p.estado === 'abierto' ? ' · abierto' : '' }}
            </option>
          </select>
        </div>

        <div v-if="!propios" class="field">
          <label class="label" for="f-capturista">Capturista</label>
          <select id="f-capturista" v-model="filtros.capturistaId" class="select">
            <option value="">Todos</option>
            <option v-for="c in capturistas" :key="c.id" :value="c.id">{{ c.nombre }}</option>
          </select>
        </div>
      </div>
    </section>

    <div v-if="aviso" class="alert" :class="`alert-${aviso.tipo}`" role="status">
      {{ aviso.texto }}
    </div>

    <!-- Tabla con sus estados -->
    <section class="card" aria-label="Registros">
      <div v-if="error" class="estado">
        <div class="alert alert-danger" role="alert">
          <CircleExclamationPoint :size="18" aria-hidden="true" />
          {{ error }}
        </div>
        <button type="button" class="btn btn-secondary btn-sm" @click="cargarRegistros">
          Reintentar
        </button>
      </div>

      <p v-else-if="cargando && !registros.length" class="estado text-muted">Cargando registros…</p>

      <p v-else-if="!registros.length" class="estado text-muted">
        No hay registros con estos filtros.
      </p>

      <template v-else>
        <div class="table-wrapper" :class="{ 'is-loading': cargando }" :aria-busy="cargando">
          <table class="table">
            <thead>
              <tr>
                <th scope="col">Folio</th>
                <th scope="col">Tipo</th>
                <th scope="col">Periodo</th>
                <th scope="col">Área o medidor</th>
                <th scope="col" class="num">Cantidad</th>
                <th scope="col" class="num">kg CO₂e</th>
                <th scope="col">Validación</th>
                <th v-if="!propios" scope="col">Capturó</th>
                <th scope="col" class="num">Acciones</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="registro in registrosPagina" :key="registro.id">
                <td class="text-muted folio">{{ registro.folio }}</td>
                <td>
                  <span class="tipo">{{ tipoDe(registro).etiqueta }}</span>
                  <span v-if="registro.destino" class="sub text-muted">
                    {{ registro.recurso }} → {{ registro.destino }}
                  </span>
                  <span v-if="registro.tipoIngreso === 'estimado'" class="sub text-muted">
                    Estimado
                  </span>
                </td>
                <td>
                  {{ registro.periodo.nombre }}
                  <span v-if="!registro.periodo.abierto" class="sub text-muted">Cerrado</span>
                </td>
                <td>{{ registro.area.nombre }}</td>
                <td class="num">
                  {{ formatearCantidad(registro.cantidad, 2) }} {{ registro.unidad }}
                </td>
                <td class="num">
                  {{ registro.kgCO2e === null ? '—' : formatearCantidad(registro.kgCO2e, 1) }}
                </td>
                <td>
                  <span :class="validacionDe(registro).clase">
                    {{ validacionDe(registro).etiqueta }}
                  </span>
                </td>
                <td v-if="!propios">{{ registro.capturista.nombre }}</td>
                <td>
                  <div class="acciones">
                    <button
                      type="button"
                      class="btn-icon con-contador"
                      :title="
                        registro.evidencias
                          ? `${registro.evidencias} evidencia(s)`
                          : 'Sin evidencias: adjuntar'
                      "
                      :aria-label="`Evidencias de ${registro.folio} (${registro.evidencias})`"
                      @click="verEvidencias(registro)"
                    >
                      <Paperclip :size="16" />
                      <span v-if="registro.evidencias" class="contador">
                        {{ registro.evidencias }}
                      </span>
                    </button>

                    <button
                      type="button"
                      class="btn-icon"
                      :disabled="!registro.periodo.abierto"
                      :title="motivoBloqueo(registro) || 'Corregir'"
                      :aria-label="`Corregir ${registro.folio}`"
                      @click="corregir(registro)"
                    >
                      <Pencil :size="16" />
                    </button>

                    <button
                      type="button"
                      class="btn-icon is-danger"
                      :disabled="!registro.periodo.abierto"
                      :title="motivoBloqueo(registro) || 'Eliminar'"
                      :aria-label="`Eliminar ${registro.folio}`"
                      @click="pedirConfirmacion(registro)"
                    >
                      <Trash :size="16" />
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <footer class="tabla-footer">
          <p class="text-muted">{{ resumen }} · página {{ pagina }} de {{ totalPaginas }}</p>
          <div class="paginacion">
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              :disabled="pagina === 1"
              @click="pagina--"
            >
              Anterior
            </button>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              :disabled="pagina === totalPaginas"
              @click="pagina++"
            >
              Siguiente
            </button>
          </div>
        </footer>
      </template>
    </section>

    <CorregirRegistroDialog
      v-model:open="dialogoCorregir"
      :registro="porCorregir"
      @guardado="alCorregir"
    />

    <EvidenciasDialog
      v-model:open="dialogoEvidencias"
      :registro="conEvidencias"
      @adjuntada="alAdjuntar"
    />

    <ConfirmDialog
      v-model:open="dialogoEliminar"
      titulo="¿Eliminar registro?"
      texto-confirmar="Eliminar"
      peligro
      :cargando="eliminando"
      @confirmar="confirmarEliminacion"
    >
      <template #icono>
        <Trash :size="20" />
      </template>
      <template v-if="porEliminar">
        Se eliminará <strong>{{ porEliminar.folio }}</strong> ({{ tipoDe(porEliminar).etiqueta }},
        {{ porEliminar.area.nombre }}, {{ porEliminar.periodo.nombre }}). Dejará de contar en los
        indicadores, la huella y las metas, y quedará en el historial como eliminado.
      </template>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.filtros {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.filtros-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 280px));
  gap: var(--space-4);
}

.folio {
  white-space: nowrap;
}

.tipo {
  font-weight: 600;
}

.sub {
  display: block;
  font-size: var(--text-xs);
}

.acciones {
  display: flex;
  justify-content: flex-end;
  gap: 2px;
}

.con-contador {
  position: relative;
}

.contador {
  position: absolute;
  top: 0;
  right: 0;
  min-width: 16px;
  padding: 0 4px;
  border-radius: var(--radius-full);
  background: var(--color-primary);
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  line-height: 16px;
  text-align: center;
}

.table-wrapper.is-loading {
  opacity: 0.6;
  transition: opacity 0.15s;
}

.tabla-footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
  font-size: var(--text-xs);
}

.paginacion {
  display: flex;
  gap: var(--space-2);
}

.estado {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-3);
  padding: var(--space-8) var(--space-5);
}
</style>
