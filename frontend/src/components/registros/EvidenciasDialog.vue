<script setup>
/**
 * RF11 · Evidencias de un registro: lista para descargar y, si el periodo sigue abierto, adjuntar
 * otra (máximo 5 por registro; el backend valida formato, firma y tamaño).
 *
 *   <EvidenciasDialog v-model:open="abierto" :registro="registro" @adjuntada="alAdjuntar" />
 */
import { computed, ref, watch } from 'vue'
import { Download, Paperclip } from '@lucide/vue'

import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import FileDropzone from '@/components/ui/FileDropzone.vue'
import { guardarArchivo } from '@/services/api'
import {
  adjuntarEvidencia,
  descargarEvidencia,
  listarEvidencias,
} from '@/services/registrosService'
import { formatearFechaHora, formatearTamanoArchivo } from '@/utils/format'

const MAXIMO = 5

const abierto = defineModel('open', { type: Boolean, default: false })
const props = defineProps({ registro: { type: Object, default: null } })
const emit = defineEmits(['adjuntada'])

const evidencias = ref([])
const cargando = ref(false)
const error = ref('')
const archivo = ref(null)
const errorArchivo = ref('')
const subiendo = ref(false)

const puedeAdjuntar = computed(
  () => Boolean(props.registro?.periodo.abierto) && evidencias.value.length < MAXIMO,
)

watch(abierto, async (esAbierto) => {
  if (!esAbierto || !props.registro) return
  archivo.value = null
  errorArchivo.value = ''
  error.value = ''
  evidencias.value = []
  cargando.value = true
  try {
    evidencias.value = await listarEvidencias(props.registro.id)
  } catch (e) {
    error.value = e.message
  } finally {
    cargando.value = false
  }
})

async function descargar(evidencia) {
  error.value = ''
  try {
    guardarArchivo(await descargarEvidencia(evidencia))
  } catch (e) {
    error.value = e.message
  }
}

// El botón principal adjunta si hay periodo abierto; si no, solo cierra
async function confirmar() {
  if (!puedeAdjuntar.value) {
    abierto.value = false
    return
  }
  if (!archivo.value) {
    errorArchivo.value = 'Elige un archivo PDF, JPG o PNG de máximo 5 MB.'
    return
  }
  subiendo.value = true
  errorArchivo.value = ''
  try {
    const nueva = await adjuntarEvidencia(props.registro.id, archivo.value)
    evidencias.value = [...evidencias.value, nueva]
    archivo.value = null
    emit('adjuntada', evidencias.value.length)
  } catch (e) {
    errorArchivo.value = e.datos?.errores?.evidencia ?? e.message
  } finally {
    subiendo.value = false
  }
}
</script>

<template>
  <ConfirmDialog
    v-model:open="abierto"
    :titulo="registro ? `Evidencias de ${registro.folio}` : 'Evidencias'"
    :texto-confirmar="puedeAdjuntar ? 'Adjuntar evidencia' : 'Listo'"
    :cargando="subiendo"
    @confirmar="confirmar"
  >
    <template #icono>
      <Paperclip :size="20" />
    </template>

    <div class="contenido">
      <div v-if="error" class="alert alert-danger" role="alert">{{ error }}</div>

      <p v-if="cargando" class="text-muted">Cargando evidencias…</p>
      <p v-else-if="!evidencias.length" class="text-muted">Este registro no tiene evidencias.</p>
      <ul v-else class="lista">
        <li v-for="evidencia in evidencias" :key="evidencia.id">
          <div>
            <p class="nombre">{{ evidencia.nombre }}</p>
            <p class="text-muted detalle">
              {{ (evidencia.formato ?? '').toUpperCase() }}
              <template v-if="evidencia.bytes">
                · {{ formatearTamanoArchivo(evidencia.bytes) }}
              </template>
              <template v-if="evidencia.fechaCarga">
                · {{ formatearFechaHora(evidencia.fechaCarga) }}
              </template>
            </p>
          </div>
          <button
            type="button"
            class="btn btn-secondary btn-sm"
            :aria-label="`Descargar ${evidencia.nombre}`"
            @click="descargar(evidencia)"
          >
            <Download :size="16" aria-hidden="true" />
            Descargar
          </button>
        </li>
      </ul>

      <FileDropzone
        v-if="puedeAdjuntar && !cargando"
        v-model="archivo"
        label="Adjuntar otra evidencia (comprobante, memoria de cálculo o bitácora)"
        :error="errorArchivo"
      />
      <p v-else-if="registro && !registro.periodo.abierto" class="text-muted">
        El periodo está cerrado: ya no se pueden adjuntar evidencias.
      </p>
    </div>
  </ConfirmDialog>
</template>

<style scoped>
.contenido {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  text-align: left;
}

.lista {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.lista li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.nombre {
  margin: 0;
  font-weight: 600;
  word-break: break-all;
}

.detalle {
  margin: 0;
  font-size: var(--text-xs);
}
</style>
