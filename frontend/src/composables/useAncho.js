import { onBeforeUnmount, onMounted, ref } from 'vue'

/**
 * Ancho en px de un elemento, actualizado cuando cambia (las gráficas SVG se dibujan en px
 * reales para que el texto no se encoja).
 *
 *   const contenedor = ref(null)
 *   const ancho = useAncho(contenedor, 480)
 */
export function useAncho(elemento, inicial = 480) {
  const ancho = ref(inicial)
  let observador = null

  onMounted(() => {
    if (!elemento.value) return
    ancho.value = elemento.value.clientWidth || inicial
    if (typeof ResizeObserver === 'undefined') return
    observador = new ResizeObserver(([entrada]) => {
      ancho.value = Math.max(240, Math.floor(entrada.contentRect.width))
    })
    observador.observe(elemento.value)
  })
  onBeforeUnmount(() => observador?.disconnect())

  return ancho
}
