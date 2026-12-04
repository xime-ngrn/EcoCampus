/** Factores y recursos de prueba (solo con VITE_USE_MOCKS=true). Misma forma que la API (RF6). */
// prettier-ignore
export const RECURSOS_MOCK = [
  { id: 1, nombre: 'ELECTRICIDAD', categoriaCircular: null, unidadMedida: 'kWh', rangoMin: 100, rangoMax: 80000 },
  { id: 2, nombre: 'AGUA', categoriaCircular: null, unidadMedida: 'm3', rangoMin: 10, rangoMax: 5000 },
  { id: 3, nombre: 'PAPEL', categoriaCircular: 'APROVECHABLE', unidadMedida: 'kg', rangoMin: 1, rangoMax: 2000 },
  { id: 4, nombre: 'RESIDUO', categoriaCircular: 'VALORIZABLE_Y_NO_VALORIZABLE', unidadMedida: 'kg', rangoMin: 1, rangoMax: 10000 },
]

// prettier-ignore
export const FACTORES_MOCK = [
  { id: 1, recursoId: 1, recurso: 'ELECTRICIDAD', unidadMedida: 'kWh', valor: 0.444, unidad: 'kg CO2e/kWh', alcance: 'ALCANCE_2', fuente: 'CRE, SEN 2024 / SEMARNAT COA 2026', vigenteDesde: '2026-03-01', vigenteHasta: null, esVigente: true, parametrosProxy: { potencia_pc_w: 200, potencia_proyector_w: 300 } },
  { id: 2, recursoId: 2, recurso: 'AGUA', unidadMedida: 'm3', valor: 0.344, unidad: 'kg CO2e/m3', alcance: 'ALCANCE_3', fuente: 'CONAGUA / IMTA', vigenteDesde: '2026-01-01', vigenteHasta: null, esVigente: true, parametrosProxy: { dotacion_litros_alumno_dia: 50 } },
  { id: 3, recursoId: 3, recurso: 'PAPEL', unidadMedida: 'kg', valor: 0.919, unidad: 'kg CO2e/kg', alcance: 'ALCANCE_3', fuente: 'GHG Protocol Scope 3 - Papel bond virgen', vigenteDesde: '2026-01-01', vigenteHasta: null, esVigente: true, parametrosProxy: { kg_por_resma_carta: 2.26 } },
  { id: 5, recursoId: 4, recurso: 'RESIDUO', unidadMedida: 'kg', valor: 0.587, unidad: 'kg CO2e/kg', alcance: 'ALCANCE_3', fuente: 'SEMARNAT / Relleno sanitario', vigenteDesde: '2026-01-01', vigenteHasta: null, esVigente: true, parametrosProxy: null },
  { id: 4, recursoId: 4, recurso: 'RESIDUO', unidadMedida: 'kg', valor: 0.61, unidad: 'kg CO2e/kg', alcance: 'ALCANCE_3', fuente: 'SEMARNAT 2025', vigenteDesde: '2025-01-01', vigenteHasta: '2025-12-31', esVigente: false, parametrosProxy: null },
]
