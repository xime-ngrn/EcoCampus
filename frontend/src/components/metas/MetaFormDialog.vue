<script setup>
/**
 * Diálogo para definir una meta de reducción (RF17).
 *
 *   <MetaFormDialog v-model:open="abierto" :periodos="periodos" :areas="areas" @guardado="recargar" />
 *
 * Mientras se llena, pide al backend la vista previa (consumo base y valor objetivo) para que el
 * directivo vea la meta antes de guardarla. El backend tiene la última palabra al guardar.
 */
import { computed, reactive, ref, watch } from 'vue'
import { Target } from '@lucide/vue'

import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { TIPOS_REGISTRO } from '@/constants/registros'
import { crearMeta, vistaPreviaMeta } from '@/services/metasService'
import { formatearCantidad } from '@/utils/format'

const abierto = defineModel('open', { type: Boolean, default: false })
const props = defineProps({
  periodos: { type: Array, required: true }, // [{ id, nombre, fechaInicio, fechaFin }]
  areas: { type: Array, required: true }, // [{ id, nombre }]
})
const emit = defineEmits(['guardado'])

const vacio = () => ({
  rubro: 'electricidad',
  areaId: '', // '' = todo el campus
  porcentajeReduccion: 10,
  periodoBaseId: '',
  periodoObjetivoId: '',
})

const form = reactive(vacio())
const errores = reactive({})
const errorGeneral = ref('')
const guardando = ref(false)

// Del más antiguo al más reciente, que es como se piensa "base → objetivo"
const periodosOrdenados = computed(() =>
  [...props.periodos].sort((a, b) => a.fechaInicio.localeCompare(b.fechaInicio)),
)
const periodoBase = computed(() => props.periodos.find((p) => p.id === form.periodoBaseId))
// Solo periodos que empiezan después de que termina el base (regla del backend)
const periodosObjetivo = computed(() =>
  periodosOrdenados.value.filter(
    (p) => !periodoBase.value || p.fechaInicio > periodoBase.value.fechaFin,
  ),
)

watch(abierto, (esAbierto) => {
  if (!esAbierto) return
  Object.assign(form, vacio())
  limpiarErrores()
  vistaPrevia.value = null
})

watch(periodosObjetivo, (opciones) => {
  if (!opciones.some((p) => p.id === form.periodoObjetivoId)) form.periodoObjetivoId = ''
})

function limpiarErrores() {
  Object.keys(errores).forEach((k) => delete errores[k])
  errorGeneral.value = ''
}

function datos() {
  return {
    rubro: form.rubro,
    areaId: form.areaId === '' ? null : form.areaId,
    porcentajeReduccion: Number(form.porcentajeReduccion),
    periodoBaseId: form.periodoBaseId,
    periodoObjetivoId: form.periodoObjetivoId,
  }
}

function validar() {
  const e = {}
  const porcentaje = Number(form.porcentajeReduccion)
  if (form.porcentajeReduccion === '' || !(porcentaje > 0 && porcentaje <= 100)) {
    e.porcentajeReduccion = 'Escribe un porcentaje mayor a 0 y máximo 100.'
  }
  if (!form.periodoBaseId) e.periodoBaseId = 'Elige el periodo base.'
  if (!form.periodoObjetivoId) e.periodoObjetivoId = 'Elige el periodo objetivo.'
  return e
}

// ---------- Vista previa (consumo base y valor objetivo) ----------
const vistaPrevia = ref(null) // { valorBase, valorObjetivo, unidad } | { error }
let ultimaVista = 0
let temporizador = null

watch(
  () => [form.rubro, form.areaId, form.porcentajeReduccion, form.periodoBaseId],
  () => {
    clearTimeout(temporizador)
    const porcentaje = Number(form.porcentajeReduccion)
    if (!abierto.value || !form.periodoBaseId || !(porcentaje > 0 && porcentaje <= 100)) {
      vistaPrevia.value = null
      return
    }
    temporizador = setTimeout(pedirVistaPrevia, 300)
  },
)

async function pedirVistaPrevia() {
  const peticion = ++ultimaVista
  // El objetivo todavía puede faltar: para la vista previa basta con el base
  const cuerpo = { ...datos(), periodoObjetivoId: form.periodoObjetivoId || ultimoPeriodoId() }
  try {
    const resultado = await vistaPreviaMeta(cuerpo)
    if (peticion === ultimaVista) vistaPrevia.value = resultado
  } catch (e) {
    if (peticion !== ultimaVista) return
    vistaPrevia.value = {
      error: e.datos?.errores?.periodoBaseId ?? e.datos?.errores?.areaId ?? null,
    }
  }
}

// Cualquier periodo posterior al base sirve para calcular la vista previa
function ultimoPeriodoId() {
  return periodosObjetivo.value.at(-1)?.id ?? form.periodoBaseId
}

// ---------- Guardar ----------
async function guardar() {
  limpiarErrores()
  Object.assign(errores, validar())
  if (Object.keys(errores).length) return

  guardando.value = true
  try {
    const meta = await crearMeta(datos())
    abierto.value = false
    emit('guardado', meta)
  } catch (error) {
    errorGeneral.value = error.message
    Object.assign(errores, error.datos?.errores ?? {})
  } finally {
    guardando.value = false
  }
}

const unidad = computed(() => vistaPrevia.value?.unidad ?? TIPOS_REGISTRO[form.rubro]?.unidad)
</script>

<template>
  <ConfirmDialog
    v-model:open="abierto"
    titulo="Nueva meta de reducción"
    texto-confirmar="Guardar meta"
    :cargando="guardando"
    @confirmar="guardar"
  >
    <template #icono>
      <Target :size="20" />
    </template>

    <form class="form" novalidate @submit.prevent="guardar">
      <div v-if="errorGeneral" class="alert alert-danger" role="alert">{{ errorGeneral }}</div>

      <div class="par">
        <div class="field">
          <label class="label" for="m-rubro">Rubro</label>
          <select
            id="m-rubro"
            v-model="form.rubro"
            class="select"
            :aria-invalid="Boolean(errores.rubro)"
          >
            <option v-for="(tipo, clave) in TIPOS_REGISTRO" :key="clave" :value="clave">
              {{ tipo.etiqueta }}
            </option>
          </select>
          <p v-if="errores.rubro" class="field-error">{{ errores.rubro }}</p>
        </div>

        <div class="field">
          <label class="label" for="m-area">Área</label>
          <select
            id="m-area"
            v-model="form.areaId"
            class="select"
            :aria-invalid="Boolean(errores.areaId)"
          >
            <option value="">Todo el campus</option>
            <option v-for="area in areas" :key="area.id" :value="area.id">
              {{ area.nombre }}
            </option>
          </select>
          <p v-if="errores.areaId" class="field-error">{{ errores.areaId }}</p>
        </div>
      </div>

      <div class="field campo-porcentaje">
        <label class="label" for="m-porcentaje">Reducción</label>
        <div class="input-unit">
          <input
            id="m-porcentaje"
            v-model="form.porcentajeReduccion"
            class="input input-num"
            type="number"
            min="0.01"
            max="100"
            step="0.01"
            inputmode="decimal"
            :aria-invalid="Boolean(errores.porcentajeReduccion)"
            :aria-describedby="errores.porcentajeReduccion ? 'm-porcentaje-error' : undefined"
          />
          <span>%</span>
        </div>
        <p v-if="errores.porcentajeReduccion" id="m-porcentaje-error" class="field-error">
          {{ errores.porcentajeReduccion }}
        </p>
      </div>

      <div class="par">
        <div class="field">
          <label class="label" for="m-base">Periodo base</label>
          <select
            id="m-base"
            v-model="form.periodoBaseId"
            class="select"
            :aria-invalid="Boolean(errores.periodoBaseId)"
            :aria-describedby="errores.periodoBaseId ? 'm-base-error' : undefined"
          >
            <option value="" disabled>Selecciona…</option>
            <option v-for="p in periodosOrdenados" :key="p.id" :value="p.id">
              {{ p.nombre }}
            </option>
          </select>
          <p v-if="errores.periodoBaseId" id="m-base-error" class="field-error">
            {{ errores.periodoBaseId }}
          </p>
        </div>

        <div class="field">
          <label class="label" for="m-objetivo">Periodo objetivo</label>
          <select
            id="m-objetivo"
            v-model="form.periodoObjetivoId"
            class="select"
            :disabled="!periodosObjetivo.length"
            :aria-invalid="Boolean(errores.periodoObjetivoId)"
            :aria-describedby="errores.periodoObjetivoId ? 'm-objetivo-error' : undefined"
          >
            <option value="" disabled>
              {{ periodosObjetivo.length ? 'Selecciona…' : 'No hay periodos posteriores' }}
            </option>
            <option v-for="p in periodosObjetivo" :key="p.id" :value="p.id">
              {{ p.nombre }}
            </option>
          </select>
          <p v-if="errores.periodoObjetivoId" id="m-objetivo-error" class="field-error">
            {{ errores.periodoObjetivoId }}
          </p>
        </div>
      </div>

      <div class="vista-previa" aria-live="polite">
        <template v-if="vistaPrevia?.valorBase !== undefined">
          <div>
            <span class="label-chico">Consumo base</span>
            <strong>{{ formatearCantidad(vistaPrevia.valorBase, 2) }} {{ unidad }}</strong>
          </div>
          <div>
            <span class="label-chico">Valor objetivo</span>
            <strong class="objetivo">
              {{ formatearCantidad(vistaPrevia.valorObjetivo, 2) }} {{ unidad }}
            </strong>
          </div>
        </template>
        <p v-else-if="vistaPrevia?.error" class="field-error">{{ vistaPrevia.error }}</p>
        <p v-else class="text-muted">
          Elige el periodo base para ver el consumo y el valor objetivo.
        </p>
      </div>

      <button type="submit" hidden>Guardar</button>
    </form>
  </ConfirmDialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  margin-top: var(--space-2);
}

.par {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--space-3);
}

.campo-porcentaje {
  max-width: 12rem;
}

.label-chico {
  display: block;
  font-size: var(--text-xs);
  color: var(--color-text-muted);
}

.vista-previa {
  display: flex;
  gap: var(--space-6);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-md);
  background: var(--color-primary-softer);
}

.objetivo {
  color: var(--color-primary-dark);
}

@media (max-width: 560px) {
  .par {
    grid-template-columns: 1fr;
  }
}
</style>
