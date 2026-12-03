export const CATALOGO_ELECTRICIDAD_MOCK = {
  medidores: [
    { id: 1, nombre: 'CFE · Campus', rangoKwh: { min: 15000, max: 40000 } },
    { id: 2, nombre: 'CFE · Edificio de laboratorios', rangoKwh: { min: 2000, max: 9000 } },
  ],
  areas: [
    { id: 11, nombre: 'Laboratorios', rangoKwh: { min: 500, max: 6000 } },
    { id: 12, nombre: 'Centro de cómputo', rangoKwh: { min: 500, max: 5000 } },
    { id: 13, nombre: 'Aulas', rangoKwh: { min: 300, max: 4000 } },
    { id: 14, nombre: 'Oficinas administrativas', rangoKwh: { min: 200, max: 3000 } },
  ],
  factor: {
    valor: 0.444,
    unidad: 'kg CO₂e/kWh',
    fuente: 'CRE, SEN 2024',
    vigenteDesde: '2026-03-01',
  },
}
