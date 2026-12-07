/**
 * Pantallas internas de la app (las que llevan menú lateral).
 *
 * El menú lateral se construye con ESTA lista, en este orden, mostrando solo
 * las rutas cuyo `meta.roles` incluye el rol del usuario.
 *
 * ¿Vas a hacer una pantalla?
 *   1. Crea tu vista en src/views/<modulo>/<Nombre>View.vue
 *   2. Cambia su `component` aquí abajo por:  () => import('@/views/<modulo>/<Nombre>View.vue')
 */
import {
  Calendar,
  ChartColumn,
  Cloud,
  Download,
  History,
  LayoutGrid,
  Lightbulb,
  List,
  SlidersVertical,
  Target,
  Trash,
  Users,
  Zap,
} from '@lucide/vue'

import { ROLES, TODOS_LOS_ROLES } from '@/constants/roles'

const { ADMIN, CAPTURISTA, DIRECTIVO } = ROLES

// Pantalla temporal para lo que todavía no existe
const EnConstruccion = () => import('@/views/EnConstruccionView.vue')

export const appRoutes = [
  {
    path: 'panel',
    name: 'panel',
    component: () => import('@/views/analitica/PanelView.vue'),
    meta: { title: 'Panel general', icon: LayoutGrid, roles: TODOS_LOS_ROLES },
  },
  {
    path: 'registrar-consumo',
    name: 'registrar-consumo',
    redirect: { name: 'consumo-electricidad' },
    meta: { title: 'Registrar consumo', icon: Zap, roles: [CAPTURISTA] },
    children: [
      {
        path: 'electricidad',
        name: 'consumo-electricidad',
        component: () => import('@/views/captura/RegistrarElectricidadView.vue'),
        meta: { title: 'Registrar consumo eléctrico' },
      },
      {
        path: 'agua',
        name: 'consumo-agua',
        component: () => import('@/views/registros/RegistrarConsumoAguaView.vue'),
        meta: { title: 'Registrar consumo de agua' },
      },
      {
        path: 'papel',
        name: 'consumo-papel',
        component: () => import('@/views/captura/RegistrarPapelView.vue'),
        meta: { title: 'Registrar consumo de papel' },
      },
    ],
  },
  {
    path: 'registrar-residuos',
    name: 'registrar-residuos',
    component: () => import('@/views/captura/RegistrarResiduosView.vue'),
    meta: { title: 'Registrar residuos', icon: Trash, roles: [CAPTURISTA] },
  },
  {
    path: 'mis-registros',
    name: 'mis-registros',
    component: EnConstruccion,
    meta: { title: 'Mis registros', icon: List, roles: [CAPTURISTA] },
  },
  {
    path: 'registros',
    name: 'registros',
    component: () => import('@/views/registros/ConsultarRegistrosView.vue'),
    meta: { title: 'Consultar registros', icon: List, roles: [ADMIN] },
  },
  {
    path: 'historial',
    name: 'historial',
    component: () => import('@/views/historial/HistorialRegistrosView.vue'),
    meta: { title: 'Historial de registros', icon: History, roles: [ADMIN, CAPTURISTA] },
  },
  {
    path: 'huella',
    name: 'huella',
    component: () => import('@/views/analitica/HuellaView.vue'),
    meta: { title: 'Huella de carbono', icon: Cloud, roles: [ADMIN, DIRECTIVO] },
  },
  {
    path: 'comparar',
    name: 'comparar',
    component: () => import('@/views/analitica/CompararView.vue'),
    meta: { title: 'Comparar periodos', icon: ChartColumn, roles: [ADMIN, DIRECTIVO] },
  },
  {
    path: 'metas',
    name: 'metas',
    component: () => import('@/views/metas/MetasView.vue'),
    meta: { title: 'Metas de reducción', icon: Target, roles: [DIRECTIVO] },
  },
  {
    path: 'usuarios',
    name: 'usuarios',
    component: () => import('@/views/usuarios/UsuariosView.vue'),
    meta: { title: 'Usuarios y roles', icon: Users, roles: [ADMIN] },
  },
  {
    path: 'periodos',
    name: 'periodos',
    component: () => import('@/views/periodos/PeriodosView.vue'),
    meta: { title: 'Periodos de registro', icon: Calendar, roles: [ADMIN] },
  },
  {
    path: 'factores',
    name: 'factores',
    component: () => import('@/views/factores/FactoresView.vue'),
    meta: { title: 'Factores de emisión', icon: SlidersVertical, roles: [ADMIN] },
  },
  {
    path: 'historial-factores',
    name: 'historial-factores',
    component: () => import('@/views/factores/HistorialFactoresView.vue'),
    meta: {
      title: 'Historial de factores',
      icon: List,
      roles: [ADMIN],
    },
  },
  {
    path: 'reportes',
    name: 'reportes',
    component: () => import('@/views/reportes/ReportesView.vue'),
    meta: { title: 'Reportes y exportación', icon: Download, roles: [ADMIN, DIRECTIVO] },
  },
  {
    path: 'buenas-practicas',
    name: 'buenas-practicas',
    component: () => import('@/views/analitica/BuenasPracticasView.vue'),
    meta: { title: 'Buenas prácticas', icon: Lightbulb, roles: TODOS_LOS_ROLES },
  },
]
