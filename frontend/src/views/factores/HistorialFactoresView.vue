
<script setup>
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
  return [...new Set(factores.value.map(f => f.recurso).filter(Boolean))]
})

// Filtrar y ordenar los factores
const factoresFiltrados = computed(() => {
  return [...factores.value]
    .filter(factor => {
      const texto = busqueda.value.toLowerCase()

      const coincideBusqueda =
        factor.recurso?.toLowerCase().includes(texto) ||
        factor.fuente_oficial?.toLowerCase().includes(texto) ||
        factor.alcance?.toLowerCase().includes(texto)

      const coincideEstado =
        filtroEstado.value === 'Todos' ||
        (filtroEstado.value === 'Vigentes' && factor.es_vigente) ||
        (filtroEstado.value === 'Inactivos' && !factor.es_vigente)

      const coincideRecurso =
        filtroRecurso.value === 'Todos' ||
        factor.recurso === filtroRecurso.value

      return coincideBusqueda && coincideEstado && coincideRecurso
    })
    .sort((a, b) => {
      return new Date(b.fecha_vigencia) - new Date(a.fecha_vigencia)
    })
})

// Cargar historial desde el backend
async function cargarHistorial() {
  cargando.value = true
  error.value = ''

  try {
    const respuesta = await listarFactores()
    factores.value = respuesta.factores ?? []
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
  <section class="historial-page">
    <PageHeader
      titulo="Historial de factores"
  descripcion="Consulta las versiones actuales y anteriores de los factores de emisión."
    />

    <div class="resumen">
      <div class="resumen-card">
        <span class="resumen-label">Total de registros</span>
        <strong>{{ factores.length }}</strong>
      </div>

      <div class="resumen-card">
        <span class="resumen-label">Factores vigentes</span>
        <strong>{{ factores.filter(f => f.es_vigente).length }}</strong>
      </div>

      <div class="resumen-card">
        <span class="resumen-label">Factores inactivos</span>
        <strong>{{ factores.filter(f => !f.es_vigente).length }}</strong>
      </div>
    </div>

    <div class="filtros">
      <input
        v-model="busqueda"
        type="text"
        placeholder="Buscar por recurso, fuente o alcance..."
      />

      <select v-model="filtroRecurso">
        <option value="Todos">Todos los recursos</option>
        <option v-for="recurso in recursos" :key="recurso" :value="recurso">
          {{ recurso }}
        </option>
      </select>

      <select v-model="filtroEstado">
        <option value="Todos">Todos los estados</option>
        <option value="Vigentes">Vigentes</option>
        <option value="Inactivos">Inactivos</option>
      </select>
    </div>

    <div v-if="error" class="mensaje error">
      {{ error }}
      <button @click="cargarHistorial">Reintentar</button>
    </div>

    <div v-else-if="cargando" class="mensaje">
      Cargando historial de factores...
    </div>

    <div v-else-if="factoresFiltrados.length === 0" class="mensaje">
      No se encontraron factores que coincidan con la búsqueda.
    </div>

    <div v-else class="tabla-contenedor">
      <table>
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
          <tr v-for="factor in factoresFiltrados" :key="factor.id_factor">
            <td>
              <strong>{{ factor.recurso }}</strong>
            </td>

            <td>
              {{ factor.valor_factor }}
              <small>{{ factor.unidad_factor }}</small>
            </td>

            <td>{{ factor.alcance }}</td>

            <td class="fuente">
              {{ factor.fuente_oficial }}
            </td>

            <td>{{ formatoFecha(factor.fecha_vigencia) }}</td>

            <td>{{ formatoFecha(factor.vigente_hasta) }}</td>

            <td>
              <span
                class="estado"
                :class="factor.es_vigente ? 'vigente' : 'inactivo'"
              >
                {{ factor.es_vigente ? 'Vigente' : 'Inactivo' }}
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

.filtros input,
.filtros select {
  min-height: 42px;
  padding: 9px 12px;
  border: 1px solid var(--color-border, #d1d5db);
  border-radius: 8px;
  background: var(--color-surface, #fff);
  color: inherit;
  font: inherit;
}

.filtros input {
  flex: 1;
  min-width: 220px;
}

.filtros select {
  min-width: 170px;
}

.tabla-contenedor {
  width: 100%;
  overflow-x: auto;
  background: var(--color-surface, #fff);
  border: 1px solid var(--color-border, #e5e7eb);
  border-radius: 12px;
}

table {
  width: 100%;
  border-collapse: collapse;
  min-width: 950px;
}

th,
td {
  padding: 14px 16px;
  text-align: left;
  border-bottom: 1px solid var(--color-border, #e5e7eb);
  font-size: 13px;
}

th {
  background: var(--color-surface-secondary, #f8fafc);
  color: var(--color-text-muted, #64748b);
  font-weight: 600;
  white-space: nowrap;
}

td {
  color: var(--color-text, #374151);
}

td small {
  display: block;
  margin-top: 4px;
  color: var(--color-text-muted, #6b7280);
}

.fuente {
  max-width: 220px;
}

.estado {
  display: inline-block;
  padding: 5px 10px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
}

.vigente {
  color: #166534;
  background: #dcfce7;
}

.inactivo {
  color: #991b1b;
  background: #fee2e2;
}

.mensaje {
  padding: 25px;
  text-align: center;
  color: var(--color-text-muted, #6b7280);
  background: var(--color-surface, #fff);
  border: 1px solid var(--color-border, #e5e7eb);
  border-radius: 12px;
}

.mensaje.error {
  color: #b91c1c;
}

.mensaje button {
  margin-left: 10px;
  cursor: pointer;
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

  .filtros input,
  .filtros select {
    width: 100%;
  }
}
</style>
