<script setup>
/**
 * Pestañas de "Registrar consumo". Inclúyelas debajo del PageHeader en las vistas
 * de electricidad, agua y papel. Las rutas están en router/routes.js.
 */
import { Droplet, FileText, Zap } from '@lucide/vue'

const TIPOS = [
  { ruta: 'consumo-electricidad', etiqueta: 'Electricidad', icono: Zap },
  { ruta: 'consumo-agua', etiqueta: 'Agua', icono: Droplet },
  { ruta: 'consumo-papel', etiqueta: 'Papel', icono: FileText },
]
</script>

<template>
  <nav class="tabs" aria-label="Tipo de consumo">
    <RouterLink v-for="tipo in TIPOS" :key="tipo.ruta" :to="{ name: tipo.ruta }" class="tab">
      <component :is="tipo.icono" :size="16" aria-hidden="true" />
      {{ tipo.etiqueta }}
    </RouterLink>
  </nav>
</template>
