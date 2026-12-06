/** Catálogos de prueba (solo con VITE_USE_MOCKS=true). Las áreas son las de seed.py. */
// prettier-ignore
export const AREAS_MOCK = [
  { id: 4, nombre: 'Biblioteca', tipoEspacio: 'Servicios Educativos' },
  { id: 7, nombre: 'Cafetería', tipoEspacio: 'Servicios' },
  { id: 1, nombre: 'CFE - Campus', tipoEspacio: 'Campus General' },
  { id: 5, nombre: 'Control escolar', tipoEspacio: 'Administrativo' },
  { id: 3, nombre: 'Laboratorios de Cómputo', tipoEspacio: 'Laboratorio' },
  { id: 2, nombre: 'M-01 - Edificio principal', tipoEspacio: 'Edificio Académico' },
  { id: 6, nombre: 'Patio norte', tipoEspacio: 'Almacén Temporal / Acopio' },
]

/** Misma forma que responde GET /api/catalogos/electricidad */
export const CATALOGO_ELECTRICIDAD_MOCK = {
  areas: AREAS_MOCK,
  rangoKwh: { min: 100, max: 80000 },
  factor: {
    id: 1,
    valor: 0.444,
    unidad: 'kg CO2e/kWh',
    fuente: 'CRE, SEN 2024 / SEMARNAT COA 2026',
    vigenteDesde: '2026-03-01',
  },
}

/** Misma forma que responde GET /api/catalogos/papel */
export const CATALOGO_PAPEL_MOCK = {
  areas: AREAS_MOCK,
  rangoKg: { min: 1, max: 2000 },
  factor: {
    id: 3,
    valor: 0.919,
    unidad: 'kg CO2e/kg',
    fuente: 'GHG Protocol Scope 3 - Papel bond virgen',
    vigenteDesde: '2026-01-01',
  },
  kgPorResma: 2.26,
}
