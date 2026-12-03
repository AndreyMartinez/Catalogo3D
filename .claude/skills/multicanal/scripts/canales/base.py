# -*- coding: utf-8 -*-
"""La interfaz común de los canales (ML, Amazon, Shopify, Instagram).

Cada adaptador traduce su canal a estas cinco piezas:

- `Foto`: lo comparable de una publicación, ya normalizado.
- `Venta`: una línea de pedido, para descontar stock.
- `Cambio`: una escritura atómica (un campo de una publicación).
- `Resultado`: lo que pasó al aplicar un cambio.
- `Canal`: leer, ventas desde un cursor, aplicar, respaldar.

Nada aquí habla con la red.
"""

import hashlib
import re
from dataclasses import asdict, dataclass, field
from typing import Any

ESTADOS = ("activo", "pausado", "borrador", "no_publicado")

# Campos que un `Cambio` puede tocar. No hay «borrar» a propósito (Req. 8.1).
CAMPOS = ("precio", "titulo", "descripcion", "fotos", "estado",
          "stock_propio", "publicar", "inventario_seguido")


def huella(texto: str | None) -> str:
    """md5 del texto normalizado (minúsculas, espacios colapsados), para
    comparar descripciones sin guardarlas completas."""
    limpio = re.sub(r"\s+", " ", (texto or "")).strip().lower()
    return hashlib.md5(limpio.encode("utf-8")).hexdigest()


@dataclass
class Foto:
    titulo: str | None = None
    precio: float | None = None
    estado: str = "no_publicado"
    stock_propio: int | None = None
    stock_full: int | None = None
    fotos: list = field(default_factory=list)
    huella_descripcion: str | None = None
    extra: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.estado not in ESTADOS:
            raise ValueError(f"estado desconocido: {self.estado}")

    def a_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict) -> "Foto":
        return cls(**d)


@dataclass
class Venta:
    canal: str
    pedido: str
    id_canal: str
    cantidad: int
    fecha: str
    desde_full: bool = False
    variacion: str | None = None

    def a_dict(self) -> dict:
        return asdict(self)


@dataclass
class Cambio:
    canal: str
    id_canal: str
    sku: str
    campo: str
    antes: Any
    despues: Any

    def __post_init__(self):
        if self.campo not in CAMPOS:
            raise ValueError(f"campo no permitido en un cambio: {self.campo}")

    def a_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict) -> "Cambio":
        return cls(**d)


@dataclass
class Resultado:
    ok: bool
    mensaje: str = ""
    crudo: Any = None
    # True = no se escribió aquí: quedó listo para hacerse a mano o en el
    # chat (Shopify en modo conector). `crudo` lleva lo que hay que correr.
    pendiente: bool = False

    def a_dict(self) -> dict:
        return asdict(self)


class Canal:
    """Lo que todo adaptador implementa. Los métodos de escritura solo los
    llama `planes.aplicar`, después del «sí»."""

    nombre = "base"

    def disponible(self) -> tuple[bool, str]:
        """(True, "") si se puede leer; si no, (False, motivo legible)."""
        raise NotImplementedError

    def leer(self, ids: list[str]) -> dict[str, Foto]:
        """Estado actual de cada id de canal. Un id que no existe en el canal
        vuelve como `Foto(estado="no_publicado")`."""
        raise NotImplementedError

    def ventas_desde(self, cursor) -> tuple[list[Venta], Any]:
        """Ventas nuevas desde `cursor` (None = desde el principio) y el
        cursor nuevo."""
        raise NotImplementedError

    def aplicar(self, cambio: Cambio) -> Resultado:
        """Una escritura atómica."""
        raise NotImplementedError

    def respaldar(self, ids: list[str]) -> dict:
        """Estado crudo previo de cada id, tal como lo da el canal."""
        raise NotImplementedError
