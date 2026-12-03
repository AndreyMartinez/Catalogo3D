# -*- coding: utf-8 -*-
"""Adaptador de Instagram (@somossaviaraiz), manual.

No hay API: la Graph API pide una cuenta Empresa ligada a una página de
Facebook. Por eso este canal no lee ni publica en Instagram. Lo que sabe de
él sale del registro de contenido (`~/.catalogo3d/multicanal/contenido.json`):
qué pieza se preparó y cuál se marcó como subida, y con qué enlace.

El id de canal es el id de la pieza de contenido. `aplicar` llega con el
registro de contenido (tarea 11) y solo prepara la carpeta para subir a mano.
"""

import privado

from .base import Canal, Foto

# Estado del destino «instagram» de una pieza → estado comparable.
ESTADO_CONTENIDO = {"subido": "activo", "aprobado": "activo",
                    "en_revision": "activo", "preparado": "borrador",
                    "pendiente": "no_publicado", "rechazado": "pausado"}


class CanalInstagram(Canal):

    nombre = "instagram"

    def disponible(self):
        return False, "manual"

    def leer(self, ids):
        registro = privado.leer_json("contenido.json", {}) or {}
        piezas = registro.get("piezas", {})
        salida = {}
        for i in ids:
            destino = ((piezas.get(i) or {}).get("destinos") or {}).get(
                "instagram") or {}
            salida[i] = Foto(
                estado=ESTADO_CONTENIDO.get(destino.get("estado"),
                                            "no_publicado"),
                extra={"url": destino.get("url"),
                       "fecha": destino.get("fecha")})
        return salida

    def ventas_desde(self, cursor):
        return [], cursor
