/**
 * Historial de registros de prueba (solo con VITE_USE_MOCKS=true).
 * Misma forma que cada elemento de `items` en GET /api/historial.
 */
import { PERIODOS_MOCK } from '@/mocks/periodos'

const RECURSOS = [
  { tipo: 'electricidad', recurso: 'Electricidad', unidad: 'kWh', base: 38000 },
  { tipo: 'agua', recurso: 'Agua potable', unidad: 'm³', base: 380 },
  { tipo: 'papel', recurso: 'Papel', unidad: 'kg', base: 52.5 },
  { tipo: 'residuos', recurso: 'Residuos inorgánicos', unidad: 'kg', base: 430 },
]
const CAPTURISTAS = [
  { id: 2, nombre: 'Luis Ramírez Ortega' },
  { id: 4, nombre: 'Mariana Cruz' },
  { id: 5, nombre: 'Jorge Salinas' },
]

function generar() {
  const filas = []
  let id = 1
  // Un registro por recurso en cada periodo; el periodo abierto tiene 3 capturas por recurso
  PERIODOS_MOCK.slice()
    .reverse()
    .forEach((periodo) => {
      const capturas = periodo.estado === 'abierto' ? 3 : 1
      for (let n = 0; n < capturas; n++) {
        RECURSOS.forEach((r, i) => {
          const estimado = (id + i) % 3 === 0
          // Siempre dentro del periodo: unos días después de que inicia
          const fecha = new Date(`${periodo.fechaInicio}T00:00:00Z`)
          fecha.setUTCDate(fecha.getUTCDate() + 5 + n * 7 + i)
          filas.push({
            id,
            folio: `R-${String(id).padStart(4, '0')}`,
            tipo: r.tipo,
            recurso: r.recurso,
            periodo: { id: periodo.id, nombre: periodo.nombre },
            tipoIngreso: estimado ? 'estimado' : 'medido',
            cantidad: Math.round(r.base * (0.9 + ((id * 7) % 20) / 100) * 100) / 100,
            unidad: r.unidad,
            estado: 'vigente',
            capturista: CAPTURISTAS[id % CAPTURISTAS.length],
            fechaRegistro: `${fecha.toISOString().slice(0, 10)}T${10 + (id % 8)}:15:00`,
          })
          id++
        })
      }
    })
  // Más reciente primero, como responde el backend
  return filas.sort((a, b) => b.fechaRegistro.localeCompare(a.fechaRegistro) || b.id - a.id)
}

export const HISTORIAL_MOCK = generar()
