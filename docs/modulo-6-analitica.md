# Módulo 6 · Analítica, Huella de Carbono y Reportes Ejecutivos

**Responsable:** Oscar Moreno Juárez · **RF:** RF14, RF15, RF16, RF19, RF20, RF21

Este documento describe el backend del módulo (el dashboard en Vue va aparte y consume estos endpoints).

## Qué incluye

| Entregable | Archivo(s) |
|---|---|
| Servicio de cálculo de huella (RF14) | `backend/app/services/huella.py`, `backend/app/services/clasificacion.py` |
| Endpoints de indicadores agregados (RF15, RF16) | `backend/app/services/indicadores.py`, `backend/app/routes/analitica.py` |
| Recomendaciones priorizadas (RF19) y catálogo precargado | `backend/app/services/recomendaciones.py`, `backend/app/services/catalogo_recomendaciones.py` |
| Generador de PDF con reporte trimestral PIECC-IPN (RF20) | `backend/app/services/reporte_pdf.py`, `backend/app/routes/reportes.py` |
| Generador de CSV (RF21) | `backend/app/services/exportacion_csv.py` |
| Modelos | Los de `develop` (`dominio_models.py`, `periodo.py`), con las relaciones `RegistroAmbiental.huella`, `HuellaCarbono.registro/factor` y `MetaReduccion.recurso/area` |
| Cliente del frontend con los contratos | `frontend/src/services/analiticaService.js` |
| Pantallas (RF14, RF15, RF16, RF19) y sección PDF de Reportes (RF20) | `frontend/src/views/analitica/`, `frontend/src/views/reportes/ReportesView.vue`, gráficas SVG en `frontend/src/components/graficas/` y datos de prueba en `frontend/src/mocks/analitica.js` |
| Pruebas | `backend/tests/analitica/` (huella, indicadores, reportes e integración con roles) |

Dependencia nueva: `reportlab` (en `requirements.txt`).

## Endpoints

Todos piden sesión y responden JSON. Los errores son `{ "mensaje", "errores" }`: 422 si un parámetro está mal y 404 si el periodo o el área no existen.
Los periodos se eligen con `periodo=3`, `periodos=1,2,3` o `desde=2026-01&hasta=2026-03`; casi todos aceptan `area=ID`.

| Método | Ruta | RF | Qué devuelve |
|---|---|---|---|
| GET | `/api/indicadores/resumen` | RF15 | Totales por rubro (medido / estimado), % valorizado, huella, por persona y por día hábil |
| GET | `/api/indicadores/tendencias` | RF15 | Serie por periodo lista para Chart.js (`etiquetas` + `series`) |
| GET | `/api/indicadores/comparar?periodos=4,5` | RF16 | Periodos lado a lado con variación absoluta y normalizada |
| GET | `/api/indicadores/comparar?areas=1,2&periodo=5` | RF16 | Áreas lado a lado |
| GET | `/api/huella` | RF14 | kg CO2e por fuente y total |
| GET | `/api/huella/registro/<id>` | RF14 | Emisión de un registro y factor usado |
| POST | `/api/huella/recalcular` | RF14 | Recalcula (body opcional `{ "periodo": 3 }`) |
| GET | `/api/recomendaciones?periodo=&rubro=` | RF19 | Buenas prácticas ya ordenadas por prioridad |
| GET | `/api/reportes/pdf?periodo=3` | RF20 | PDF del periodo |
| GET | `/api/reportes/pdf?anio=2026&trimestre=1` | RF20 | PDF trimestral con indicadores PIECC-IPN |
| GET | `/api/reportes/piecc?anio=2026&trimestre=1` | RF20 | Indicadores PIECC-IPN en JSON |
| GET | `/api/exportar/csv?periodo=3` | RF21 | CSV de los registros del periodo (el Excel está en `/api/exportaciones/registros`) |

Los contratos detallados (campos de cada respuesta) están en el docstring de `routes/analitica.py` y `routes/reportes.py`.

### Roles

Son los mismos que las vistas de `frontend/src/router/routes.js`:

| Endpoints | Roles |
|---|---|
| `indicadores/resumen`, `indicadores/tendencias`, `recomendaciones` | Cualquier sesión (Panel general y Buenas prácticas) |
| `indicadores/comparar`, `huella`, `huella/registro/<id>`, `reportes/pdf`, `reportes/piecc` | Administrador y directivo |
| `huella/recalcular`, `exportar/csv` | Administrador |

El recálculo y las descargas de PDF y CSV quedan en la bitácora.

## Cómo funciona el cálculo de huella (RF14)

```
kg CO2e = cantidad capturada × factor vigente (convertido a kg CO2e por la unidad capturada)
```

- **Automático:** un listener `before_flush` de SQLAlchemy (se activa en `create_app`) calcula la huella cada vez que cualquier módulo guarda o modifica un `RegistroAmbiental`. Los módulos de captura **no crean la huella**: RF7 (agua) y RF8 (electricidad) solo leen `registro.huella` después del `flush` para responder los kg CO2e.
- **Eliminar:** la huella se borra junto con el registro. Si el registro pasa a un `estado_registro` distinto de `VIGENTE` (baja lógica), también se quita su huella.
- **Factor vigente:** se toma el factor del recurso cuya vigencia (`fecha_vigencia` / `vigente_hasta`) cubre el periodo del registro, así un registro de 2025 conserva el factor de 2025. Si ninguno cubre esas fechas se usa el último con `es_vigente = TRUE`.
- **Unidades:** convierte factores como `0.444 tCO2e/MWh` a registros en `kWh` (y m³ ↔ L, kg ↔ t, resmas → kg con 2.26 kg/resma).
- **Cambio de factor (RF6):** `POST /api/huella/recalcular` o `flask recalcular-huella [--periodo ID]`.

## Comandos

```powershell
cd backend
flask precargar-recomendaciones     # RF19: carga el catálogo (23 buenas prácticas). No duplica.
flask recalcular-huella             # RF14: recalcula todo (o --periodo 3)
pytest                              # pruebas
```

`precargar-recomendaciones` liga cada recomendación con un recurso de `cat_recurso_residuo` del mismo rubro, así que debe correrse **después** de que el Módulo 1 cargue ese catálogo.

## Supuestos que conviene confirmar con el equipo

Todos viven en `backend/app/services/clasificacion.py`; si el equipo usa otros textos, solo se ajusta ahí.

| Dato | Lo que asume el módulo |
|---|---|
| Rubro de un recurso | Los recursos del catálogo oficial `AGUA`, `ELECTRICIDAD` y `PAPEL` son consumo aunque traigan `categoria_circular` (el PAPEL de `seed.py` trae «APROVECHABLE»); cualquier otro con `categoria_circular` → residuos; si no, por nombre: contiene “agua”, “eléctric/energía” o “papel” |
| Medido vs. estimado | `tipo_ingreso` que contenga `ESTIM` o `PROXY` = estimado; cualquier otro = medido |
| Residuo valorizado | `destino_residuo` = Reutilización, Reciclaje o Composta (sin importar acentos o mayúsculas) |
| Registros que cuentan | Solo `estado_registro = 'VIGENTE'` |
| Población | `poblacion_alumnos + poblacion_docentes + poblacion_paae` del periodo; si se juntan varios periodos, el promedio |
| Línea base PIECC-IPN | El mismo trimestre de 2025 |

## Integración con develop

- Se borraron los modelos propios de la rama: el módulo usa los de `develop` y el `Periodo` de RF5 (`periodo.id`, `periodo.nombre`).
- Los endpoints piden sesión y rol (ver *Roles*), y los errores salen con `ReglaNegocioError`.
- La emisión se redondea con `Decimal` a 4 decimales, como la columna `NUMERIC(14,4)`.
- El CSV antepone `'` a los textos que empiezan con `=`, `+`, `-` o `@`, para que Excel no los ejecute como fórmula.
