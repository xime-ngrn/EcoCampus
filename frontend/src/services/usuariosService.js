import { api, USE_MOCKS, respuestaMock } from './api'
import { USUARIOS_MOCK } from '@/mocks/usuarios'

export async function listarUsuarios({ buscar, rol, estado } = {}) {
  if (USE_MOCKS) {
    return respuestaMock(
      USUARIOS_MOCK.filter(
        (u) =>
          (!rol || rol === 'TODOS' || u.rol.toUpperCase() === rol.toUpperCase()) &&
          (!estado || estado === 'TODOS' || (u.estado || 'ACTIVA') === estado) &&
          (!buscar ||
            u.nombre.toLowerCase().includes(buscar.toLowerCase()) ||
            u.correo.toLowerCase().includes(buscar.toLowerCase())),
      ),
    )
  }
  return api.get('/usuarios', { params: { buscar, rol, estado } })
}

export async function crearUsuario(datos) {
  if (USE_MOCKS) {
    return respuestaMock({ id: Date.now(), estado: 'ACTIVA', ...datos })
  }
  return api.post('/usuarios', datos)
}

export async function actualizarUsuario(idUsuario, datos) {
  if (USE_MOCKS) {
    return respuestaMock({ id: idUsuario, ...datos })
  }
  return api.put(`/usuarios/${idUsuario}`, datos)
}

export async function cambiarEstadoUsuario(idUsuario, estado) {
  return actualizarUsuario(idUsuario, { estado })
}
