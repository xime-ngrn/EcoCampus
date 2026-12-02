<script setup>
/**
 * Diálogo para crear o editar un periodo (RF5).
 *
 *   <PeriodoFormDialog v-model:open="abierto" :periodo="periodoAEditar" @guardado="recargar" />
 *
 * `periodo = null` crea uno nuevo. Valida lo mismo que el backend para avisar antes de enviar,
 * pero el servidor tiene la última palabra: sus errores por campo se muestran junto a cada input.
 */
import { computed, reactive, ref, watch } from 'vue'
import { CalendarDays } from '@lucide/vue'

import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { DURACION_MAXIMA_DIAS, TIPOS_PERIODO } from '@/constants/periodos'
import { actualizarPeriodo, crearPeriodo } from '@/services/periodosService'
import { formatearNumero } from '@/utils/format'

const abierto = defineModel('open', { type: Boolean, default: false })
const props = defineProps({ periodo: { type: Object, default: null } })
const emit = defineEmits(['guardado'])

const CAMPOS_POBLACION = [
  { clave: 'poblacionAlumnos', etiqueta: 'Alumnos' },
  { clave: 'poblacionDocentes', etiqueta: 'Docentes' },
  { clave: 'poblacionPaae', etiqueta: 'Personal (PAAE)' },
]

const vacio = () => ({
  nombre: '',
  tipo: 'semestral',
  fechaInicio: '',
  fechaFin: '',
  poblacionAlumnos: 0,
  poblacionDocentes: 0,
  poblacionPaae: 0,
  diasHabiles: '',
})

const form = reactive(vacio())
const errores = reactive({})
const errorGeneral = ref('')
const guardando = ref(false)

const editando = computed(() => Boolean(props.periodo))

// Cada vez que se abre, parte de los datos del periodo (o de un formulario vacío)
watch(abierto, (esAbierto) => {
  if (!esAbierto) return
  const base = vacio()
  const origen = props.periodo ?? {}
  for (const campo of Object.keys(base)) form[campo] = origen[campo] ?? base[campo]
  Object.keys(errores).forEach((k) => delete errores[k])
  errorGeneral.value = ''
})

const diasNaturales = computed(() => {
  if (!form.fechaInicio || !form.fechaFin) return null
  const dias = (new Date(form.fechaFin) - new Date(form.fechaInicio)) / 86_400_000 + 1
  return dias > 0 ? dias : null
})

const poblacionTotal = computed(() =>
  CAMPOS_POBLACION.reduce((suma, { clave }) => suma + (Number(form[clave]) || 0), 0),
)

function validar() {
  const e = {}
  if (!form.nombre.trim()) e.nombre = 'El nombre es obligatorio.'
  else if (form.nombre.trim().length > 50) e.nombre = 'Máximo 50 caracteres.'

  if (!form.fechaInicio) e.fechaInicio = 'Indica la fecha de inicio.'
  if (!form.fechaFin) e.fechaFin = 'Indica la fecha de fin.'
  if (form.fechaInicio && form.fechaFin) {
    const maximo = DURACION_MAXIMA_DIAS[form.tipo]
    if (form.fechaInicio >= form.fechaFin) {
      e.fechaFin = 'La fecha de inicio debe ser anterior a la de fin.'
    } else if (diasNaturales.value > maximo) {
      e.fechaFin = `Un periodo ${form.tipo} no puede durar más de ${maximo} días.`
    }
  }

  CAMPOS_POBLACION.forEach(({ clave }) => {
    const valor = Number(form[clave])
    if (form[clave] === '' || !Number.isInteger(valor) || valor < 0) {
      e[clave] = 'Escribe un entero mayor o igual a 0.'
    }
  })
  if (!CAMPOS_POBLACION.some(({ clave }) => e[clave]) && poblacionTotal.value === 0) {
    e.poblacionAlumnos = 'La población total debe ser mayor a 0.'
  }

  const dias = Number(form.diasHabiles)
  if (form.diasHabiles === '' || !Number.isInteger(dias) || dias < 1) {
    e.diasHabiles = 'Escribe un entero mayor a 0.'
  } else if (diasNaturales.value && dias > diasNaturales.value) {
    e.diasHabiles = `No pueden exceder los ${diasNaturales.value} días del periodo.`
  }
  return e
}

async function guardar() {
  errorGeneral.value = ''
  Object.keys(errores).forEach((k) => delete errores[k])
  Object.assign(errores, validar())
  if (Object.keys(errores).length) return

  guardando.value = true
  const datos = {
    nombre: form.nombre.trim(),
    tipo: form.tipo,
    fechaInicio: form.fechaInicio,
    fechaFin: form.fechaFin,
    poblacionAlumnos: Number(form.poblacionAlumnos),
    poblacionDocentes: Number(form.poblacionDocentes),
    poblacionPaae: Number(form.poblacionPaae),
    diasHabiles: Number(form.diasHabiles),
  }
  try {
    const guardado = editando.value
      ? await actualizarPeriodo(props.periodo.id, datos)
      : await crearPeriodo(datos)
    abierto.value = false
    emit('guardado', guardado)
  } catch (error) {
    errorGeneral.value = error.message
    Object.assign(errores, error.datos?.errores ?? {})
  } finally {
    guardando.value = false
  }
}
</script>

<template>
  <ConfirmDialog
    v-model:open="abierto"
    :titulo="editando ? 'Editar periodo' : 'Nuevo periodo'"
    texto-confirmar="Guardar"
    :cargando="guardando"
    @confirmar="guardar"
  >
    <template #icono>
      <CalendarDays :size="20" />
    </template>

    <form class="form" novalidate @submit.prevent="guardar">
      <div v-if="errorGeneral" class="alert alert-danger" role="alert">{{ errorGeneral }}</div>

      <div class="field">
        <label class="label" for="p-nombre">Nombre</label>
        <input
          id="p-nombre"
          v-model="form.nombre"
          class="input"
          maxlength="50"
          placeholder="Ej. Ago-Dic 2026"
          :aria-invalid="Boolean(errores.nombre)"
          :aria-describedby="errores.nombre ? 'p-nombre-error' : undefined"
        />
        <p v-if="errores.nombre" id="p-nombre-error" class="field-error">{{ errores.nombre }}</p>
      </div>

      <div class="field">
        <label class="label" for="p-tipo">Tipo de periodo</label>
        <select id="p-tipo" v-model="form.tipo" class="select">
          <option v-for="(etiqueta, valor) in TIPOS_PERIODO" :key="valor" :value="valor">
            {{ etiqueta }}
          </option>
        </select>
      </div>

      <div class="par">
        <div class="field">
          <label class="label" for="p-inicio">Fecha de inicio</label>
          <input
            id="p-inicio"
            v-model="form.fechaInicio"
            class="input"
            type="date"
            :aria-invalid="Boolean(errores.fechaInicio)"
            :aria-describedby="errores.fechaInicio ? 'p-inicio-error' : undefined"
          />
          <p v-if="errores.fechaInicio" id="p-inicio-error" class="field-error">
            {{ errores.fechaInicio }}
          </p>
        </div>
        <div class="field">
          <label class="label" for="p-fin">Fecha de fin</label>
          <input
            id="p-fin"
            v-model="form.fechaFin"
            class="input"
            type="date"
            :aria-invalid="Boolean(errores.fechaFin)"
            :aria-describedby="errores.fechaFin ? 'p-fin-error' : undefined"
          />
          <p v-if="errores.fechaFin" id="p-fin-error" class="field-error">{{ errores.fechaFin }}</p>
        </div>
      </div>

      <fieldset class="poblacion">
        <legend class="label">
          Población escolar
          <span class="text-muted">· total {{ formatearNumero(poblacionTotal) }}</span>
        </legend>
        <div class="trio">
          <div v-for="campo in CAMPOS_POBLACION" :key="campo.clave" class="field">
            <label class="label-chico" :for="`p-${campo.clave}`">{{ campo.etiqueta }}</label>
            <input
              :id="`p-${campo.clave}`"
              v-model="form[campo.clave]"
              class="input"
              type="number"
              min="0"
              step="1"
              inputmode="numeric"
              :aria-invalid="Boolean(errores[campo.clave])"
              :aria-describedby="errores[campo.clave] ? `p-${campo.clave}-error` : undefined"
            />
          </div>
        </div>
        <template v-for="campo in CAMPOS_POBLACION" :key="campo.clave">
          <p v-if="errores[campo.clave]" :id="`p-${campo.clave}-error`" class="field-error">
            {{ campo.etiqueta }}: {{ errores[campo.clave] }}
          </p>
        </template>
      </fieldset>

      <div class="field">
        <label class="label" for="p-dias">Días hábiles</label>
        <input
          id="p-dias"
          v-model="form.diasHabiles"
          class="input"
          type="number"
          min="1"
          step="1"
          inputmode="numeric"
          :aria-invalid="Boolean(errores.diasHabiles)"
          :aria-describedby="errores.diasHabiles ? 'p-dias-error' : 'p-dias-ayuda'"
        />
        <p v-if="errores.diasHabiles" id="p-dias-error" class="field-error">
          {{ errores.diasHabiles }}
        </p>
        <p v-else-if="diasNaturales" id="p-dias-ayuda" class="ayuda">
          El periodo dura {{ diasNaturales }} días naturales.
        </p>
      </div>

      <!-- Permite enviar con Enter desde cualquier campo -->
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
  color: var(--color-text);
}

.par,
.trio {
  display: grid;
  gap: var(--space-3);
}

.par {
  grid-template-columns: 1fr 1fr;
}

.trio {
  grid-template-columns: repeat(3, 1fr);
}

.poblacion {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-width: 0;
  margin: 0;
  padding: 0;
  border: none;
}

.poblacion legend {
  margin-bottom: var(--space-2);
  padding: 0;
}

.label-chico {
  font-size: var(--text-xs);
  color: var(--color-text-muted);
}

.ayuda {
  font-size: var(--text-xs);
  color: var(--color-text-muted);
}

@media (max-width: 480px) {
  .par,
  .trio {
    grid-template-columns: 1fr;
  }
}
</style>
