<script setup>
/**
 * Tabla editable del inventario de equipos para la estimación proxy (RF8).
 * Cada fila calcula:  cantidad × potencia (W) × horas/día × días / 1,000 = kWh
 *
 *   <InventarioEquipos
 *     v-model="form.equipos"        ← filas creadas con crearEquipo() (utils/electricidad.js)
 *     :errores="erroresPorFila"     ← [{ campo: 'mensaje' }, ...] en el mismo orden que las filas
 *     :mostrar-errores="intentado"
 *     :dias-por-defecto="22"
 *     :dias-max="31"
 *   />
 *
 * El arreglo pertenece al padre (v-model): aquí se editan sus filas directamente.
 */
import { computed, nextTick } from 'vue'
import { Plus, X } from '@lucide/vue'

import { EQUIPOS_ELECTRICOS, LIMITES_ELECTRICIDAD as LIMITES } from '@/constants/electricidad'
import { crearEquipo, kwhDeEquipo, kwhEstimado } from '@/utils/electricidad'
import { formatearCantidad } from '@/utils/format'

const equipos = defineModel({ type: Array, required: true })

const props = defineProps({
  errores: { type: Array, default: () => [] },
  mostrarErrores: { type: Boolean, default: false },
  diasPorDefecto: { type: Number, default: null },
  diasMax: { type: Number, default: 31 },
})

const total = computed(() => kwhEstimado(equipos.value))

// "Fila 2: la potencia debe ser mayor a 0…; las horas por día…"
const mensajes = computed(() => {
  if (!props.mostrarErrores) return []
  return props.errores.flatMap((errores, i) => {
    const textos = Object.values(errores)
    return textos.length ? [`Fila ${i + 1}: ${textos.join('; ')}.`] : []
  })
})

function invalido(indice, campo) {
  return props.mostrarErrores && Boolean(props.errores[indice]?.[campo])
}

// Al elegir un tipo, sugiere su potencia típica (el capturista puede cambiarla)
function alCambiarTipo(equipo) {
  const sugerido = EQUIPOS_ELECTRICOS.find((e) => e.id === equipo.tipo)
  if (sugerido?.potenciaW) equipo.potenciaW = sugerido.potenciaW
  if (equipo.tipo !== 'otro') equipo.descripcion = ''
}

async function agregar() {
  const nuevo = crearEquipo(props.diasPorDefecto)
  equipos.value.push(nuevo)
  await nextTick()
  document.getElementById(`equipo-${nuevo.uid}-tipo`)?.focus()
}

function quitar(indice) {
  equipos.value.splice(indice, 1)
}
</script>

<template>
  <div class="inventario">
    <div class="table-wrapper">
      <table class="table">
        <caption class="sr-only">
          Inventario de equipos del área
        </caption>
        <thead>
          <tr>
            <th scope="col">Equipo</th>
            <th scope="col" class="num">Cantidad</th>
            <th scope="col" class="num">Potencia (W)</th>
            <th scope="col" class="num">Horas/día</th>
            <th scope="col" class="num">Días</th>
            <th scope="col" class="num">kWh</th>
            <th scope="col"><span class="sr-only">Quitar</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(equipo, i) in equipos" :key="equipo.uid">
            <td class="col-equipo">
              <select
                :id="`equipo-${equipo.uid}-tipo`"
                v-model="equipo.tipo"
                class="select"
                :aria-label="`Tipo de equipo, fila ${i + 1}`"
                :aria-invalid="invalido(i, 'tipo')"
                @change="alCambiarTipo(equipo)"
              >
                <option value="" disabled>Selecciona…</option>
                <option v-for="opcion in EQUIPOS_ELECTRICOS" :key="opcion.id" :value="opcion.id">
                  {{ opcion.nombre }}
                </option>
              </select>
              <input
                v-if="equipo.tipo === 'otro'"
                v-model="equipo.descripcion"
                class="input descripcion"
                maxlength="80"
                placeholder="¿Qué equipo es?"
                :aria-label="`Descripción del equipo, fila ${i + 1}`"
                :aria-invalid="invalido(i, 'descripcion')"
              />
            </td>
            <td>
              <input
                v-model.number="equipo.cantidad"
                type="number"
                min="1"
                :max="LIMITES.cantidadMax"
                step="1"
                inputmode="numeric"
                class="input input-num w-sm"
                :aria-label="`Cantidad, fila ${i + 1}`"
                :aria-invalid="invalido(i, 'cantidad')"
              />
            </td>
            <td>
              <input
                v-model.number="equipo.potenciaW"
                type="number"
                min="0"
                step="any"
                inputmode="decimal"
                class="input input-num w-md"
                :aria-label="`Potencia en watts, fila ${i + 1}`"
                :aria-invalid="invalido(i, 'potenciaW')"
              />
            </td>
            <td>
              <input
                v-model.number="equipo.horasDia"
                type="number"
                min="0"
                :max="LIMITES.horasMax"
                step="any"
                inputmode="decimal"
                class="input input-num w-sm"
                :aria-label="`Horas de uso por día, fila ${i + 1}`"
                :aria-invalid="invalido(i, 'horasDia')"
              />
            </td>
            <td>
              <input
                v-model.number="equipo.dias"
                type="number"
                min="1"
                :max="diasMax"
                step="1"
                inputmode="numeric"
                class="input input-num w-sm"
                :aria-label="`Días de uso, fila ${i + 1}`"
                :aria-invalid="invalido(i, 'dias')"
              />
            </td>
            <td class="num kwh">{{ formatearCantidad(kwhDeEquipo(equipo)) }}</td>
            <td>
              <button
                type="button"
                class="btn-icon"
                :disabled="equipos.length === 1"
                :aria-label="`Quitar fila ${i + 1}`"
                title="Quitar"
                @click="quitar(i)"
              >
                <X :size="16" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="inventario-pie">
      <button
        type="button"
        class="btn btn-secondary btn-sm"
        :disabled="equipos.length >= LIMITES.equiposMax"
        @click="agregar"
      >
        <Plus :size="16" aria-hidden="true" />
        Agregar equipo
      </button>
      <p>
        Total estimado: <strong>{{ formatearCantidad(total) }} kWh</strong>
      </p>
    </div>

    <ul v-if="mensajes.length" role="list" class="inventario-errores">
      <li v-for="mensaje in mensajes" :key="mensaje">{{ mensaje }}</li>
    </ul>
  </div>
</template>

<style scoped>
/* Celdas más compactas que la tabla estándar para que quepan los inputs */
.table th,
.table td {
  padding: 10px var(--space-2);
}

.table th:first-child,
.table td:first-child {
  padding-left: var(--space-5);
}

.table th:last-child,
.table td:last-child {
  padding-right: var(--space-4);
}

.col-equipo {
  min-width: 210px;
}

.descripcion {
  margin-top: 6px;
}

.w-sm {
  width: 76px;
}

.w-md {
  width: 92px;
}

.kwh {
  min-width: 64px;
  font-weight: 600;
}

.inventario-pie {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-4) var(--space-5);
  font-size: var(--text-sm);
}

.inventario-errores {
  display: grid;
  gap: var(--space-1);
  margin: 0 var(--space-5) var(--space-4);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-md);
  background: var(--color-danger-bg);
  font-size: var(--text-xs);
  color: var(--color-danger);
}
</style>
