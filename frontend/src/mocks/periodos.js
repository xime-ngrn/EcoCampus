import { mesRelativo } from '@/utils/format'

const cierre = new Date()
cierre.setDate(cierre.getDate() + 5)

export const PERIODOS_ABIERTOS_MOCK = [
  {
    id: 1,
    mes: mesRelativo(-1),
    cierre: aFechaISO(cierre),
    tipos: ['agua', 'electricidad', 'papel', 'residuos'],
  },
]

function aFechaISO(fecha) {
  const mm = String(fecha.getMonth() + 1).padStart(2, '0')
  const dd = String(fecha.getDate()).padStart(2, '0')
  return `${fecha.getFullYear()}-${mm}-${dd}`
}
