<script setup>
/**
 * Historial de factores de emisión (RF6) · solo Administrador.
 * Versiones vigentes y anteriores de cada factor, con filtros por recurso, estado y texto.
 */
import { ref, computed, onMounted } from 'vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { listarFactores } from '@/services/factoresService'

const factores = ref([])
const cargando = ref(false)
const error = ref('')

const busqueda = ref('')
const filtroEstado = ref('Todos')
const filtroRecurso = ref('Todos')

// Obtener los recursos disponibles para el filtro
const recursos = computed(() => {
  return [...new Set(factores.value.map((f) => f.recurso).filter(Boolean))]
})

// Filtrar y ordenar los factores
const factoresFiltrados = computed(() => {
  return [...factores.value]
    .filter((factor) => {
      const texto = busqueda.value.toLowerCase()

      const coincideBusqueda =
        factor.recurso?.toLowerCase().includes(texto) ||
        factor.fuente?.toLowerCase().includes(texto) ||
        factor.alcance?.toLowerCase().includes(texto)

      const coincideEstado =
        filtroEstado.value === 'Todos' ||
        (filtroEstado.value === 'Vigentes' && factor.esVigente) ||
        (filtroEstado.value === 'Inactivos' && !factor.esVigente)

      const coincideRecurso =
        filtroRecurso.value === 'Todos' || factor.recurso === filtroRecurso.value

      return coincideBusqueda && coincideEstado && coincideRecurso
    })
    .sort((a, b) => {
      return new Date(b.vigenteDesde) - new Date(a.vigenteDesde)
    })
})

// Cargar historial desde el backend
async function cargarHistorial() {
  cargando.value = true
  error.value = ''

  try {
    const respuesta = await listarFactores()
    factores.value = respuesta
  } catch (err) {
    error.value = err.message || 'No fue posible cargar el historial.'
  } finally {
    cargando.value = false
  }
}

function formatoFecha(fecha) {
  if (!fecha) return '—'

  const [anio, mes, dia] = fecha.split('-')
  return `${dia}/${mes}/${anio}`
}

onMounted(cargarHistorial)
</script>

<template>
  <section class="page historial-page">
    <PageHeader
      titulo="Historial de factores"
      subtitulo="Consulta las versiones actuales y anteriores de los factores de emisión."
    />

    <div class="resumen">
      <div class="resumen-card">
        <span class="resumen-label">Total de registros</span>
        <strong>{{ factores.length }}</strong>
      </div>

      <div class="resumen-card">
        <span class="resumen-label">Factores vigentes</span>
        <strong>{{ factores.filter((f) => f.esVigente).length }}</strong>
      </div>

      <div class="resumen-card">
        <span class="resumen-label">Factores inactivos</span>
        <strong>{{ factores.filter((f) => !f.esVigente).length }}</strong>
      </div>
    </div>

    <div class="filtros">
      <input
        v-model="busqueda"
        class="input"
        type="search"
        aria-label="Buscar factor"
        placeholder="Buscar por recurso, fuente o alcance..."
      />

      <select v-model="filtroRecurso" class="select" aria-label="Recurso">
        <option value="Todos">Todos los recursos</option>
        <option v-for="recurso in recursos" :key="recurso" :value="recurso">
          {{ recurso }}
        </option>
      </select>

      <select v-model="filtroEstado" class="select" aria-label="Estado">
        <option value="Todos">Todos los estados</option>
        <option value="Vigentes">Vigentes</option>
        <option value="Inactivos">Inactivos</option>
      </select>
    </div>

    <div v-if="error" class="alert alert-danger" role="alert">
      {{ error }}
      <button type="button" class="btn btn-secondary btn-sm" @click="cargarHistorial">
        Reintentar
      </button>
    </div>

    <div v-else-if="cargando" class="mensaje">Cargando historial de factores...</div>

    <div v-else-if="factoresFiltrados.length === 0" class="mensaje">
      No se encontraron factores que coincidan con la búsqueda.
    </div>

    <div v-else class="card table-wrapper">
      <table class="table">
        <thead>
          <tr>
            <th>Recurso</th>
            <th>Valor del factor</th>
            <th>Alcance</th>
            <th>Fuente</th>
            <th>Fecha de inicio</th>
            <th>Fecha de término</th>
            <th>Estado</th>
          </tr>
        </thead>

        <tbody>
          <tr v-for="factor in factoresFiltrados" :key="factor.id">
            <td>
              <strong>{{ factor.recurso }}</strong>
            </td>

            <td>
              {{ factor.valor }}
              <small>{{ factor.unidad }}</small>
            </td>

            <td>{{ factor.alcance }}</td>

            <td class="fuente">
              {{ factor.fuente }}
            </td>

            <td>{{ formatoFecha(factor.vigenteDesde) }}</td>

            <td>{{ formatoFecha(factor.vigenteHasta) }}</td>

            <td>
              <span :class="factor.esVigente ? 'badge badge-success' : 'badge badge-neutral'">
                {{ factor.esVigente ? 'Vigente' : 'Inactivo' }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="pie-tabla">
      Mostrando {{ factoresFiltrados.length }} de {{ factores.length }} registros
    </div>
  </section>
</template>

<style scoped>
.historial-page {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.resumen {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.resumen-card {
  background: var(--color-surface, #fff);
  border: 1px solid var(--color-border, #e5e7eb);
  border-radius: 12px;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.resumen-label {
  color: var(--color-text-muted, #6b7280);
  font-size: 13px;
}

.resumen-card strong {
  font-size: 25px;
  color: var(--color-text, #1f2937);
}

.filtros {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.filtros .input {
  flex: 1;
  min-width: 220px;
}

.filtros .select {
  width: auto;
  min-width: 170px;
}

td small {
  display: block;
  margin-top: 4px;
  color: var(--color-text-muted);
}

.fuente {
  max-width: 220px;
}

.mensaje {
  padding: var(--space-6);
  text-align: center;
  color: var(--color-text-muted);
}

.pie-tabla {
  color: var(--color-text-muted, #6b7280);
  font-size: 13px;
}

@media (max-width: 700px) {
  .resumen {
    grid-template-columns: 1fr;
  }

  .filtros {
    flex-direction: column;
  }

  .filtros .input,
  .filtros .select {
    width: 100%;
  }
}
</style>
