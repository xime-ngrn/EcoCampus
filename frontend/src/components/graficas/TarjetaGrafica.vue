<script setup>
/**
 * Tarjeta de una gráfica con su vista de tabla (la alternativa accesible y con los valores exactos).
 *
 *   <TarjetaGrafica titulo="Huella por fuente" subtitulo="kg CO₂e del periodo">
 *     <template #leyenda><LeyendaGrafica … /></template>
 *     <BarrasHorizontales … />
 *     <template #tabla><table class="table">…</table></template>
 *   </TarjetaGrafica>
 */
import { ref, useId } from 'vue'
import { ChartColumn, Table } from '@lucide/vue'

defineProps({
  titulo: { type: String, required: true },
  subtitulo: { type: String, default: '' },
})

const verTabla = ref(false)
const id = useId()
</script>

<template>
  <section class="card card-body tarjeta" :aria-labelledby="`${id}-titulo`">
    <header class="encabezado">
      <div>
        <h2 :id="`${id}-titulo`" class="titulo">{{ titulo }}</h2>
        <p v-if="subtitulo" class="text-muted subtitulo">{{ subtitulo }}</p>
      </div>
      <div class="acciones">
        <slot name="acciones" />
        <button
          v-if="$slots.tabla"
          type="button"
          class="btn btn-secondary btn-sm"
          :aria-pressed="verTabla"
          @click="verTabla = !verTabla"
        >
          <component :is="verTabla ? ChartColumn : Table" :size="14" aria-hidden="true" />
          {{ verTabla ? 'Ver gráfica' : 'Ver tabla' }}
        </button>
      </div>
    </header>

    <div v-if="$slots.leyenda && !verTabla" class="leyenda">
      <slot name="leyenda" />
    </div>

    <div v-if="verTabla" class="table-wrapper">
      <slot name="tabla" />
    </div>
    <slot v-else />
  </section>
</template>

<style scoped>
.tarjeta {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  min-width: 0;
}

.encabezado {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
}

.titulo {
  font-size: var(--text-md);
}

.subtitulo {
  margin-top: 2px;
  font-size: var(--text-sm);
}

.acciones {
  display: flex;
  gap: var(--space-2);
  align-items: center;
}
</style>
