# -*- coding: utf-8 -*-
"""Bitácora: una línea JSON por evento en `~/.catalogo3d/multicanal/
bitacora.jsonl` (Req. 7). Nunca entra al repo.

Dos clases de evento:

- de comando (`cargar`, `estado`, `asociar`…): qué se corrió y su resumen;
- `cambio`: una escritura en un canal, con `plan`, `canal`, `id_canal`,
  `sku`, `campo`, `antes`, `despues`, `resultado` (`ok` | `fallo` |
  `saltado`), `mensaje` y `aprobo` (`usuario` | `regla`).
"""

import time

import privado

ARCHIVO = "bitacora.jsonl"


def _ahora() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def anotar(evento: str, fecha: str = None, **datos) -> dict:
    registro = {"fecha": fecha or _ahora(), "evento": evento, **datos}
    privado.agregar_linea(ARCHIVO, registro)
    return registro


def anotar_cambio(cambio: dict, *, plan: str, resultado: str, mensaje="",
                  aprobo="usuario", fecha: str = None) -> dict:
    return anotar("cambio", fecha=fecha, plan=plan, canal=cambio["canal"],
                  id_canal=cambio["id_canal"], sku=cambio["sku"],
                  campo=cambio["campo"], antes=cambio["antes"],
                  despues=cambio["despues"], resultado=resultado,
                  mensaje=mensaje, aprobo=aprobo)


def leer() -> list[dict]:
    return privado.leer_lineas(ARCHIVO)


def historia(sku: str) -> list[dict]:
    """Eventos de un producto (o de una variante), del más viejo al más
    nuevo. `SR-PC-004` incluye `SR-PC-004-NEG`; `SR-PC-004-NEG` solo esa."""
    def es_de(r):
        s = r.get("sku") or ""
        return s == sku or s.startswith(sku + "-")
    return sorted((r for r in leer() if es_de(r)),
                  key=lambda r: r.get("fecha", ""))
