/** Metas de prueba (solo con VITE_USE_MOCKS=true). Misma forma que responde GET /api/metas. */
// prettier-ignore
export const METAS_MOCK = [
  {
    id: 1, rubro: 'electricidad', unidad: 'kWh', area: null, porcentajeReduccion: 10,
    periodoBase: { id: 2, nombre: 'Feb-Jun 2026' }, periodoObjetivo: { id: 4, nombre: 'Ago-Dic 2026' },
    valorBase: 152300, valorObjetivo: 137070, porcentajeAvance: 0, semaforo: 'rojo', estado: 'activa',
    directivo: { id: 3, nombre: 'Dra. Patricia Vega' },
  },
]

/** Consumo de prueba de cada rubro en cualquier periodo base (para la vista previa). */
export const CONSUMO_BASE_MOCK = { electricidad: 152300, agua: 4120, papel: 380.5, residuos: 2210 }
