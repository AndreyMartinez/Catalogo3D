# -*- coding: utf-8 -*-
"""Un canal en memoria para las pruebas: sin red, configurable.

    c = CanalFalso("ml", {"MLM1": Foto(titulo="A", precio=219, estado="activo")})
    c.fallar.add("MLM1")      # la próxima escritura a MLM1 falla
    c.caido = True            # disponible() devuelve (False, ...)
"""

import copy

from .base import Canal, Cambio, Foto, Resultado, Venta, huella


class CanalFalso(Canal):

    def __init__(self, nombre="falso", fotos=None, ventas=None):
        self.nombre = nombre
        self.fotos: dict[str, Foto] = dict(fotos or {})
        self.ventas: list[Venta] = list(ventas or [])
        self.fallar: set[str] = set()
        self.caido = False
        self.escrituras: list[Cambio] = []

    def disponible(self):
        return (False, "canal falso caído") if self.caido else (True, "")

    def leer(self, ids):
        if self.caido:
            raise ConnectionError("canal falso caído")
        return {i: copy.deepcopy(self.fotos.get(i, Foto())) for i in ids}

    def ventas_desde(self, cursor):
        inicio = cursor or 0
        return list(self.ventas[inicio:]), len(self.ventas)

    def aplicar(self, cambio: Cambio):
        if self.caido:
            return Resultado(False, "canal falso caído")
        if cambio.id_canal in self.fallar:
            return Resultado(False, f"falla forzada en {cambio.id_canal}")
        foto = self.fotos.setdefault(cambio.id_canal, Foto())
        if cambio.campo == "publicar":
            foto.estado = "activo"
        elif cambio.campo == "descripcion":
            foto.huella_descripcion = huella(cambio.despues)
        elif cambio.campo == "inventario_seguido":
            foto.extra["inventario_seguido"] = bool(cambio.despues)
        else:
            setattr(foto, cambio.campo, copy.deepcopy(cambio.despues))
        self.escrituras.append(cambio)
        return Resultado(True, "ok")

    def respaldar(self, ids):
        return {i: self.fotos[i].a_dict() for i in ids if i in self.fotos}
