<script setup>
/**
 * Reportes y exportación · Administrador y Directivo.
 *  - RF21 (Administrador): exporta los registros de un periodo a Excel (.xlsx).
 *  - RF20 (reporte PDF): pendiente; mientras tanto se muestra como «en construcción».
 */
import { computed, onMounted, ref } from 'vue'
import { CircleExclamationPoint, Construction, FileSpreadsheet } from '@lucide/vue'

import PageHeader from '@/components/ui/PageHeader.vue'
import { ROLES } from '@/constants/roles'
import { ESTADOS_PERIODO } from '@/constants/periodos'
import { guardarArchivo } from '@/services/api'
import { exportarRegistrosExcel } from '@/services/exportacionesService'
import { listarPeriodos } from '@/services/periodosService'
import { useAuthStore } from '@/stores/auth'
import { formatearNumero } from '@/utils/format'

const auth = useAuthStore()
const puedeExportar = computed(() => auth.rol === ROLES.ADMIN)

const periodos = ref([])
const periodoId = ref('')
const cargando = ref(false)
const errorCarga = ref('')

async function cargarPeriodos() {
  cargando.value = true
  errorCarga.value = ''
  try {
    periodos.value = await listarPeriodos()
    periodoId.value = periodos.value[0]?.id ?? ''
  } catch (e) {
    errorCarga.value = e.message
  } finally {
    cargando.value = false
  }
}

onMounted(() => {
  if (puedeExportar.value) cargarPeriodos()
})

// ---------- RF21 · Exportar a Excel ----------
const exportando = ref(false)
const resultado = ref(null) // { tipo: 'success' | 'danger', texto }

async function exportar() {
  if (!periodoId.value) {
    resultado.value = { tipo: 'danger', texto: 'Elige el periodo que quieres exportar.' }
    return
  }
  exportando.value = true
  resultado.value = null
  try {
    const archivo = await exportarRegistrosExcel(periodoId.value)
    guardarArchivo(archivo)
    const registros =
      archivo.total === 1 ? '1 registro' : `${formatearNumero(archivo.total)} registros`
    resultado.value = {
      tipo: 'success',
      texto: `Se descargó «${archivo.nombre}» con ${registros}.`,
    }
  } catch (e) {
    resultado.value = { tipo: 'danger', texto: e.message }
  } finally {
    exportando.value = false
  }
}
</script>

<template>
  <div class="page">
    <PageHeader
      titulo="Reportes y exportación"
      subtitulo="Descarga los datos capturados para analizarlos o respaldarlos."
    />

    <section v-if="puedeExportar" class="card card-body tarjeta" aria-labelledby="titulo-excel">
      <FileSpreadsheet :size="28" class="icono" aria-hidden="true" />
      <div class="contenido">
        <h2 id="titulo-excel">Exportar registros a Excel</h2>
        <p class="text-muted">
          Un archivo .xlsx con todos los registros del periodo (consumos y residuos): folio, fecha,
          área, cantidad, emisiones, capturista y evidencias.
        </p>

        <div v-if="errorCarga" class="alert alert-danger" role="alert">
          <CircleExclamationPoint :size="18" aria-hidden="true" />
          {{ errorCarga }}
          <button type="button" class="btn btn-secondary btn-sm" @click="cargarPeriodos">
            Reintentar
          </button>
        </div>

        <form v-else class="exportar" novalidate @submit.prevent="exportar">
          <div class="field">
            <label class="label" for="e-periodo">Periodo</label>
            <select
              id="e-periodo"
              v-model="periodoId"
              class="select"
              :disabled="cargando || !periodos.length"
            >
              <option v-if="cargando" value="">Cargando periodos…</option>
              <option v-else-if="!periodos.length" value="">No hay periodos</option>
              <option v-for="p in periodos" :key="p.id" :value="p.id">
                {{ p.nombre }} · {{ ESTADOS_PERIODO[p.estado]?.etiqueta }}
              </option>
            </select>
          </div>
          <button type="submit" class="btn btn-primary" :disabled="exportando || !periodoId">
            {{ exportando ? 'Generando…' : 'Descargar Excel' }}
          </button>
        </form>

        <div v-if="resultado" class="alert" :class="`alert-${resultado.tipo}`" role="status">
          {{ resultado.texto }}
        </div>
      </div>
    </section>

    <section class="card card-body tarjeta" aria-labelledby="titulo-pdf">
      <Construction :size="28" class="icono" aria-hidden="true" />
      <div class="contenido">
        <h2 id="titulo-pdf">Reporte en PDF</h2>
        <p class="text-muted">
          Indicadores, gráficas, huella de carbono y avance de metas (RF20). Esta parte todavía está
          en construcción.
        </p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.tarjeta {
  display: flex;
  gap: var(--space-4);
  align-items: flex-start;
}

.icono {
  flex-shrink: 0;
  color: var(--color-primary);
}

.contenido {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  flex: 1;
}

.exportar {
  display: flex;
  gap: var(--space-3);
  align-items: flex-end;
  flex-wrap: wrap;
}

.exportar .field {
  min-width: 16rem;
}
</style>
