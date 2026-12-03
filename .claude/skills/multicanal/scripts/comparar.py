# -*- coding: utf-8 -*-
"""Comparación a tres bandas: ficha (lo que debería haber), canal (lo que hay)
y visto (lo que había la última vez que se leyó).

Con solo ficha vs. canal no se sabe quién cambió. Con lo visto sí:

| ficha vs. canal | canal vs. visto | origen        | qué se ofrece           |
|-----------------|-----------------|---------------|-------------------------|
| iguales         | —               | —             | nada                    |
| distintos       | canal cambió    | `canal`       | adoptar (Req. 4.2)      |
| distintos       | canal igual     | `ficha`       | aplicar (Req. 4.1)      |
| distintos       | sin visto       | `desconocido` | preguntar (Req. 8.3)    |

Además salen dos avisos que no son diferencias de dato: el producto falta en
el canal (`falta`) y está activo pero sin piezas (`sin_stock`).

Nada aquí lee la red ni escribe archivos.
"""

from dataclasses import asdict, dataclass

from canales.base import Foto, huella

ORIGENES = ("ficha", "canal", "desconocido")

# Prioridad de los pendientes (Req. 2.3): primero lo que pierde ventas.
PRIORIDAD = {
    "sin_stock": 1,
    "estado": 1,
    "precio": 2,
    "falta": 3,
    "titulo": 4,
    "descripcion": 4,
    "fotos": 4,
}

# Campos de `Foto` que se comparan contra la ficha, en este orden.
CAMPOS_COMPARABLES = ("estado", "precio", "titulo", "huella_descripcion",
                      "fotos")

# `huella_descripcion` es un detalle interno; hacia afuera se llama
# «descripcion».
_NOMBRE = {"huella_descripcion": "descripcion"}


@dataclass
class Diferencia:
    campo: str            # precio, titulo, descripcion, fotos, estado, falta, sin_stock
    ficha: object         # lo que dice la ficha
    en_canal: object      # lo que hay en el canal
    origen: str           # ficha | canal | desconocido
    canal: str = ""
    id_canal: str = ""
    sku: str = ""

    @property
    def prioridad(self) -> int:
        return PRIORIDAD[self.campo]

    def a_dict(self) -> dict:
        d = asdict(self)
        d["prioridad"] = self.prioridad
        return d


def esperado_para(ficha: dict, canal: str) -> dict | None:
    """Lo que la ficha espera ver en `canal`, ya con los valores fijados a
    propósito para ese canal (`precio_canal`, `titulo_canal`). Devuelve None
    si el producto está marcado como «no va en este canal» (Req. 2.5).

    Solo incluye los campos que la ficha conoce: lo que la ficha no dice no se
    compara."""
    conf = ficha.get("canales", {}).get(canal, {})
    if conf.get("no_va"):
        return None
    esp = {"estado": ficha.get("estado", "activo")}
    precio = ficha.get("precio_canal", {}).get(canal, ficha.get("precio"))
    if precio is not None:
        esp["precio"] = float(precio)
    titulo = ficha.get("titulo_canal", {}).get(canal, ficha.get("titulo"))
    if titulo:
        esp["titulo"] = titulo
    desc = ficha.get("descripcion_canal", {}).get(canal,
                                                  ficha.get("descripcion"))
    if desc:
        esp["huella_descripcion"] = huella(desc)
    if conf.get("fotos") is not None:
        esp["fotos"] = list(conf["fotos"])
    return esp


def _igual(campo, a, b) -> bool:
    if campo == "precio":
        if a is None or b is None:
            return a is b
        return abs(float(a) - float(b)) < 0.005
    if campo == "titulo":
        return (a or "").strip() == (b or "").strip()
    return a == b


def comparar(esperado: dict | None, foto: Foto, visto: Foto | None, *,
             canal="", id_canal="", sku="") -> list[Diferencia]:
    """Diferencias entre lo esperado y lo que hay en un canal, con su origen.

    `esperado` sale de `esperado_para`; None = no va en este canal."""
    if esperado is None:
        return []
    ctx = dict(canal=canal, id_canal=id_canal, sku=sku)

    if foto.estado == "no_publicado":
        if esperado.get("estado") == "activo":
            return [Diferencia("falta", "activo", "no_publicado", "ficha",
                               **ctx)]
        return []

    difs = []
    for campo in CAMPOS_COMPARABLES:
        if campo not in esperado:
            continue
        en_ficha, en_canal = esperado[campo], getattr(foto, campo)
        if _igual(campo, en_ficha, en_canal):
            continue
        antes = getattr(visto, campo) if visto is not None else None
        if visto is None or antes is None:
            origen = "desconocido"
        elif _igual(campo, en_canal, antes):
            origen = "ficha"
        else:
            origen = "canal"
        difs.append(Diferencia(_NOMBRE.get(campo, campo), en_ficha, en_canal,
                               origen, **ctx))

    # Activo en el canal y sin una sola pieza (ni en casa ni en Full): pierde
    # ventas aunque todo lo demás cuadre.
    if (foto.estado == "activo" and foto.stock_propio is not None
            and foto.stock_propio <= 0 and not (foto.stock_full or 0)):
        difs.append(Diferencia("sin_stock", None, 0, "canal", **ctx))
    return difs


def pendientes(diferencias: list[Diferencia]) -> list[Diferencia]:
    """Ordenadas por importancia (Req. 2.3), y dentro de cada nivel por
    producto y canal para que se lean agrupadas."""
    return sorted(diferencias, key=lambda d: (d.prioridad, d.sku, d.canal,
                                              d.id_canal))
