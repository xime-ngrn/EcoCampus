<script setup>
/**
 * Barras horizontales con la etiqueta a la izquierda y el valor al final.
 *
 *   <BarrasHorizontales titulo="Huella por fuente" unidad="kg CO₂e"
 *     :items="[{ clave: 'agua', etiqueta: 'Agua', valor: 1221.3 }]" />
 *
 * Por defecto (partes de un todo) van de mayor a menor, de un solo color, y la participación (%)
 * aparece al señalar o enfocar la fila. Para comparar (RF16) se usa `:ordenar="false"
 * :participacion="false"` y cada item puede traer su `color` y una `nota` («base»).
 */
import { computed, ref } from 'vue'

import { formatearCantidad, formatearNumero } from '@/utils/format'

const props = defineProps({
  titulo: { type: String, required: true },
  unidad: { type: String, default: '' },
  items: { type: Array, required: true }, // [{ clave, etiqueta, valor, color?, nota? }]
  color: { type: String, default: 'var(--serie-1)' },
  decimales: { type: Number, default: 1 },
  ordenar: { type: Boolean, default: true },
  participacion: { type: Boolean, default: true },
})

const activo = ref(null)

const total = computed(() => props.items.reduce((s, item) => s + (item.valor || 0), 0))
const maximo = computed(() => Math.max(0, ...props.items.map((item) => item.valor || 0)))
const filas = computed(() =>
  (props.ordenar
    ? [...props.items].sort((a, b) => (b.valor || 0) - (a.valor || 0))
    : props.items
  ).map((item) => ({
    ...item,
    ancho: maximo.value ? ((item.valor || 0) / maximo.value) * 100 : 0,
    porcentaje: total.value ? ((item.valor || 0) / total.value) * 100 : 0,
  })),
)

const formato = (valor) =>
  `${formatearCantidad(valor || 0, props.decimales)} ${props.unidad}`.trim()

function descripcion(fila) {
  const nota = fila.nota ? ` (${fila.nota})` : ''
  const parte = props.participacion ? `, ${formatearNumero(fila.porcentaje, 1)} % del total` : ''
  return `${fila.etiqueta}${nota}: ${formato(fila.valor)}${parte}`
}
</script>

<template>
  <ul class="barras" :aria-label="titulo">
    <li
      v-for="fila in filas"
      :key="fila.clave"
      class="fila"
      tabindex="0"
      :aria-label="descripcion(fila)"
      @pointerenter="activo = fila.clave"
      @pointerleave="activo = null"
      @focus="activo = fila.clave"
      @blur="activo = null"
    >
      <span class="etiqueta">
        {{ fila.etiqueta }}
        <small v-if="fila.nota" class="nota">{{ fila.nota }}</small>
      </span>
      <span class="pista" aria-hidden="true">
        <span
          class="barra"
          :style="{
            width: `${fila.ancho}%`,
            background: fila.color ?? color,
            opacity: activo === null || activo === fila.clave ? 1 : 0.45,
          }"
        />
      </span>
      <span class="valor" aria-hidden="true">
        {{ formato(fila.valor) }}
        <small v-if="participacion && activo === fila.clave"
          >· {{ formatearNumero(fila.porcentaje, 1) }} %</small
        >
      </span>
    </li>
  </ul>
</template>

<style scoped>
.barras {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.fila {
  display: grid;
  grid-template-columns: 110px minmax(0, 1fr) minmax(150px, auto);
  align-items: center;
  gap: var(--space-3);
  border-radius: var(--radius-sm);
  outline: none;
}

.fila:focus-visible {
  box-shadow: var(--focus-ring);
}

.etiqueta {
  display: flex;
  flex-direction: column;
  color: var(--color-text);
  font-size: var(--text-sm);
  line-height: 1.25;
}

.nota {
  color: var(--color-text-muted);
  font-size: var(--text-xs);
}

.pista {
  display: block;
  height: 20px;
  border-left: 1px solid var(--grafica-eje);
}

.barra {
  display: block;
  height: 100%;
  min-width: 0;
  border-radius: 0 4px 4px 0;
  transition: opacity 0.15s;
}

.valor {
  color: var(--color-heading);
  font-size: var(--text-sm);
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  text-align: right;
}

.valor small {
  color: var(--color-text-muted);
  font-weight: 400;
}
</style>
