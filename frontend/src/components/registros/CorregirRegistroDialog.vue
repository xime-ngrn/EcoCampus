<script setup>
/**
 * RF13 · Corregir la cantidad y las observaciones de un registro.
 *
 *   <CorregirRegistroDialog v-model:open="abierto" :registro="registro" @guardado="alGuardar" />
 *
 * Avisa antes de enviar con las mismas reglas de RF12 (cantidad positiva; fuera del rango de RF6,
 * solo con observaciones), pero el backend tiene la última palabra: sus errores por campo se
 * muestran junto a cada control. La huella y las metas las recalcula el backend.
 */
import { computed, reactive, ref, watch } from 'vue'
import { Pencil } from '@lucide/vue'

import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { TIPOS_REGISTRO } from '@/constants/registros'
import { actualizarRegistro } from '@/services/registrosService'
import { formatearCantidad } from '@/utils/format'

const OBSERVACIONES_MAX = 500

const abierto = defineModel('open', { type: Boolean, default: false })
const props = defineProps({ registro: { type: Object, default: null } })
const emit = defineEmits(['guardado'])

const form = reactive({ cantidad: '', observaciones: '' })
const errores = reactive({})
const errorGeneral = ref('')
const guardando = ref(false)

watch(abierto, (esAbierto) => {
  if (!esAbierto || !props.registro) return
  form.cantidad = String(props.registro.cantidad)
  form.observaciones = props.registro.observaciones ?? ''
  Object.keys(errores).forEach((k) => delete errores[k])
  errorGeneral.value = ''
})

const tipo = computed(() => TIPOS_REGISTRO[props.registro?.tipo] ?? { etiqueta: '' })
const cantidad = computed(() => Number(form.cantidad))
const cantidadValida = computed(
  () => form.cantidad !== '' && Number.isFinite(cantidad.value) && cantidad.value > 0,
)
const fueraDeRango = computed(() => {
  const rango = props.registro?.rango
  return Boolean(
    rango && cantidadValida.value && (cantidad.value < rango.min || cantidad.value > rango.max),
  )
})

// Vista previa con el mismo factor que ya tiene el registro (el backend vuelve a calcularla)
const emisionesNuevas = computed(() => {
  const r = props.registro
  if (!r || !cantidadValida.value || !r.cantidad || r.kgCO2e === null) return null
  return (r.kgCO2e / r.cantidad) * cantidad.value
})

function validar() {
  Object.keys(errores).forEach((k) => delete errores[k])
  if (!cantidadValida.value) errores.cantidad = 'Escribe una cantidad mayor que 0.'
  if (form.observaciones.length > OBSERVACIONES_MAX) {
    errores.observaciones = `Máximo ${OBSERVACIONES_MAX} caracteres.`
  } else if (fueraDeRango.value && !form.observaciones.trim()) {
    errores.observaciones = 'Está fuera del rango esperado: explica el motivo para poder guardarla.'
  }
  return Object.keys(errores).length === 0
}

async function guardar() {
  if (guardando.value || !validar()) return
  guardando.value = true
  errorGeneral.value = ''
  try {
    const actualizado = await actualizarRegistro(props.registro.id, {
      cantidad: cantidad.value,
      observaciones: form.observaciones.trim(),
    })
    emit('guardado', actualizado)
    abierto.value = false
  } catch (e) {
    Object.assign(errores, e.datos?.errores ?? {})
    errorGeneral.value = e.datos?.errores ? '' : e.message
  } finally {
    guardando.value = false
  }
}
</script>

<template>
  <ConfirmDialog
    v-model:open="abierto"
    titulo="Corregir registro"
    texto-confirmar="Guardar cambios"
    :cargando="guardando"
    @confirmar="guardar"
  >
    <template #icono>
      <Pencil :size="20" />
    </template>

    <form v-if="registro" class="form" novalidate @submit.prevent="guardar">
      <p class="text-muted">
        <strong>{{ registro.folio }}</strong> · {{ tipo.etiqueta }}
        <template v-if="registro.destino"
          >({{ registro.recurso }} → {{ registro.destino }})</template
        >
        · {{ registro.area.nombre }} · {{ registro.periodo.nombre }}
      </p>

      <div v-if="errorGeneral" class="alert alert-danger" role="alert">{{ errorGeneral }}</div>

      <div class="field">
        <label class="label" for="c-cantidad">Cantidad</label>
        <div class="con-unidad">
          <input
            id="c-cantidad"
            v-model="form.cantidad"
            class="input input-num"
            type="number"
            min="0.01"
            step="any"
            inputmode="decimal"
            :aria-invalid="Boolean(errores.cantidad)"
            :aria-describedby="errores.cantidad ? 'c-cantidad-error' : 'c-cantidad-ayuda'"
          />
          <span class="unidad">{{ registro.unidad }}</span>
        </div>
        <p v-if="errores.cantidad" id="c-cantidad-error" class="field-error">
          {{ errores.cantidad }}
        </p>
        <p v-else id="c-cantidad-ayuda" class="field-hint">
          Rango esperado: {{ formatearCantidad(registro.rango.min, 2) }} a
          {{ formatearCantidad(registro.rango.max, 2) }} {{ registro.unidad }}.
          <template v-if="emisionesNuevas !== null">
            Emisiones: ≈ {{ formatearCantidad(emisionesNuevas, 1) }} kg CO₂e.
          </template>
        </p>
      </div>

      <p v-if="registro.tipoIngreso === 'estimado'" class="alert alert-info">
        Es un dato estimado. La cantidad corregida sustituye a la estimación; la bitácora guarda el
        valor anterior.
      </p>

      <div class="field">
        <label class="label" for="c-observaciones">
          Observaciones
          <span v-if="fueraDeRango" class="badge badge-warning">Obligatorias: fuera de rango</span>
        </label>
        <textarea
          id="c-observaciones"
          v-model="form.observaciones"
          class="textarea"
          rows="3"
          :maxlength="OBSERVACIONES_MAX"
          placeholder="Motivo de la corrección o del valor fuera de rango"
          :aria-invalid="Boolean(errores.observaciones)"
          :aria-describedby="errores.observaciones ? 'c-observaciones-error' : undefined"
        ></textarea>
        <p v-if="errores.observaciones" id="c-observaciones-error" class="field-error">
          {{ errores.observaciones }}
        </p>
      </div>

      <!-- Permite enviar con Enter desde la cantidad -->
      <button type="submit" hidden>Guardar</button>
    </form>
  </ConfirmDialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  text-align: left;
}

.con-unidad {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.unidad {
  color: var(--color-text-muted);
  font-size: var(--text-sm);
  white-space: nowrap;
}

.label .badge {
  margin-left: var(--space-2);
}
</style>
