"""Error de negocio compartido por todos los módulos.

Lánzalo desde un servicio cuando una regla no se cumple; la API lo convierte en
{"mensaje": "...", "errores": {...}} con el código HTTP indicado (convención del frontend).
"""


class ReglaNegocioError(Exception):
    def __init__(self, mensaje: str, status: int = 400, errores: dict | None = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status = status
        self.errores = errores or {}

    def to_response(self):
        cuerpo = {"mensaje": self.mensaje}
        if self.errores:
            cuerpo["errores"] = self.errores
        return cuerpo, self.status
