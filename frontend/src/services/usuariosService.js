import { api, ApiError, USE_MOCKS, respuestaMock } from './api'
import { ROLES } from '@/constants/roles'
import { USUARIOS_MOCK } from '@/mocks/usuarios'

/*
 * Usuarios y roles (RF4). Todos los endpoints son solo para el rol administrador.
 *
 * Forma de un usuario:
 *   { "id", "nombre", "correo", "rol", "area", "estado", "fechaAlta", "ultimoAcceso" }
 *   rol:    'administrador' | 'capturista' | 'directivo'
 *   estado: 'activa' | 'inactiva'      ("dar de baja" = dejarla inactiva; no se borra)
 *
 * Errores de validación: 400/409 { "mensaje": "...", "errores": { "<campo>": "..." } }
 * (los recibes en error.datos.errores)
 */

// En modo demo los cambios viven en memoria mientras no recargues la página
let usuariosMock = USUARIOS_MOCK.map((u) => ({ estado: 'activa', ultimoAcceso: null, ...u }))

/**
 * Lista usuarios con filtros opcionales.
 *
 *   GET /api/usuarios?buscar=ana&rol=capturista&estado=activa
 *   200 → [usuario]
 */
export async function listarUsuarios({ buscar, rol, estado } = {}) {
  if (USE_MOCKS) {
    const texto = (buscar ?? '').trim().toLowerCase()
    return respuestaMock(
      usuariosMock.filter(
        (u) =>
          (!rol || u.rol === rol) &&
          (!estado || u.estado === estado) &&
          (!texto ||
            u.nombre.toLowerCase().includes(texto) ||
            u.correo.toLowerCase().includes(texto)),
      ),
    )
  }
  return api.get('/usuarios', { params: { buscar, rol, estado } })
}

/**
 * Roles disponibles.
 *
 *   GET /api/usuarios/roles
 *   200 → [{ "id", "nombre", "descripcion" }]
 */
export async function listarRoles() {
  if (USE_MOCKS) {
    return respuestaMock(Object.values(ROLES).map((nombre, i) => ({ id: i + 1, nombre })))
  }
  return api.get('/usuarios/roles')
}

/**
 * Registra una cuenta nueva (queda activa).
 *
 *   POST /api/usuarios
 *   Body: { "nombre", "correo", "rol", "area", "password" }
 *   201 → usuario
 *   409 → el correo ya está registrado
 */
export async function crearUsuario(datos) {
  if (USE_MOCKS) {
    if (usuariosMock.some((u) => u.correo === datos.correo)) {
      return respuestaMock(null, { error: errorCorreoDuplicado() })
    }
    const nuevo = { id: Date.now(), estado: 'activa', ultimoAcceso: null, ...datos }
    delete nuevo.password
    usuariosMock = [...usuariosMock, nuevo]
    return respuestaMock(nuevo)
  }
  return api.post('/usuarios', datos)
}

/**
 * Modifica una cuenta. Solo se cambian los campos que envíes.
 * El administrador no puede desactivarse ni quitarse el rol a sí mismo (400).
 *
 *   PUT /api/usuarios/:id
 *   Body: { "nombre"?, "correo"?, "rol"?, "area"?, "estado"? }
 *   200 → usuario
 */
export async function actualizarUsuario(idUsuario, datos) {
  if (USE_MOCKS) {
    if (usuariosMock.some((u) => u.correo === datos.correo && u.id !== idUsuario)) {
      return respuestaMock(null, { error: errorCorreoDuplicado() })
    }
    usuariosMock = usuariosMock.map((u) => (u.id === idUsuario ? { ...u, ...datos } : u))
    return respuestaMock(usuariosMock.find((u) => u.id === idUsuario))
  }
  return api.put(`/usuarios/${idUsuario}`, datos)
}

/** Activa ('activa') o da de baja ('inactiva') una cuenta. Al darla de baja se cierran sus sesiones. */
export async function cambiarEstadoUsuario(idUsuario, estado) {
  return actualizarUsuario(idUsuario, { estado })
}

function errorCorreoDuplicado() {
  return new ApiError('El correo ya está registrado.', 409, {
    errores: { correo: 'Ya existe una cuenta con este correo.' },
  })
}
