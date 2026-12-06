<script setup>
/**
 * Tooltip de las gráficas. El valor va primero y en negritas; el nombre de la serie después,
 * con una línea corta de su color. Lo que muestra también está en la vista de tabla.
 *
 *   <TooltipGrafica :x="120" :y="40" titulo="Octubre 2026"
 *     :filas="[{ nombre: 'Medido', valor: '25,000 kWh', color: 'var(--serie-1)' }]" />
 */
defineProps({
  x: { type: Number, required: true },
  y: { type: Number, required: true },
  titulo: { type: String, default: '' },
  filas: { type: Array, default: () => [] },
  // Si el punto está en la mitad derecha, el tooltip se abre hacia la izquierda
  haciaIzquierda: { type: Boolean, default: false },
})
</script>

<template>
  <div
    class="tooltip"
    :class="{ izquierda: haciaIzquierda }"
    :style="{ left: `${x}px`, top: `${y}px` }"
    role="presentation"
  >
    <p v-if="titulo" class="tooltip-titulo">{{ titulo }}</p>
    <p v-for="fila in filas" :key="fila.nombre" class="tooltip-fila">
      <span v-if="fila.color" class="clave" :style="{ background: fila.color }" />
      <strong>{{ fila.valor }}</strong>
      <span class="nombre">{{ fila.nombre }}</span>
    </p>
  </div>
</template>

<style scoped>
.tooltip {
  position: absolute;
  z-index: 5;
  min-width: 140px;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: var(--shadow-lg);
  font-size: var(--text-sm);
  pointer-events: none;
  transform: translate(12px, -50%);
  white-space: nowrap;
}

.tooltip.izquierda {
  transform: translate(calc(-100% - 12px), -50%);
}

.tooltip-titulo {
  margin-bottom: var(--space-1);
  color: var(--color-text-muted);
  font-size: var(--text-xs);
}

.tooltip-fila {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.clave {
  width: 12px;
  height: 2px;
  border-radius: 1px;
}

.tooltip-fila strong {
  color: var(--color-heading);
  font-variant-numeric: tabular-nums;
}

.nombre {
  color: var(--color-text-muted);
}
</style>
