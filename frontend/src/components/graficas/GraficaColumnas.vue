<script setup>
/**
 * Columnas apiladas o agrupadas en SVG (sin librerías).
 *
 *   <GraficaColumnas
 *     titulo="Electricidad"
 *     unidad="kWh"
 *     :etiquetas="['Agosto 2026', 'Septiembre 2026']"        ← en el tooltip y la tabla
 *     :etiquetas-eje="['Ago 2026', 'Sep 2026']"              ← opcional, más cortas
 *     :series="[{ nombre: 'Medido', color: 'var(--serie-1)', valores: [0, 25000] }]"
 *     apilada
 *   />
 *
 * Marcas delgadas (máx. 24 px) con la punta redondeada y la base cuadrada, 2 px de separación
 * entre segmentos, cuadrícula tenue y solo la última columna con su valor. Cada columna se puede
 * enfocar con el teclado o señalar con el puntero para ver el detalle.
 */
import { computed, ref } from 'vue'

import TooltipGrafica from '@/components/graficas/TooltipGrafica.vue'
import { useAncho } from '@/composables/useAncho'
import { formatearCantidad, formatearCompacto } from '@/utils/format'
import { columnaRedondeada, escalaNice } from '@/utils/graficas'

const props = defineProps({
  titulo: { type: String, required: true },
  unidad: { type: String, default: '' },
  etiquetas: { type: Array, required: true },
  etiquetasEje: { type: Array, default: null },
  series: { type: Array, required: true }, // [{ nombre, color, valores: [] }]
  apilada: { type: Boolean, default: false },
  alto: { type: Number, default: 170 },
  decimales: { type: Number, default: 1 },
})

const MARGEN = { arriba: 22, derecha: 8, abajo: 26, izquierda: 52 }
const GROSOR_MAX = 24
const SEPARACION = 2

const contenedor = ref(null)
const ancho = useAncho(contenedor)
const activo = ref(null)

const n = computed(() => props.etiquetas.length)
const anchoPlot = computed(() => Math.max(80, ancho.value - MARGEN.izquierda - MARGEN.derecha))
const banda = computed(() => anchoPlot.value / Math.max(1, n.value))

const totales = computed(() =>
  props.etiquetas.map((_, i) => props.series.reduce((s, serie) => s + (serie.valores[i] || 0), 0)),
)

const escala = computed(() => {
  const maximo = props.apilada
    ? Math.max(0, ...totales.value)
    : Math.max(0, ...props.series.flatMap((s) => s.valores.map((v) => v || 0)))
  return escalaNice(maximo)
})

const y = (valor) => MARGEN.arriba + props.alto - (valor / escala.value.maximo) * props.alto
const altoTotal = computed(() => MARGEN.arriba + props.alto + MARGEN.abajo)

// Grosor: en apiladas una columna por banda; en agrupadas, k columnas con 2 px entre ellas
const grosor = computed(() => {
  const k = props.apilada ? 1 : Math.max(1, props.series.length)
  const disponible = (banda.value * 0.7 - SEPARACION * (k - 1)) / k
  return Math.max(4, Math.min(GROSOR_MAX, disponible))
})

const marcas = computed(() => {
  const resultado = []
  props.etiquetas.forEach((_, i) => {
    const centro = MARGEN.izquierda + banda.value * (i + 0.5)
    if (props.apilada) {
      let acumulado = 0
      const visibles = props.series
        .map((serie, s) => ({ serie, s, valor: serie.valores[i] || 0 }))
        .filter((m) => m.valor > 0)
      visibles.forEach((m, posicion) => {
        const base = y(acumulado)
        acumulado += m.valor
        const tope = y(acumulado)
        const esUltimo = posicion === visibles.length - 1
        // 2 px de superficie entre segmentos: el de arriba empieza un poco más alto
        const separar = posicion > 0 ? SEPARACION : 0
        const alto = Math.max(0, base - tope - separar)
        const x = centro - grosor.value / 2
        resultado.push({
          clave: `${i}-${m.s}`,
          indice: i,
          color: m.serie.color,
          d: esUltimo
            ? columnaRedondeada(x, tope, grosor.value, alto)
            : `M${x},${tope} h${grosor.value} v${alto} h${-grosor.value} Z`,
        })
      })
    } else {
      const k = props.series.length
      const anchoGrupo = k * grosor.value + (k - 1) * SEPARACION
      props.series.forEach((serie, s) => {
        const valor = serie.valores[i] || 0
        if (valor <= 0) return
        const x = centro - anchoGrupo / 2 + s * (grosor.value + SEPARACION)
        const tope = y(valor)
        resultado.push({
          clave: `${i}-${s}`,
          indice: i,
          color: serie.color,
          d: columnaRedondeada(x, tope, grosor.value, y(0) - tope),
        })
      })
    }
  })
  return resultado
})

// Etiquetas del eje X: si no caben todas, se muestran salteadas (siempre la última)
const textosEje = computed(() => props.etiquetasEje ?? props.etiquetas)
const salto = computed(() => {
  const largo = Math.max(1, ...textosEje.value.map((t) => String(t).length))
  return Math.max(1, Math.ceil((largo * 6.2 + 6) / banda.value))
})
const mostrarEtiqueta = (i) => i === n.value - 1 || (n.value - 1 - i) % salto.value === 0

// Solo la última columna lleva su valor (el resto, en el tooltip y la tabla)
const valorUltima = computed(() => {
  const i = n.value - 1
  if (i < 0) return null
  const valor = props.apilada
    ? totales.value[i]
    : props.series.length === 1
      ? props.series[0].valores[i]
      : null
  if (!(valor > 0)) return null
  return {
    x: MARGEN.izquierda + banda.value * (i + 0.5),
    y: y(valor) - 6,
    texto: formatearCompacto(valor),
  }
})

const formato = (valor) =>
  `${formatearCantidad(valor || 0, props.decimales)} ${props.unidad}`.trim()

function descripcion(i) {
  const partes = props.series.map((s) => `${s.nombre}: ${formato(s.valores[i])}`)
  if (props.apilada && props.series.length > 1) partes.push(`Total: ${formato(totales.value[i])}`)
  return `${props.etiquetas[i]}. ${partes.join(', ')}`
}

const tooltip = computed(() => {
  const i = activo.value
  if (i === null) return null
  const filas = props.series.map((s) => ({
    nombre: s.nombre,
    valor: formato(s.valores[i]),
    color: s.color,
  }))
  if (props.apilada && props.series.length > 1) {
    filas.push({ nombre: 'Total', valor: formato(totales.value[i]) })
  }
  const x = MARGEN.izquierda + banda.value * (i + 0.5)
  return {
    x,
    y: MARGEN.arriba + props.alto / 2,
    titulo: props.etiquetas[i],
    filas,
    izquierda: x > ancho.value / 2,
  }
})
</script>

<template>
  <div ref="contenedor" class="grafica" @pointerleave="activo = null">
    <svg
      :width="ancho"
      :height="altoTotal"
      :viewBox="`0 0 ${ancho} ${altoTotal}`"
      role="group"
      :aria-label="`${titulo}${unidad ? ` (${unidad})` : ''}`"
    >
      <!-- Cuadrícula y eje Y -->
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
      </g>

      <!-- Columnas -->
      <g aria-hidden="true">
        <path
          v-for="m in marcas"
          :key="m.clave"
          :d="m.d"
          :fill="m.color"
          :opacity="activo === null || activo === m.indice ? 1 : 0.45"
        />
      </g>

      <text
        v-if="valorUltima"
        :x="valorUltima.x"
        :y="valorUltima.y"
        class="valor"
        text-anchor="middle"
        aria-hidden="true"
      >
        {{ valorUltima.texto }}
      </text>

      <!-- Eje X -->
      <g aria-hidden="true">
        <template v-for="(texto, i) in textosEje" :key="i">
          <text
            v-if="mostrarEtiqueta(i)"
            :x="MARGEN.izquierda + banda * (i + 0.5)"
            :y="MARGEN.arriba + alto + 18"
            class="eje"
            text-anchor="middle"
          >
            {{ texto }}
          </text>
        </template>
      </g>

      <!-- Zonas de puntero y teclado (más grandes que la marca) -->
      <rect
        v-for="(etiqueta, i) in etiquetas"
        :key="`zona-${i}`"
        :x="MARGEN.izquierda + banda * i"
        :y="MARGEN.arriba"
        :width="banda"
        :height="alto"
        fill="transparent"
        tabindex="0"
        role="img"
        class="zona"
        :aria-label="descripcion(i)"
        @pointerenter="activo = i"
        @focus="activo = i"
        @blur="activo = null"
      />
    </svg>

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

.zona {
  cursor: default;
  outline: none;
}

.zona:focus-visible {
  stroke: var(--color-primary);
  stroke-width: 2;
}
</style>
