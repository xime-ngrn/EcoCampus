/**
 * Analítica de prueba (solo con VITE_USE_MOCKS=true). Reproduce la forma de las respuestas de
 * backend/app/services/indicadores.py, huella.py, recomendaciones.py y reporte_pdf.py con datos
 * fijos por periodo (PERIODOS_MOCK) y área (AREAS_MOCK de catalogos.js, lo que lista el filtro),
 * para ver las pantallas sin backend.
 */
import { AREAS_MOCK } from './catalogos'
import { PERIODOS_MOCK } from './periodos'

export const RUBROS = ['agua', 'electricidad', 'papel', 'residuos']
const UNIDADES = { agua: 'm³', electricidad: 'kWh', papel: 'kg', residuos: 'kg' }
const FACTORES = { agua: 0.376, electricidad: 0.444, papel: 0.919, residuos: 0.58 } // kg CO2e por unidad

// [medido, estimado] de todo el campus por periodo; valorizado = kg de residuos reciclados o composta
// prettier-ignore
const CONSUMOS = {
  1: { agua: [3820, 610], electricidad: [61200, 4800], papel: [410, 290], residuos: [5400, 1300], valorizado: 1420 },
  2: { agua: [3610, 540], electricidad: [58900, 3900], papel: [380, 240], residuos: [5100, 1100], valorizado: 1680 },
  3: { agua: [920, 140], electricidad: [17400, 1200], papel: [60, 45], residuos: [900, 260], valorizado: 330 },
  4: { agua: [3390, 480], electricidad: [55300, 3600], papel: [340, 190], residuos: [4700, 900], valorizado: 1960 },
}
const REGISTROS = { 1: 46, 2: 52, 3: 18, 4: 49 }
// Peso de cada área en los consumos del campus (suman 1)
// prettier-ignore
const PESO_AREA = { 1: 0.08, 2: 0.3, 3: 0.24, 4: 0.12, 5: 0.1, 6: 0.04, 7: 0.12 }

const r = (x, d = 2) => (x === null || x === undefined ? null : Math.round(x * 10 ** d) / 10 ** d)
const div = (a, b) => (b ? a / b : null)

const periodoJson = (p) => ({
  id: p.id,
  nombre: p.nombre,
  tipo: p.tipo,
  fechaInicio: p.fechaInicio,
  fechaFin: p.fechaFin,
  estado: p.estado,
  poblacion: p.poblacionTotal,
  diasHabiles: p.diasHabiles,
})

/** Indicadores de varios periodos juntos (misma forma que indicadores._formatear). */
function indicadores(periodos, idArea, poblacionFija, diasFijos) {
  const peso = idArea ? (PESO_AREA[idArea] ?? 0) : 1
  const totales = {}
  const huella = {}
  let valorizado = 0
  let registros = 0
  for (const rubro of RUBROS) {
    let medido = 0
    let estimado = 0
    for (const p of periodos) {
      const [m, e] = CONSUMOS[p.id]?.[rubro] ?? [0, 0]
      medido += m * peso
      estimado += e * peso
    }
    totales[rubro] = {
      total: r(medido + estimado),
      medido: r(medido),
      estimado: r(estimado),
      unidad: UNIDADES[rubro],
    }
    huella[rubro] = (medido + estimado) * FACTORES[rubro]
  }
  for (const p of periodos) {
    valorizado += (CONSUMOS[p.id]?.valorizado ?? 0) * peso
    registros += Math.round((REGISTROS[p.id] ?? 0) * peso)
  }
  const poblacion =
    poblacionFija ??
    Math.round(periodos.reduce((s, p) => s + p.poblacionTotal, 0) / (periodos.length || 1))
  const diasHabiles = diasFijos ?? periodos.reduce((s, p) => s + p.diasHabiles, 0)
  const huellaTotal = Object.values(huella).reduce((s, v) => s + v, 0)
  const absolutos = Object.fromEntries(RUBROS.map((k) => [k, totales[k].total]))
  absolutos.huella = huellaTotal
  const residuos = totales.residuos.total
  return {
    totales,
    residuos: {
      total: residuos,
      valorizado: r(valorizado),
      porcentajeValorizado: r(div(valorizado * 100, residuos)),
    },
    huella: {
      porFuente: Object.fromEntries(RUBROS.map((k) => [k, r(huella[k])])),
      total: r(huellaTotal),
      unidad: 'kg CO2e',
    },
    porPersona: Object.fromEntries(
      Object.entries(absolutos).map(([k, v]) => [k, r(div(v, poblacion), 4)]),
    ),
    porDiaHabil: Object.fromEntries(
      Object.entries(absolutos).map(([k, v]) => [k, r(div(v, diasHabiles), 4)]),
    ),
    poblacion,
    diasHabiles,
    registros,
  }
}

const cronologico = (lista) => [...lista].sort((a, b) => a.fechaInicio.localeCompare(b.fechaInicio))
const ids = (texto) =>
  String(texto ?? '')
    .split(',')
    .map(Number)
    .filter(Boolean)

/** Periodos pedidos con { periodo }, { periodos: '1,2' } o { desde, hasta } (como _parametros.leer_periodos). */
export function periodosDe(filtros = {}) {
  let lista = ids(filtros.periodos)
  if (filtros.periodo)
    lista = [Number(filtros.periodo), ...lista.filter((i) => i !== Number(filtros.periodo))]
  if (lista.length) return lista.map((id) => PERIODOS_MOCK.find((p) => p.id === id)).filter(Boolean)
  const desde = filtros.desde ? `${filtros.desde}-01` : '0000'
  const hasta = filtros.hasta ? `${filtros.hasta}-31` : '9999'
  return cronologico(PERIODOS_MOCK.filter((p) => p.fechaInicio >= desde && p.fechaInicio <= hasta))
}

export function resumenMock(filtros) {
  const periodos = periodosDe(filtros)
  const area = filtros.area ? Number(filtros.area) : null
  return { periodos: periodos.map(periodoJson), idArea: area, ...indicadores(periodos, area) }
}

export function tendenciasMock(filtros) {
  const periodos = cronologico(periodosDe(filtros))
  const area = filtros.area ? Number(filtros.area) : null
  const serie = periodos.map((p) => ({ periodo: periodoJson(p), ...indicadores([p], area) }))
  const series = Object.fromEntries(
    RUBROS.map((k) => [
      k,
      {
        medido: serie.map((s) => s.totales[k].medido),
        estimado: serie.map((s) => s.totales[k].estimado),
        unidad: UNIDADES[k],
      },
    ]),
  )
  series.huella = { total: serie.map((s) => s.huella.total), unidad: 'kg CO2e' }
  series.porcentajeValorizado = serie.map((s) => s.residuos.porcentajeValorizado)
  return { etiquetas: periodos.map((p) => p.nombre), series, periodos: serie }
}

function columna(etiqueta, ind) {
  const absoluto = Object.fromEntries(RUBROS.map((k) => [k, ind.totales[k].total]))
  absoluto.huella = ind.huella.total
  return {
    etiqueta,
    absoluto,
    porPersona: ind.porPersona,
    porDiaHabil: ind.porDiaHabil,
    porcentajeValorizado: ind.residuos.porcentajeValorizado,
    indicadores: ind,
  }
}

function conVariaciones(columnas) {
  const base = columnas[0]
  for (const c of columnas) {
    c.variacionVsBase = {}
    for (const grupo of ['absoluto', 'porPersona', 'porDiaHabil']) {
      c.variacionVsBase[grupo] = {}
      for (const m of [...RUBROS, 'huella']) {
        const b = base[grupo][m]
        const a = c[grupo][m]
        c.variacionVsBase[grupo][m] =
          a === null || b === null
            ? { diferencia: null, porcentaje: null }
            : { diferencia: r(a - b, 4), porcentaje: r(div((a - b) * 100, b)) }
      }
    }
  }
  return { base: base.etiqueta, columnas }
}

export function compararMock(filtros) {
  const periodos = periodosDe(filtros)
  const areas = ids(filtros.areas)
  if (areas.length) {
    const poblacion = Math.round(
      periodos.reduce((s, p) => s + p.poblacionTotal, 0) / (periodos.length || 1),
    )
    const dias = periodos.reduce((s, p) => s + p.diasHabiles, 0)
    const columnas = areas.map((id) => {
      const area = AREAS_MOCK.find((a) => a.id === id)
      return {
        ...columna(area.nombre, indicadores(periodos, id, poblacion, dias)),
        area: { id, nombre: area.nombre },
      }
    })
    return { modo: 'areas', periodos: periodos.map(periodoJson), ...conVariaciones(columnas) }
  }
  const area = filtros.area ? Number(filtros.area) : null
  const columnas = periodos.map((p) => ({
    ...columna(p.nombre, indicadores([p], area)),
    periodo: periodoJson(p),
  }))
  return { modo: 'periodos', ...conVariaciones(columnas) }
}

export function huellaMock(filtros) {
  const periodos = periodosDe(filtros)
  const { huella } = indicadores(periodos, filtros.area ? Number(filtros.area) : null)
  return {
    porFuente: huella.porFuente,
    total: huella.total,
    unidad: 'kg CO2e',
    periodos: periodos.map(periodoJson),
  }
}

// prettier-ignore
const RECOMENDACIONES = [
  { id: 1, rubro: 'electricidad', recurso: 'Electricidad', criterioPrioridad: 'ALTO', titulo: 'Apagar equipos fuera de horario', descripcion: 'Configurar el apagado automático de computadoras de laboratorio y proyectores al terminar la jornada, y desconectar equipos en periodos vacacionales.' },
  { id: 2, rubro: 'electricidad', recurso: 'Electricidad', criterioPrioridad: 'ALTO', titulo: 'Migrar a iluminación LED', descripcion: 'Sustituir luminarias fluorescentes por LED empezando por las áreas con más horas de uso, como pasillos, biblioteca y laboratorios.' },
  { id: 3, rubro: 'agua', recurso: 'Agua potable', criterioPrioridad: 'ALTO', titulo: 'Detectar y reparar fugas', descripcion: 'Revisar mensualmente sanitarios, llaves y tuberías; comparar dos lecturas del medidor con una hora de diferencia y todas las llaves cerradas.' },
  { id: 4, rubro: 'papel', recurso: 'Papel bond', criterioPrioridad: 'ALTO', titulo: 'Impresión a doble cara por defecto', descripcion: 'Configurar todas las impresoras y multifuncionales en dúplex y escala de grises como opción predeterminada.' },
  { id: 5, rubro: 'residuos', recurso: 'Orgánicos', criterioPrioridad: 'ALTO', titulo: 'Compostaje de residuos orgánicos', descripcion: 'Separar los orgánicos de cafeterías y áreas verdes y enviarlos a una composta del plantel. Aumenta directamente el % valorizado.' },
  { id: 6, rubro: 'agua', recurso: 'Agua potable', criterioPrioridad: 'MEDIO', titulo: 'Captar agua de lluvia', descripcion: 'Aprovechar las azoteas para captar agua pluvial y usarla en riego de áreas verdes y limpieza de patios.' },
  { id: 7, rubro: 'papel', recurso: 'Papel bond', criterioPrioridad: 'MEDIO', titulo: 'Control de impresiones por usuario', descripcion: 'Usar impresión con liberación por credencial o PIN para evitar trabajos olvidados en bandeja.' },
  { id: 8, rubro: 'residuos', recurso: 'Reciclables', criterioPrioridad: 'BAJO', titulo: 'Campaña de separación', descripcion: 'Difundir en redes y pantallas del plantel cómo separar correctamente los residuos.' },
]

export function recomendacionesMock(filtros = {}) {
  const periodo = filtros.periodo ? Number(filtros.periodo) : 4
  // En el mock, electricidad tiene una meta en rojo y el agua aumentó en el periodo 4
  const enRojo = periodo === 4 ? ['electricidad'] : []
  const aumento = periodo === 4 ? { papel: 8.4 } : { agua: 3.1 }
  const orden = { ALTO: 0, MEDIO: 1, BAJO: 2 }
  return RECOMENDACIONES.filter((rec) => !filtros.rubro || rec.rubro === filtros.rubro)
    .map((rec) => {
      const metaEnRojo = enRojo.includes(rec.rubro)
      const aumentoPorcentaje = aumento[rec.rubro] ?? null
      const motivo = metaEnRojo
        ? 'Meta en rojo'
        : aumentoPorcentaje !== null
          ? `Aumentó ${aumentoPorcentaje.toFixed(1)}% vs. periodo anterior`
          : null
      return { ...rec, metaEnRojo, aumentoPorcentaje, motivo }
    })
    .sort(
      (a, b) =>
        Number(b.metaEnRojo) - Number(a.metaEnRojo) ||
        (b.aumentoPorcentaje ?? -Infinity) - (a.aumentoPorcentaje ?? -Infinity) ||
        orden[a.criterioPrioridad] - orden[b.criterioPrioridad] ||
        a.id - b.id,
    )
}

const PIECC = [
  [
    'valorizado',
    'Meta 1 · Residuos valorizados',
    '%',
    (i) => i.residuos.porcentajeValorizado,
    false,
  ],
  [
    'residuos_pc',
    'Generación de residuos per cápita',
    'kg/persona',
    (i) => i.porPersona.residuos,
    true,
  ],
  [
    'energia_pc',
    'Consumo de electricidad per cápita',
    'kWh/persona',
    (i) => i.porPersona.electricidad,
    true,
  ],
  ['agua_pc', 'Consumo de agua per cápita', 'm³/persona', (i) => i.porPersona.agua, true],
  ['papel_pc', 'Consumo de papel per cápita', 'kg/persona', (i) => i.porPersona.papel, true],
  [
    'huella_pc',
    'Huella de carbono per cápita',
    'kg CO2e/persona',
    (i) => i.porPersona.huella,
    true,
  ],
  ['huella_total', 'Huella de carbono total', 'kg CO2e', (i) => i.huella.total, true],
]

const delTrimestre = (anio, trimestre) => {
  const mes = String(3 * (trimestre - 1) + 1).padStart(2, '0')
  const fin = String(3 * trimestre).padStart(2, '0')
  return periodosDe({ desde: `${anio}-${mes}`, hasta: `${anio}-${fin}` })
}

/** Indicadores PIECC-IPN del trimestre, o null si no hay periodos (el backend responde 404). */
export function pieccMock(anio, trimestre, anioBase = 2025) {
  const periodos = delTrimestre(anio, trimestre)
  if (!periodos.length) return null
  const actual = indicadores(periodos)
  const periodosBase = delTrimestre(anioBase, trimestre)
  const base = periodosBase.length ? indicadores(periodosBase) : null
  return {
    anio,
    trimestre,
    anioBase,
    periodos: periodos.map((p) => p.nombre),
    periodosBase: periodosBase.map((p) => p.nombre),
    indicadores: PIECC.map(([clave, indicador, unidad, extraer, menorMejor]) => {
      const valor = extraer(actual)
      const lineaBase = base ? extraer(base) : null
      const variacion = valor !== null && lineaBase ? ((valor - lineaBase) * 100) / lineaBase : null
      let estado = 'Sin línea base'
      if (variacion !== null)
        estado = variacion <= 0 === menorMejor || variacion === 0 ? 'Mejora' : 'Empeora'
      return {
        clave,
        indicador,
        unidad,
        valor,
        lineaBase,
        variacionPorcentaje: r(variacion),
        estado,
      }
    }),
  }
}
