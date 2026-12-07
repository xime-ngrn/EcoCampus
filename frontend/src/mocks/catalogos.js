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

// RF10: los orgánicos son los únicos que pueden ir a composta
const DESTINOS_RESIDUOS = ['REUTILIZACION', 'RECICLAJE', 'COMPOSTA', 'DISPOSICION_FINAL']
const SIN_COMPOSTA = DESTINOS_RESIDUOS.filter((d) => d !== 'COMPOSTA')

/** Misma forma que responde GET /api/catalogos/residuos (RF10). Rangos como seed.py. */
// prettier-ignore
export const CATALOGO_RESIDUOS_MOCK = {
  areas: AREAS_MOCK,
  categorias: [
    { clave: 'organicos', id: 5, nombre: 'Orgánicos', clasificacion: 'APROVECHABLE', rango: { min: 1, max: 10000 }, requiereManifiesto: false, destinos: DESTINOS_RESIDUOS },
    { clave: 'inorganicos_reciclables', id: 6, nombre: 'Inorgánicos reciclables', clasificacion: 'APROVECHABLE', rango: { min: 1, max: 10000 }, requiereManifiesto: false, destinos: SIN_COMPOSTA },
    { clave: 'inorganicos_no_reciclables', id: 7, nombre: 'Inorgánicos no reciclables', clasificacion: 'NO_APROVECHABLE', rango: { min: 1, max: 10000 }, requiereManifiesto: false, destinos: SIN_COMPOSTA },
    { clave: 'manejo_especial', id: 8, nombre: 'Manejo especial', clasificacion: 'MANEJO_ESPECIAL', rango: { min: 0.1, max: 2000 }, requiereManifiesto: true, destinos: SIN_COMPOSTA },
    { clave: 'peligrosos', id: 9, nombre: 'Peligrosos', clasificacion: 'PELIGROSO', rango: { min: 0.1, max: 500 }, requiereManifiesto: true, destinos: SIN_COMPOSTA },
  ],
  destinos: [
    { clave: 'REUTILIZACION', nombre: 'Reutilización', valorizado: true },
    { clave: 'RECICLAJE', nombre: 'Reciclaje', valorizado: true },
    { clave: 'COMPOSTA', nombre: 'Composta', valorizado: true },
    { clave: 'DISPOSICION_FINAL', nombre: 'Disposición final', valorizado: false },
  ],
}
