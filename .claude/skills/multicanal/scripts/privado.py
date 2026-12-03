#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dónde viven los datos de la sincronización multicanal y cómo se guardan.

Todo lo que este skill escribe —catálogo maestro, última lectura de cada
canal, planes, respaldos, bitácora— va a `~/.catalogo3d/multicanal/`:
carpeta 700, archivos 600. El repo es público, así que este módulo se niega a
escribir dentro de cualquier checkout de git.

La carpeta se calcula en cada llamada (no al importar) para que las pruebas
puedan apuntar `HOME` a una carpeta temporal.
"""

import json
import os
import tempfile
from pathlib import Path

SUBCARPETA = ("multicanal",)


class ErrorPrivado(Exception):
    """Ruta no permitida para datos privados."""


def carpeta() -> Path:
    """`~/.catalogo3d/multicanal/`, creada con permisos 700 si falta."""
    base = Path.home() / ".catalogo3d"
    ruta = base.joinpath(*SUBCARPETA)
    for nivel in (base, ruta):
        nivel.mkdir(mode=0o700, exist_ok=True)
        os.chmod(nivel, 0o700)
    return ruta


def _dentro_de_un_repo(ruta: Path) -> Path | None:
    """Devuelve la raíz del checkout de git que contiene `ruta`, si hay."""
    for nivel in (ruta, *ruta.parents):
        if (nivel / ".git").exists():
            return nivel
    return None


def resolver(nombre) -> Path:
    """Convierte un nombre relativo («catalogo.json», «planes/x.json») en una
    ruta dentro de la carpeta privada. Rechaza rutas que se salgan de ella o
    que caigan dentro de un repo."""
    raiz = carpeta().resolve()
    ruta = Path(nombre)
    ruta = (ruta if ruta.is_absolute() else raiz / ruta).resolve()
    if ruta != raiz and raiz not in ruta.parents:
        raise ErrorPrivado(f"{ruta} está fuera de {raiz}")
    repo = _dentro_de_un_repo(ruta.parent)
    if repo is not None:
        raise ErrorPrivado(f"{ruta} cae dentro del repo {repo}; "
                           "los datos privados no se versionan")
    return ruta


def _escribir_atomico(ruta: Path, texto: str):
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=f".{ruta.name}.",
                               suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
        os.chmod(tmp, 0o600)
        os.replace(tmp, ruta)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def guardar_json(nombre, datos) -> Path:
    """Guarda `datos` como JSON legible, en 600 y de forma atómica: o queda el
    archivo nuevo completo o el anterior intacto."""
    ruta = resolver(nombre)
    _escribir_atomico(ruta, json.dumps(datos, ensure_ascii=False, indent=2)
                      + "\n")
    return ruta


def leer_json(nombre, defecto=None):
    """Lee un JSON privado; si no existe devuelve `defecto`."""
    ruta = resolver(nombre)
    if not ruta.exists():
        return defecto
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def agregar_linea(nombre, registro: dict) -> Path:
    """Agrega una línea JSON al final (bitácora). El archivo nace en 600."""
    ruta = resolver(nombre)
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    os.chmod(ruta, 0o600)
    return ruta


def leer_lineas(nombre) -> list:
    """Todas las líneas JSON de un archivo de bitácora (vacío si no existe)."""
    ruta = resolver(nombre)
    if not ruta.exists():
        return []
    with open(ruta, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]
