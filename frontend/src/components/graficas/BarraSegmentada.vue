<script setup>
/**
 * Barra segmentada delgada (8 px, sin texto): reparto de un todo, con las cifras al lado.
 *   <BarraSegmentada etiqueta="Agua" :partes="[{ nombre: 'Medido', valor: 30, color: 'var(--serie-1)' }]" />
 */
import { computed } from 'vue'

import { formatearNumero } from '@/utils/format'

const props = defineProps({
  etiqueta: { type: String, required: true },
  partes: { type: Array, required: true }, // [{ nombre, valor, color }]
})

const total = computed(() => props.partes.reduce((s, p) => s + (p.valor || 0), 0))
const visibles = computed(() => props.partes.filter((p) => p.valor > 0))
const descripcion = computed(() =>
  total.value
    ? `${props.etiqueta}: ${props.partes
        .map((p) => `${p.nombre} ${formatearNumero(((p.valor || 0) / total.value) * 100, 0)} %`)
        .join(', ')}`
    : `${props.etiqueta}: sin datos`,
)
</script>

<template>
  <div class="segmentada" role="img" :aria-label="descripcion">
    <span
      v-for="parte in visibles"
      :key="parte.nombre"
      class="parte"
      :style="{ flexGrow: parte.valor, background: parte.color }"
    />
    <span v-if="!visibles.length" class="vacia" />
  </div>
</template>

<style scoped>
.segmentada {
  display: flex;
  gap: 2px;
  height: 8px;
}

.parte {
  flex-basis: 0;
  min-width: 4px;
  border-radius: var(--radius-full);
}

.vacia {
  flex: 1;
  border-radius: var(--radius-full);
  background: var(--color-neutral-bg);
}
</style>
