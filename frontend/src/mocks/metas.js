/** Metas de prueba (solo con VITE_USE_MOCKS=true). Misma forma que responde GET /api/metas. */
// prettier-ignore
export const METAS_MOCK = [
  {
    id: 4, rubro: 'electricidad', unidad: 'kWh', area: null, porcentajeReduccion: 10,
    periodoBase: { id: 2, nombre: 'Feb-Jun 2026' }, periodoObjetivo: { id: 4, nombre: 'Ago-Dic 2026' },
    valorBase: 152300, valorObjetivo: 137070, valorActual: 141640, porcentajeAvance: 69.99, semaforo: 'amarillo',
    sinDatos: false, periodoObjetivoAbierto: true, estado: 'activa',
    directivo: { id: 3, nombre: 'Dra. Patricia Vega' },
  },
  {
    id: 3, rubro: 'agua', unidad: 'm3', area: { id: 4, nombre: 'Biblioteca' }, porcentajeReduccion: 15,
    periodoBase: { id: 2, nombre: 'Feb-Jun 2026' }, periodoObjetivo: { id: 4, nombre: 'Ago-Dic 2026' },
    valorBase: 824, valorObjetivo: 700.4, valorActual: 690, porcentajeAvance: 108.41, semaforo: 'verde',
    sinDatos: false, periodoObjetivoAbierto: true, estado: 'activa',
    directivo: { id: 3, nombre: 'Dra. Patricia Vega' },
  },
  {
    id: 2, rubro: 'residuos', unidad: 'kg', area: null, porcentajeReduccion: 20,
    periodoBase: { id: 2, nombre: 'Feb-Jun 2026' }, periodoObjetivo: { id: 4, nombre: 'Ago-Dic 2026' },
    valorBase: 2210, valorObjetivo: 1768, valorActual: 2150, porcentajeAvance: 13.57, semaforo: 'rojo',
    sinDatos: false, periodoObjetivoAbierto: true, estado: 'activa',
    directivo: { id: 3, nombre: 'Dra. Patricia Vega' },
  },
  {
    id: 1, rubro: 'papel', unidad: 'kg', area: null, porcentajeReduccion: 5,
    periodoBase: { id: 2, nombre: 'Feb-Jun 2026' }, periodoObjetivo: { id: 4, nombre: 'Ago-Dic 2026' },
    valorBase: 380.5, valorObjetivo: 361.48, valorActual: 0, porcentajeAvance: 0, semaforo: 'rojo',
    sinDatos: true, periodoObjetivoAbierto: true, estado: 'activa',
    directivo: { id: 3, nombre: 'Dra. Patricia Vega' },
  },
]

/** Consumo de prueba de cada rubro en cualquier periodo base (para la vista previa). */
export const CONSUMO_BASE_MOCK = { electricidad: 152300, agua: 4120, papel: 380.5, residuos: 2210 }
