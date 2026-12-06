/** Periodos de prueba (solo con VITE_USE_MOCKS=true). Misma forma que responde GET /api/periodos. */
// prettier-ignore
export const PERIODOS_MOCK = [
  { id: 4, nombre: 'Ago-Dic 2026', tipo: 'semestral', fechaInicio: '2026-08-31', fechaFin: '2026-12-18', estado: 'abierto', poblacionAlumnos: 3010, poblacionDocentes: 190, poblacionPaae: 95, poblacionTotal: 3295, diasHabiles: 80 },
  { id: 3, nombre: 'Verano 2026', tipo: 'trimestral', fechaInicio: '2026-06-15', fechaFin: '2026-08-14', estado: 'cerrado', poblacionAlumnos: 450, poblacionDocentes: 60, poblacionPaae: 70, poblacionTotal: 580, diasHabiles: 42 },
  { id: 2, nombre: 'Feb-Jun 2026', tipo: 'semestral', fechaInicio: '2026-02-02', fechaFin: '2026-06-12', estado: 'cerrado', poblacionAlumnos: 2900, poblacionDocentes: 185, poblacionPaae: 92, poblacionTotal: 3177, diasHabiles: 88 },
  { id: 1, nombre: 'Ago-Dic 2025', tipo: 'semestral', fechaInicio: '2025-08-04', fechaFin: '2025-12-12', estado: 'cerrado', poblacionAlumnos: 2800, poblacionDocentes: 180, poblacionPaae: 90, poblacionTotal: 3070, diasHabiles: 85 },
]
