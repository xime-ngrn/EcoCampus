<script setup>
/**
 * Línea de una sola serie con área tenue (SVG, sin librerías). La usa la evolución de la huella.
 *
 *   <GraficaLinea titulo="Huella por periodo" unidad="kg CO₂e"
 *     :etiquetas="nombres" :etiquetas-eje="cortos" :valores="[0, 120, 11110]" />
 *
 * Línea de 2 px, puntos de 8 px con anillo blanco, el último valor rotulado y una guía vertical
 * que sigue al puntero (o a las flechas del teclado) con el detalle del periodo.
 */
import { computed, ref } from 'vue'

import TooltipGrafica from '@/components/graficas/TooltipGrafica.vue'
import { useAncho } from '@/composables/useAncho'
import { formatearCantidad, formatearCompacto } from '@/utils/format'
import { escalaNice } from '@/utils/graficas'

const props = defineProps({
  titulo: { type: String, required: true },
  unidad: { type: String, default: '' },
  etiquetas: { type: Array, required: true },
  etiquetasEje: { type: Array, default: null },
  valores: { type: Array, required: true },
  color: { type: String, default: 'var(--serie-1)' },
  alto: { type: Number, default: 180 },
  decimales: { type: Number, default: 1 },
})

const MARGEN = { arriba: 22, derecha: 24, abajo: 26, izquierda: 52 }

const contenedor = ref(null)
const ancho = useAncho(contenedor)
const activo = ref(null)

const n = computed(() => props.valores.length)
const anchoPlot = computed(() => Math.max(80, ancho.value - MARGEN.izquierda - MARGEN.derecha))
const escala = computed(() => escalaNice(Math.max(0, ...props.valores.map((v) => v || 0))))
const altoTotal = computed(() => MARGEN.arriba + props.alto + MARGEN.abajo)

const x = (i) =>
  n.value <= 1
    ? MARGEN.izquierda + anchoPlot.value / 2
    : MARGEN.izquierda + (anchoPlot.value * i) / (n.value - 1)
const y = (valor) => MARGEN.arriba + props.alto - ((valor || 0) / escala.value.maximo) * props.alto

const puntos = computed(() => props.valores.map((v, i) => ({ x: x(i), y: y(v) })))
const linea = computed(() => puntos.value.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join(' '))
const area = computed(() => {
  if (!puntos.value.length) return ''
  const base = y(0)
  const primero = puntos.value[0]
  const ultimo = puntos.value.at(-1)
  return `${linea.value} L${ultimo.x},${base} L${primero.x},${base} Z`
})

const textosEje = computed(() => props.etiquetasEje ?? props.etiquetas)
const salto = computed(() => {
  const largo = Math.max(1, ...textosEje.value.map((t) => String(t).length))
  const espacio = n.value > 1 ? anchoPlot.value / (n.value - 1) : anchoPlot.value
  return Math.max(1, Math.ceil((largo * 6.2 + 6) / espacio))
})
const mostrarEtiqueta = (i) => i === n.value - 1 || (n.value - 1 - i) % salto.value === 0
// La primera y la última etiqueta se alinean hacia dentro para no salirse de la tarjeta
const anclaEtiqueta = (i) =>
  n.value < 2 ? 'middle' : i === 0 ? 'start' : i === n.value - 1 ? 'end' : 'middle'

const formato = (valor) =>
  `${formatearCantidad(valor || 0, props.decimales)} ${props.unidad}`.trim()

const ultimo = computed(() => {
  if (!n.value) return null
  const p = puntos.value.at(-1)
  return { x: p.x, y: p.y - 10, texto: formatearCompacto(props.valores.at(-1) || 0) }
})

function alMover(evento) {
  if (!n.value) return
  const caja = evento.currentTarget.getBoundingClientRect()
  const px = evento.clientX - caja.left
  let cercano = 0
  puntos.value.forEach((p, i) => {
    if (Math.abs(p.x - px) < Math.abs(puntos.value[cercano].x - px)) cercano = i
  })
  activo.value = cercano
}

function alTeclear(evento) {
  if (!n.value) return
  if (evento.key === 'ArrowRight') activo.value = Math.min(n.value - 1, (activo.value ?? -1) + 1)
  else if (evento.key === 'ArrowLeft') activo.value = Math.max(0, (activo.value ?? n.value) - 1)
  else return
  evento.preventDefault()
}

const tooltip = computed(() => {
  const i = activo.value
  if (i === null) return null
  return {
    x: puntos.value[i].x,
    y: puntos.value[i].y,
    titulo: props.etiquetas[i],
    filas: [{ nombre: props.titulo, valor: formato(props.valores[i]), color: props.color }],
    izquierda: puntos.value[i].x > ancho.value / 2,
  }
})

const descripcionActiva = computed(() =>
  activo.value === null
    ? ''
    : `${props.etiquetas[activo.value]}: ${formato(props.valores[activo.value])}`,
)
</script>

<template>
  <div ref="contenedor" class="grafica">
    <svg
      :width="ancho"
      :height="altoTotal"
      :viewBox="`0 0 ${ancho} ${altoTotal}`"
      tabindex="0"
      role="img"
      :aria-label="`${titulo}. Usa las flechas izquierda y derecha para recorrer los periodos.`"
      @pointermove="alMover"
      @pointerleave="activo = null"
      @keydown="alTeclear"
      @blur="activo = null"
    >
      <g aria-hidden="true">
        <g v-for="marca in escala.marcas" :key="marca">
          <line
            :x1="MARGEN.izquierda"
            :x2="ancho - MARGEN.derecha"
            :y1="y(marca)"
            :y2="y(marca)"
            :stroke="marca === 0 ? 'var(--grafica-eje)' : 'var(--grafica-grid)'"
            stroke-width="1"
            shape-rendering="crispEdges"
          />
          <text
            :x="MARGEN.izquierda - 8"
            :y="y(marca)"
            class="eje"
            text-anchor="end"
            dominant-baseline="middle"
          >
            {{ formatearCompacto(marca) }}
          </text>
        </g>

        <path :d="area" :fill="color" opacity="0.1" />
        <path
          :d="linea"
          fill="none"
          :stroke="color"
          stroke-width="2"
          stroke-linejoin="round"
          stroke-linecap="round"
        />

        <line
          v-if="activo !== null"
          :x1="puntos[activo].x"
          :x2="puntos[activo].x"
          :y1="MARGEN.arriba"
          :y2="MARGEN.arriba + alto"
          stroke="var(--grafica-eje)"
          stroke-width="1"
        />

        <circle
          v-for="(p, i) in puntos"
          :key="i"
          :cx="p.x"
          :cy="p.y"
          :r="activo === i ? 5 : 4"
          :fill="color"
          stroke="var(--color-surface)"
          stroke-width="2"
        />

        <text v-if="ultimo" :x="ultimo.x" :y="ultimo.y" class="valor" text-anchor="end">
          {{ ultimo.texto }}
        </text>

        <template v-for="(texto, i) in textosEje" :key="`x-${i}`">
          <text
            v-if="mostrarEtiqueta(i)"
            :x="x(i)"
            :y="MARGEN.arriba + alto + 18"
            class="eje"
            :text-anchor="anclaEtiqueta(i)"
          >
            {{ texto }}
          </text>
        </template>
      </g>
    </svg>

    <p class="sr-only" aria-live="polite">{{ descripcionActiva }}</p>

    <TooltipGrafica
      v-if="tooltip"
      :x="tooltip.x"
      :y="tooltip.y"
      :titulo="tooltip.titulo"
      :filas="tooltip.filas"
      :hacia-izquierda="tooltip.izquierda"
    />
  </div>
</template>

<style scoped>
.grafica {
  position: relative;
  width: 100%;
}

svg {
  display: block;
  overflow: visible;
  outline: none;
}

svg:focus-visible {
  border-radius: var(--radius-sm);
  box-shadow: var(--focus-ring);
}

.eje {
  fill: var(--color-text-muted);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.valor {
  fill: var(--color-heading);
  font-size: 11px;
  font-weight: 600;
}
</style>
