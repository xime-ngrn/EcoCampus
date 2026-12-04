<script setup>
/**
 * Historial de registros (RF22) · Administrador y Capturista · solo lectura.
 * Tabla de registros filtrable por tipo, periodo y tipo de ingreso (medido o estimado),
 * con el capturista que los hizo. La paginación la hace el servidor.
 */
import { onMounted, reactive, ref, watch } from 'vue'
import { CircleExclamationPoint } from '@lucide/vue'

import PageHeader from '@/components/ui/PageHeader.vue'
import { TIPOS_REGISTRO } from '@/constants/registros'
import { TIPOS_INGRESO } from '@/constants/periodos'
import { consultarHistorial } from '@/services/historialService'
import { listarPeriodos } from '@/services/periodosService'
import { formatearFechaHora, formatearNumero } from '@/utils/format'

const POR_PAGINA = 10

// ---------- 1. Filtros ----------
const filtros = reactive({
  tipo: '', // '' = Todos
  periodoId: '',
  tipoIngreso: '',
})

// ---------- 2. Datos y estados ----------
const resultado = ref({ items: [], total: 0, paginas: 1 })
const periodos = ref([])
const pagina = ref(1)
const cargando = ref(false)
const error = ref('')

let ultimaPeticion = 0

async function cargar() {
  // Si el usuario cambia filtros rápido, solo nos importa la ÚLTIMA respuesta
  const peticion = ++ultimaPeticion
  cargando.value = true
  error.value = ''
  try {
    const datos = await consultarHistorial({
      ...filtros,
      pagina: pagina.value,
      porPagina: POR_PAGINA,
    })
    if (peticion === ultimaPeticion) resultado.value = datos
  } catch (e) {
    if (peticion === ultimaPeticion) error.value = e.message
  } finally {
    if (peticion === ultimaPeticion) cargando.value = false
  }
}

onMounted(async () => {
  cargar()
  // Sin la lista de periodos el historial sigue funcionando, solo falta ese filtro
  periodos.value = await listarPeriodos().catch(() => [])
})

// Cambiar un filtro regresa a la primera página
watch(filtros, () => {
  if (pagina.value === 1) cargar()
  else pagina.value = 1
})
watch(pagina, cargar)

function limpiarFiltros() {
  Object.assign(filtros, { tipo: '', periodoId: '', tipoIngreso: '' })
}

// ---------- 3. Presentación ----------
const tipoDe = (registro) => TIPOS_REGISTRO[registro.tipo]
const cantidad = (valor) => formatearNumero(valor, Number.isInteger(valor) ? 0 : 2)
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Historial de registros"
      subtitulo="Registros capturados de todos los periodos, del más reciente al más antiguo."
    />

    <!-- Filtros -->
    <section class="card card-body filtros" aria-label="Filtros">
      <div class="chips" role="group" aria-label="Tipo de registro">
        <button
          type="button"
          class="chip"
          :aria-pressed="filtros.tipo === ''"
          @click="filtros.tipo = ''"
        >
          Todos
        </button>
        <button
          v-for="(tipo, clave) in TIPOS_REGISTRO"
          :key="clave"
          type="button"
          class="chip"
          :aria-pressed="filtros.tipo === clave"
          @click="filtros.tipo = clave"
        >
          {{ tipo.etiqueta }}
        </button>
      </div>

      <div class="filtros-grid">
        <div class="field">
          <label class="label" for="h-periodo">Periodo</label>
          <select id="h-periodo" v-model="filtros.periodoId" class="select">
            <option value="">Todos</option>
            <option v-for="periodo in periodos" :key="periodo.id" :value="periodo.id">
              {{ periodo.nombre }}
            </option>
          </select>
        </div>

        <div class="field">
          <label class="label" for="h-ingreso">Tipo de ingreso</label>
          <select id="h-ingreso" v-model="filtros.tipoIngreso" class="select">
            <option value="">Todos</option>
            <option v-for="(ingreso, clave) in TIPOS_INGRESO" :key="clave" :value="clave">
              {{ ingreso.etiqueta }}
            </option>
          </select>
        </div>

        <div class="field limpiar">
          <button type="button" class="btn btn-secondary" @click="limpiarFiltros">
            Limpiar filtros
          </button>
        </div>
      </div>
    </section>

    <!-- Tabla con sus estados -->
    <section class="card" aria-label="Registros">
      <div v-if="error" class="estado">
        <div class="alert alert-danger" role="alert">
          <CircleExclamationPoint :size="18" aria-hidden="true" />
          {{ error }}
        </div>
        <button type="button" class="btn btn-secondary btn-sm" @click="cargar">Reintentar</button>
      </div>

      <p v-else-if="cargando && !resultado.items.length" class="estado text-muted">
        Cargando historial…
      </p>

      <p v-else-if="!resultado.items.length" class="estado text-muted">
        No hay registros con estos filtros.
      </p>

      <template v-else>
        <div class="table-wrapper" :class="{ 'is-loading': cargando }" :aria-busy="cargando">
          <table class="table">
            <thead>
              <tr>
                <th scope="col">Folio</th>
                <th scope="col">Fecha de captura</th>
                <th scope="col">Tipo</th>
                <th scope="col">Periodo</th>
                <th scope="col" class="num">Cantidad</th>
                <th scope="col">Ingreso</th>
                <th scope="col">Capturista</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="registro in resultado.items" :key="registro.id">
                <td class="text-muted">
                  {{ registro.folio ?? `#${registro.id}` }}
                  <!-- Los registros eliminados se conservan en el historial -->
                  <span v-if="registro.estado !== 'vigente'" class="badge badge-neutral">
                    {{ registro.estado }}
                  </span>
                </td>
                <td>{{ formatearFechaHora(registro.fechaRegistro) }}</td>
                <td class="tipo">{{ tipoDe(registro)?.etiqueta ?? registro.recurso }}</td>
                <td>{{ registro.periodo.nombre }}</td>
                <td class="num">{{ cantidad(registro.cantidad) }} {{ registro.unidad }}</td>
                <td>
                  <span :class="TIPOS_INGRESO[registro.tipoIngreso].clase">
                    {{ TIPOS_INGRESO[registro.tipoIngreso].etiqueta }}
                  </span>
                </td>
                <td>{{ registro.capturista.nombre }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <footer class="tabla-footer">
          <p class="text-muted">
            {{ resultado.total }} {{ resultado.total === 1 ? 'registro' : 'registros' }} · Página
            {{ pagina }} de {{ resultado.paginas }}
          </p>
          <div class="paginacion">
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              :disabled="pagina === 1 || cargando"
              @click="pagina--"
            >
              Anterior
            </button>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              :disabled="pagina >= resultado.paginas || cargando"
              @click="pagina++"
            >
              Siguiente
            </button>
          </div>
        </footer>
      </template>
    </section>
  </div>
</template>

<style scoped>
.filtros {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.filtros-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--space-4);
  align-items: end;
}

.limpiar {
  align-items: flex-start;
}

.tipo {
  font-weight: 600;
}

.table-wrapper.is-loading {
  opacity: 0.6;
  transition: opacity 0.15s;
}

.tabla-footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
  font-size: var(--text-xs);
}

.paginacion {
  display: flex;
  gap: var(--space-2);
}

.estado {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-3);
  padding: var(--space-8) var(--space-5);
}
</style>
