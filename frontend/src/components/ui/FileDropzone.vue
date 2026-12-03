<script setup>
/**
 * Zona para arrastrar o seleccionar UN archivo de evidencia, con validación de formato y tamaño.
 * Si el archivo no es válido lo muestra en rojo con el motivo y NO lo asigna al v-model.
 *
 *   <FileDropzone
 *     v-model="form.evidencia"
 *     label="Evidencia (recibo de CFE o foto del medidor)"
 *     :error="intentado ? errores.evidencia : ''"
 *   />
 */
import { computed, ref, useId } from 'vue'
import { Upload, X } from '@lucide/vue'

import { formatearTamanoArchivo } from '@/utils/format'

const archivo = defineModel({ type: File, default: null })

const props = defineProps({
  label: { type: String, required: true },
  error: { type: String, default: '' },
  maxMb: { type: Number, default: 5 },
  formatos: { type: Array, default: () => ['pdf', 'jpg', 'jpeg', 'png'] },
})

const idLabel = useId()
const idInput = useId()
const idAyuda = useId()
const idError = useId()

const arrastrando = ref(false)
const rechazado = ref(null) // { nombre, extension, tamano, motivo }

const accept = computed(() => props.formatos.map((f) => `.${f}`).join(','))

// ['pdf', 'jpg', 'jpeg', 'png'] → "PDF, JPG o PNG"
const textoFormatos = computed(() => {
  const nombres = [...new Set(props.formatos.map((f) => (f === 'jpeg' ? 'jpg' : f)))].map((f) =>
    f.toUpperCase(),
  )
  return nombres.length > 1
    ? `${nombres.slice(0, -1).join(', ')} o ${nombres.at(-1)}`
    : (nombres[0] ?? '')
})

function extension(nombre) {
  return nombre.includes('.') ? nombre.split('.').pop().toLowerCase() : ''
}

function validar(file) {
  const formatoOk = props.formatos.includes(extension(file.name))
  const tamanoOk = file.size <= props.maxMb * 1024 * 1024
  if (formatoOk && tamanoOk) return ''

  if (!formatoOk && !tamanoOk) {
    return `Formato no permitido y supera ${props.maxMb} MB. Súbelo como ${textoFormatos.value}.`
  }
  if (!formatoOk) return `Formato no permitido. Súbelo como ${textoFormatos.value}.`
  return `Supera ${props.maxMb} MB. Redúcelo o súbelo en otro formato.`
}

function recibir(file) {
  if (!file) return
  const motivo = validar(file)
  if (motivo) {
    rechazado.value = {
      nombre: file.name,
      extension: extension(file.name).toUpperCase() || 'ARCH',
      tamano: formatearTamanoArchivo(file.size),
      motivo,
    }
    return
  }
  rechazado.value = null
  archivo.value = file
}

function alSeleccionar(evento) {
  recibir(evento.target.files[0])
  evento.target.value = '' // permite volver a elegir el mismo archivo
}

function alSoltar(evento) {
  arrastrando.value = false
  recibir(evento.dataTransfer.files[0])
}
</script>

<template>
  <div class="dropzone-field">
    <span :id="idLabel" class="label">{{ label }}</span>

    <!-- Archivo aceptado -->
    <div v-if="archivo" class="archivo">
      <span class="archivo-ext">{{ extension(archivo.name).toUpperCase() }}</span>
      <div class="archivo-info">
        <p class="archivo-nombre">{{ archivo.name }}</p>
        <p class="field-hint">{{ formatearTamanoArchivo(archivo.size) }} · listo para enviar</p>
      </div>
      <button
        type="button"
        class="btn-icon"
        :aria-label="`Quitar ${archivo.name}`"
        title="Quitar archivo"
        @click="archivo = null"
      >
        <X :size="16" />
      </button>
    </div>

    <!-- Zona para soltar / seleccionar -->
    <div
      v-else
      class="dropzone"
      :class="{ 'is-dragging': arrastrando, 'is-invalid': error }"
      @dragenter.prevent="arrastrando = true"
      @dragover.prevent="arrastrando = true"
      @dragleave.prevent="arrastrando = false"
      @drop.prevent="alSoltar"
    >
      <Upload :size="20" class="dropzone-icono" aria-hidden="true" />
      <div>
        <p class="dropzone-texto">
          Arrastra el archivo o <label :for="idInput" class="link">selecciónalo</label>
        </p>
        <p :id="idAyuda" class="field-hint">{{ textoFormatos }} · máximo {{ maxMb }} MB</p>
      </div>
      <input
        :id="idInput"
        type="file"
        class="sr-only"
        :accept="accept"
        :aria-labelledby="idLabel"
        :aria-describedby="error ? `${idAyuda} ${idError}` : idAyuda"
        :aria-invalid="Boolean(error)"
        @change="alSeleccionar"
      />
    </div>

    <!-- Archivo rechazado -->
    <div v-if="rechazado" class="archivo is-error" role="alert">
      <span class="archivo-ext">{{ rechazado.extension }}</span>
      <div class="archivo-info">
        <p class="archivo-nombre">{{ rechazado.nombre }} · {{ rechazado.tamano }}</p>
        <p class="archivo-motivo">{{ rechazado.motivo }}</p>
      </div>
      <button
        type="button"
        class="btn-icon"
        aria-label="Descartar aviso"
        title="Descartar"
        @click="rechazado = null"
      >
        <X :size="16" />
      </button>
    </div>

    <!-- También con archivo elegido: el backend puede rechazarlo (p. ej. si no es un PDF real) -->
    <p v-if="error" :id="idError" class="field-error">{{ error }}</p>
  </div>
</template>

<style scoped>
.dropzone-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.dropzone {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 14px var(--space-4);
  background: #f7faf8;
  border: 1.5px dashed var(--color-border-strong);
  border-radius: var(--radius-md);
  transition:
    border-color 0.15s,
    background-color 0.15s;
}

.dropzone:focus-within {
  border-color: var(--color-primary);
  box-shadow: var(--focus-ring);
}

.dropzone.is-dragging {
  background: var(--color-primary-softer);
  border-color: var(--color-primary);
}

/* Evita que los hijos disparen "dragleave" mientras se arrastra encima */
.dropzone.is-dragging * {
  pointer-events: none;
}

.dropzone.is-invalid {
  border-color: var(--color-danger);
}

.dropzone-icono {
  color: var(--color-primary);
}

.dropzone-texto {
  font-size: var(--text-sm);
  font-weight: 600;
}

.archivo {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 10px var(--space-3) 10px 14px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.archivo.is-error {
  background: var(--color-danger-bg);
  border-color: #f2c4bf;
}

.archivo-ext {
  display: grid;
  place-items: center;
  min-width: 40px;
  height: 32px;
  padding: 0 6px;
  border-radius: var(--radius-sm);
  background: var(--color-neutral-bg);
  font-size: 0.625rem;
  font-weight: 700;
  color: var(--color-neutral);
}

.archivo-info {
  flex: 1;
  min-width: 0;
}

.archivo-nombre {
  overflow: hidden;
  font-size: var(--text-sm);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.archivo-motivo {
  font-size: var(--text-xs);
  color: var(--color-danger);
}
</style>
