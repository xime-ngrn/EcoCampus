import { computed, ref } from 'vue'

import { obtenerTendencias } from '@/services/analiticaService'
import { listarAreas } from '@/services/catalogosService'
import { listarPeriodos } from '@/services/periodosService'

/**
 * Periodos y áreas para los filtros de las pantallas de analítica.
 *
 *   const { periodos, areas, cargar, ventana, periodoConDatos } = useCatalogosAnalitica()
 *
 * `periodos` va en orden cronológico; `iniciados` excluye los que empiezan después de hoy.
 */
export function useCatalogosAnalitica() {
  const periodos = ref([])
  const areas = ref([])
  const cargando = ref(false)
  const error = ref('')

  const hoy = new Date().toLocaleDateString('en-CA') // AAAA-MM-DD en hora local
  const iniciados = computed(() => periodos.value.filter((p) => p.fechaInicio <= hoy))
  /** Del más reciente al más antiguo (para los <select>). */
  const recientesPrimero = computed(() => [...periodos.value].reverse())

  async function cargar({ conAreas = true } = {}) {
    cargando.value = true
    error.value = ''
    try {
      const [lista, listaAreas] = await Promise.all([
        listarPeriodos(),
        conAreas ? listarAreas() : Promise.resolve([]),
      ])
      periodos.value = [...lista].sort((a, b) => a.fechaInicio.localeCompare(b.fechaInicio))
      areas.value = listaAreas
    } catch (e) {
      error.value = e.message
    } finally {
      cargando.value = false
    }
  }

  /** Ids de hasta `n` periodos (cronológicos) que terminan en `idFin`. */
  function ventana(idFin, n = 6) {
    const i = periodos.value.findIndex((p) => p.id === Number(idFin))
    if (i < 0) return []
    return periodos.value.slice(Math.max(0, i - n + 1), i + 1).map((p) => p.id)
  }

  /**
   * El periodo más reciente (ya iniciado) que tiene registros, para abrir las pantallas con datos.
   * Si ninguno de los últimos `n` tiene, el más reciente.
   */
  async function periodoConDatos(n = 6) {
    const candidatos = (iniciados.value.length ? iniciados.value : periodos.value).slice(-n)
    if (!candidatos.length) return ''
    try {
      const { periodos: serie } = await obtenerTendencias({
        periodos: candidatos.map((p) => p.id).join(','),
      })
      const conDatos = serie.filter((s) => s.registros > 0).at(-1)
      return conDatos?.periodo.id ?? candidatos.at(-1).id
    } catch {
      return candidatos.at(-1).id
    }
  }

  return {
    periodos,
    areas,
    cargando,
    error,
    iniciados,
    recientesPrimero,
    cargar,
    ventana,
    periodoConDatos,
  }
}
