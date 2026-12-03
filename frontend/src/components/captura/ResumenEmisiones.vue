<script setup>
/**
 * Panel lateral con el resumen en vivo de una captura: consumo, emisiones, rango esperado
 * y desglose. Sirve para electricidad, agua o papel (cambia `unidad` y `factor`).
 *
 *   <ResumenEmisiones
 *     :cantidad="kwh"
 *     unidad="kWh"
 *     :factor="catalogo.factor"        ← { valor, unidad, fuente }
 *     :rango="medidor?.rangoKwh"       ← { min, max } (opcional)
 *     :desglose="[{ etiqueta, valor }]" (opcional; se agrupa por etiqueta)
 *   >
 *     <template #calculo>33,860 kWh × 0.444 = 15,034 kg CO₂e</template>
 *   </ResumenEmisiones>
 */
import { computed } from 'vue'

import { calcularEmisiones } from '@/utils/calculos'
import { formatearCantidad } from '@/utils/format'

const MAX_FILAS_DESGLOSE = 5

const props = defineProps({
  titulo: { type: String, default: 'Resumen del registro' },
  cantidad: { type: Number, default: 0 },
  unidad: { type: String, required: true },
  factor: { type: Object, required: true },
  rango: { type: Object, default: null },
  desglose: { type: Array, default: () => [] },
  tituloDesglose: { type: String, default: 'Desglose' },
})

const hayCantidad = computed(() => props.cantidad > 0)
const emisiones = computed(() => calcularEmisiones(props.cantidad, props.factor.valor))

const estadoRango = computed(() => {
  if (!props.rango || !hayCantidad.value) return null
  const dentro = props.cantidad >= props.rango.min && props.cantidad <= props.rango.max
  return dentro
    ? { texto: 'Dentro del rango', clase: 'badge-success' }
    : { texto: 'Fuera de rango', clase: 'badge-warning' }
})

// Agrupa por etiqueta, ordena de mayor a menor y junta lo que sobra en "Otros"
const filas = computed(() => {
  const porEtiqueta = new Map()
  for (const { etiqueta, valor } of props.desglose) {
    if (valor > 0) porEtiqueta.set(etiqueta, (porEtiqueta.get(etiqueta) ?? 0) + valor)
  }
  const ordenadas = [...porEtiqueta]
    .map(([etiqueta, valor]) => ({ etiqueta, valor }))
    .sort((a, b) => b.valor - a.valor)
  const total = ordenadas.reduce((suma, f) => suma + f.valor, 0)

  const visibles = ordenadas.slice(0, MAX_FILAS_DESGLOSE)
  const resto = ordenadas.slice(MAX_FILAS_DESGLOSE).reduce((suma, f) => suma + f.valor, 0)
  if (resto > 0) visibles.push({ etiqueta: 'Otros', valor: resto })

  return visibles.map((f) => ({ ...f, porcentaje: total ? (f.valor / total) * 100 : 0 }))
})
</script>

<template>
  <aside class="resumen" aria-label="Resumen del registro">
    <section class="card card-body">
      <h2 class="resumen-titulo">{{ titulo }}</h2>

      <p class="field-hint">Consumo del periodo</p>
      <p class="cifra" aria-live="polite">
        {{ hayCantidad ? formatearCantidad(cantidad) : '—' }} <span>{{ unidad }}</span>
      </p>

      <dl class="datos">
        <div>
          <dt>Emisiones estimadas</dt>
          <dd>
            {{ hayCantidad ? formatearCantidad(emisiones, emisiones < 10 ? 1 : 0) : '—' }} kg CO₂e
          </dd>
        </div>
        <div v-if="rango">
          <dt>Rango esperado</dt>
          <dd>
            {{ formatearCantidad(rango.min) }} – {{ formatearCantidad(rango.max) }} {{ unidad }}
          </dd>
        </div>
      </dl>

      <span v-if="estadoRango" class="badge" :class="estadoRango.clase">
        {{ estadoRango.texto }}
      </span>

      <div v-if="filas.length" class="desglose">
        <h3 class="label">{{ tituloDesglose }}</h3>
        <ul role="list">
          <li v-for="fila in filas" :key="fila.etiqueta">
            <div class="desglose-fila">
              <span>{{ fila.etiqueta }}</span>
              <span class="desglose-valor">
                {{ formatearCantidad(fila.valor) }} {{ unidad }} ·
                {{ formatearCantidad(fila.porcentaje, 0) }} %
              </span>
            </div>
            <div class="barra" aria-hidden="true">
              <span :style="{ width: `${fila.porcentaje}%` }" />
            </div>
          </li>
        </ul>
      </div>
    </section>

    <section v-if="$slots.calculo" class="calculo">
      <h3>Cómo se calcula</h3>
      <div class="calculo-cuerpo">
        <slot name="calculo" />
      </div>
      <p class="field-hint">
        Factor vigente: {{ factor.valor }} {{ factor.unidad }} · {{ factor.fuente }}
      </p>
    </section>
  </aside>
</template>

<style scoped>
.resumen {
  position: sticky;
  top: var(--space-6);
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.resumen-titulo {
  margin-bottom: var(--space-3);
  font-size: var(--text-md);
}

.cifra {
  font-family: var(--font-heading);
  font-size: 2rem;
  font-weight: 700;
  line-height: 1.15;
  color: var(--color-primary-dark);
}

.cifra span {
  font-family: var(--font-sans);
  font-size: var(--text-sm);
  font-weight: 500;
  color: var(--color-text-muted);
}

.datos {
  display: grid;
  gap: var(--space-2);
  margin: var(--space-4) 0 var(--space-3);
  font-size: var(--text-sm);
}

.datos div {
  display: flex;
  justify-content: space-between;
  gap: var(--space-3);
}

.datos dt {
  color: var(--color-text-muted);
}

.datos dd {
  font-weight: 600;
  text-align: right;
}

.desglose {
  margin-top: var(--space-4);
  padding-top: var(--space-4);
  border-top: 1px solid var(--color-border);
}

.desglose ul {
  display: grid;
  gap: 10px;
  margin-top: var(--space-2);
}

.desglose-fila {
  display: flex;
  justify-content: space-between;
  gap: var(--space-2);
  font-size: var(--text-xs);
}

.desglose-valor {
  flex-shrink: 0;
  font-weight: 600;
}

.barra {
  height: 6px;
  margin-top: var(--space-1);
  overflow: hidden;
  border-radius: var(--radius-full);
  background: var(--color-neutral-bg);
}

.barra span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--color-primary);
}

.calculo {
  padding: var(--space-4) var(--space-5);
  border-radius: var(--radius-lg);
  background: var(--color-primary-soft);
  font-size: var(--text-sm);
}

.calculo h3 {
  margin-bottom: var(--space-2);
  font-size: var(--text-sm);
}

.calculo .field-hint {
  margin-top: var(--space-2);
}
</style>
