<script setup>
/**
 * Leyenda: la marca de color va al lado del nombre (el texto nunca lleva el color de la serie).
 *   <LeyendaGrafica :items="[{ nombre: 'Medido', color: 'var(--serie-1)' }]" forma="linea" />
 */
defineProps({
  items: { type: Array, required: true }, // [{ nombre, color }]
  forma: { type: String, default: 'rect' }, // 'rect' (barras) | 'linea' (líneas)
})
</script>

<template>
  <ul class="leyenda">
    <li v-for="item in items" :key="item.nombre">
      <span class="marca" :class="forma" :style="{ background: item.color }" aria-hidden="true" />
      {{ item.nombre }}
    </li>
  </ul>
</template>

<style scoped>
.leyenda {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2) var(--space-4);
  margin: 0;
  padding: 0;
  list-style: none;
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}

.leyenda li {
  display: flex;
  align-items: center;
  gap: 6px;
}

.marca.rect {
  width: 10px;
  height: 10px;
  border-radius: 2px;
}

.marca.linea {
  width: 14px;
  height: 2px;
  border-radius: 1px;
}
</style>
