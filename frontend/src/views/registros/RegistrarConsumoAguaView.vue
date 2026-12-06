<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { CircleCheck, CircleExclamationPoint, Droplets } from '@lucide/vue'

import TiposConsumoNav from '@/components/captura/TiposConsumoNav.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import {
  listarAreas,
  listarPeriodosAbiertos,
  listarRecursos,
  registrarConsumoAgua,
} from '@/services/registrosService'

const cargando = ref(true)
const guardando = ref(false)
const error = ref('')
const aviso = ref(null)

const recursos = ref([])
const areas = ref([])
const periodos = ref([])

const formulario = reactive({
  periodoId: '',
  recursoId: '',
  areaId: '',
  metodo: 'LECTURA_DIRECTA',
  lecturaInicial: '',
  lecturaFinal: '',
  observaciones: '',
})

const recursoAgua = computed(() => recursos.value.find((r) => r.nombre === 'AGUA'))

const periodoSeleccionado = computed(() =>
  periodos.value.find((p) => p.id === Number(formulario.periodoId)),
)

const consumoCalculado = computed(() => {
  if (formulario.metodo !== 'LECTURA_DIRECTA') return null

  const inicial = Number(formulario.lecturaInicial)
  const final = Number(formulario.lecturaFinal)

  if (
    formulario.lecturaInicial === '' ||
    formulario.lecturaFinal === '' ||
    !Number.isFinite(inicial) ||
    !Number.isFinite(final) ||
    final <= inicial
  ) {
    return null
  }

  return final - inicial
})

async function cargarCatalogos() {
  cargando.value = true
  error.value = ''

  try {
    const [listaRecursos, listaAreas, listaPeriodos] = await Promise.all([
      listarRecursos(),
      listarAreas(),
      listarPeriodosAbiertos(),
    ])

    recursos.value = listaRecursos
    areas.value = listaAreas
    periodos.value = listaPeriodos

    formulario.recursoId = recursoAgua.value?.id ?? ''
    formulario.periodoId = listaPeriodos[0]?.id ?? ''
  } catch (e) {
    error.value = e.message || 'No fue posible cargar los datos del formulario.'
  } finally {
    cargando.value = false
  }
}

function limpiarFormulario() {
  formulario.areaId = ''
  formulario.metodo = 'LECTURA_DIRECTA'
  formulario.lecturaInicial = ''
  formulario.lecturaFinal = ''
  formulario.observaciones = ''
}

async function guardarRegistro() {
  aviso.value = null
  error.value = ''

  if (!formulario.periodoId || !formulario.areaId || !formulario.recursoId) {
    error.value = 'Selecciona un periodo y un área antes de continuar.'
    return
  }

  if (formulario.metodo === 'LECTURA_DIRECTA' && consumoCalculado.value === null) {
    error.value = 'Verifica que la lectura final sea mayor que la inicial.'
    return
  }

  const datos = {
    periodoId: Number(formulario.periodoId),
    recursoId: Number(formulario.recursoId),
    areaId: Number(formulario.areaId),
    metodo: formulario.metodo,
    observaciones: formulario.observaciones.trim(),
  }

  if (formulario.metodo === 'LECTURA_DIRECTA') {
    datos.lecturaInicial = Number(formulario.lecturaInicial)
    datos.lecturaFinal = Number(formulario.lecturaFinal)
  }

  guardando.value = true

  try {
    const resultado = await registrarConsumoAgua(datos)

    const fueraDeRango = resultado.validacion === 'fuera_de_rango_justificado'
    aviso.value = {
      tipo: 'success',
      texto:
        `Consumo de ${Number(resultado.cantidad).toFixed(2)} m³ registrado con el folio ${resultado.folio}.` +
        (fueraDeRango ? ' Quedó marcado como fuera de rango, con tu justificación.' : ''),
    }

    limpiarFormulario()
  } catch (e) {
    // RF12: el motivo viene en el mensaje y, por campo, en datos.errores
    const motivos = [e.message, ...Object.values(e.datos?.errores ?? {})].filter(Boolean)
    error.value = [...new Set(motivos)].join(' ') || 'No fue posible registrar el consumo.'
  } finally {
    guardando.value = false
  }
}

onMounted(cargarCatalogos)
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Registrar consumo de agua"
      subtitulo="Captura el consumo de agua de un área escolar mediante lectura directa o cálculo proxy."
    />
    <TiposConsumoNav />

    <section v-if="cargando" class="card card-body estado">Cargando información...</section>

    <section v-else-if="error && !periodos.length" class="card card-body estado">
      <div class="alert alert-danger" role="alert">
        <CircleExclamationPoint :size="18" />
        {{ error }}
      </div>
      <button type="button" class="btn btn-secondary" @click="cargarCatalogos">Reintentar</button>
    </section>

    <section v-else class="card card-body formulario">
      <div class="encabezado-formulario">
        <div class="icono-agua">
          <Droplets :size="24" />
        </div>
        <div>
          <h2>Datos del consumo</h2>
          <p class="text-muted">Los campos marcados son obligatorios.</p>
        </div>
      </div>

      <div v-if="aviso" class="alert alert-success" role="status">
        <CircleCheck :size="18" />
        {{ aviso.texto }}
      </div>

      <div v-if="error" class="alert alert-danger" role="alert">
        <CircleExclamationPoint :size="18" />
        {{ error }}
      </div>

      <div v-if="!periodos.length" class="alert alert-info">
        No hay periodos abiertos disponibles para registrar consumos.
      </div>

      <form v-else @submit.prevent="guardarRegistro">
        <div class="form-grid">
          <div class="field">
            <label class="label" for="periodo">Periodo *</label>
            <select id="periodo" v-model="formulario.periodoId" class="select" required>
              <option value="" disabled>Selecciona un periodo</option>
              <option v-for="p in periodos" :key="p.id" :value="p.id">
                {{ p.nombre }}
              </option>
            </select>
          </div>

          <div class="field">
            <label class="label" for="area">Área o edificio *</label>
            <select id="area" v-model="formulario.areaId" class="select" required>
              <option value="" disabled>Selecciona un área</option>
              <option v-for="a in areas" :key="a.id" :value="a.id">
                {{ a.nombre }}
              </option>
            </select>
          </div>

          <div class="field">
            <label class="label" for="recurso">Recurso</label>
            <input
              id="recurso"
              class="input"
              :value="
                recursoAgua
                  ? `${recursoAgua.nombre} (${recursoAgua.unidadMedida})`
                  : 'No disponible'
              "
              disabled
            />
          </div>

          <div class="field">
            <label class="label" for="metodo">Método de captura *</label>
            <select id="metodo" v-model="formulario.metodo" class="select">
              <option value="LECTURA_DIRECTA">Lectura directa</option>
              <option value="PROXY">Cálculo proxy</option>
            </select>
          </div>
        </div>

        <template v-if="formulario.metodo === 'LECTURA_DIRECTA'">
          <div class="separador"></div>

          <h3>Lecturas del medidor</h3>
          <p class="text-muted">
            Ingresa las lecturas inicial y final. El consumo se calcula automáticamente.
          </p>

          <div class="form-grid">
            <div class="field">
              <label class="label" for="lecturaInicial">Lectura inicial (m³) *</label>
              <input
                id="lecturaInicial"
                v-model="formulario.lecturaInicial"
                class="input"
                type="number"
                min="0"
                step="0.01"
                required
                placeholder="Ej. 1250.50"
              />
            </div>

            <div class="field">
              <label class="label" for="lecturaFinal">Lectura final (m³) *</label>
              <input
                id="lecturaFinal"
                v-model="formulario.lecturaFinal"
                class="input"
                type="number"
                min="0"
                step="0.01"
                required
                placeholder="Ej. 1280.75"
              />
            </div>
          </div>

          <div class="resultado" aria-live="polite">
            <span class="text-muted">Consumo calculado</span>
            <strong v-if="consumoCalculado !== null"> {{ consumoCalculado.toFixed(2) }} m³ </strong>
            <strong v-else>—</strong>
            <small>Lectura final − lectura inicial</small>
          </div>
        </template>

        <template v-else>
          <div class="separador"></div>

          <h3>Cálculo por método proxy</h3>
          <p class="text-muted">
            El consumo se estima usando la dotación configurada y los datos de población y días
            hábiles del periodo seleccionado.
          </p>

          <div v-if="periodoSeleccionado" class="datos-periodo">
            <div>
              <span>Alumnos</span>
              <strong>{{ periodoSeleccionado.poblacionAlumnos }}</strong>
            </div>
            <div>
              <span>Días hábiles</span>
              <strong>{{ periodoSeleccionado.diasHabiles }}</strong>
            </div>
          </div>

          <p class="nota">
            El servidor realizará el cálculo y verificará que el resultado esté dentro del rango
            esperado.
          </p>
        </template>

        <div class="field">
          <label class="label" for="observaciones">Observaciones</label>
          <textarea
            id="observaciones"
            v-model="formulario.observaciones"
            class="input textarea"
            rows="3"
            maxlength="500"
            placeholder="Información adicional sobre el consumo (opcional)"
          ></textarea>
          <p v-if="recursoAgua" class="nota">
            Obligatorias si el consumo sale del rango esperado ({{ recursoAgua.rangoMin }} a
            {{ recursoAgua.rangoMax }} m³).
          </p>
        </div>

        <div class="acciones">
          <button
            type="button"
            class="btn btn-secondary"
            :disabled="guardando"
            @click="limpiarFormulario"
          >
            Limpiar
          </button>
          <button type="submit" class="btn btn-primary" :disabled="guardando || !recursoAgua">
            {{ guardando ? 'Registrando...' : 'Registrar consumo' }}
          </button>
        </div>
      </form>
    </section>
  </div>
</template>

<style scoped>
.formulario {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.encabezado-formulario {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.encabezado-formulario h2,
.formulario h3 {
  margin: 0;
}

.encabezado-formulario p {
  margin: 4px 0 0;
}

.icono-agua {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  flex-shrink: 0;
  border-radius: var(--radius-md);
  background: var(--color-primary-light, #e8f5ec);
  color: var(--color-primary, #0f7a3e);
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: var(--space-4);
  margin: var(--space-4) 0;
}

.separador {
  height: 1px;
  background: var(--border-color, #e5e7eb);
  margin: var(--space-2) 0;
}

.resultado {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: var(--space-4);
  margin: var(--space-4) 0;
  border-radius: var(--radius-md);
  background: var(--surface-secondary, #f5f7f5);
}

.resultado strong {
  font-size: 1.5rem;
  color: var(--color-primary, #0f7a3e);
}

.resultado small,
.datos-periodo span {
  color: var(--text-muted, #6b7280);
}

.datos-periodo {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-6);
  padding: var(--space-4);
  background: var(--surface-secondary, #f5f7f5);
  border-radius: var(--radius-md);
}

.datos-periodo div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nota {
  font-size: var(--text-sm);
  color: var(--text-muted, #6b7280);
}

.acciones {
  display: flex;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-top: var(--space-4);
}

.estado {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-3);
}

@media (max-width: 520px) {
  .acciones {
    flex-direction: column-reverse;
  }

  .acciones button {
    width: 100%;
  }
}
</style>
