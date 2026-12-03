#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Imágenes fijas para Instagram (feed 4:5 e historias 9:16) con el mismo
estilo de los reels: etiqueta crema con *palabra* en rosa, píldora rosa y el
sello de Arepo en la esquina. Las fotos salen de generadores/fotos_gemini.py
(--aspecto 4:5 o 9:16).

    python3 reels/imagenes_redes.py reels/guiones/redes_ondas.json

Formato del JSON (rutas relativas al JSON o absolutas, ~ permitido):
{
  "carpeta": "~/Desktop/.../redes",          # de dónde se leen y a dónde van
  "piezas": [
    {"foto": "Curvo_feed.jpg", "formato": "feed",       # feed | historia
     "titulo": "Cada cubierto\\n*en su lugar*", "boton": "Con regalo sorpresa",
     "salida": "Curvo_Ondas_feed_post.jpg",
     "tam": 76, "y": 0.11, "foco_y": 0.5}           # opcionales
  ],
  "coleccion": {"fotos": ["a.jpg", "b.jpg", "c.jpg"], "titulo": "Colección *Ondas*",
                "boton": "...", "salida": "coleccion.jpg"}
}
En historias el centro de abajo queda libre para el sticker de enlace.
"""

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reel_ml import CARBON, CREMA, ROSA, etiqueta, ruta, sello_redondo  # noqa: E402

TAMANOS = {"feed": (1080, 1350), "historia": (1080, 1920)}


def llenar(foto, w, h, foco_y=0.5):
    """Recorta la foto al tamaño pedido sin deformar (cover)."""
    im = Image.open(foto).convert("RGB")
    k = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x = (im.width - w) // 2
    y = int((im.height - h) * foco_y)
    return im.crop((x, y, x + w, y + h))


def componer(fondo, titulo, boton=None, formato="feed", tam_titulo=None, y=None):
    """`y`: centro del título como fracción de la altura (por omisión 0.15 feed, 0.19 historia)."""
    w, h = fondo.size
    lienzo = fondo.convert("RGBA")
    tam = tam_titulo or (76 if formato == "feed" else 84)
    eti = etiqueta(titulo, tam=tam)
    cy = int(h * (y or (0.15 if formato == "feed" else 0.19)))
    lienzo.alpha_composite(eti, ((w - eti.width) // 2, cy - eti.height // 2))
    if boton:
        b = etiqueta(boton, tam=46, peso="bold", fondo=ROSA, color=CREMA, acento=CARBON,
                     pad=(40, 20), radio=40)
        by = cy + eti.height // 2 + 10
        lienzo.alpha_composite(b, ((w - b.width) // 2, by))
    s = sello_redondo("abierto", 150 if formato == "feed" else 170)
    # Abajo a la derecha; en historias, arriba del margen que tapa la barra de respuesta.
    lienzo.alpha_composite(s, (w - s.width - 10, h - s.height - (10 if formato == "feed" else 170)))
    return lienzo.convert("RGB")


def coleccion(fotos, titulo, boton, w=1080, h=1350):
    """Tres fotos en columnas con separador crema y el título encima."""
    sep = 10
    cw = (w - 2 * sep) // 3
    lienzo = Image.new("RGB", (w, h), CREMA)
    for i, f in enumerate(fotos):
        lienzo.paste(llenar(f, cw, h, 0.55), (i * (cw + sep), 0))
    d = ImageDraw.Draw(lienzo)
    d.rectangle([0, 0, w, 6], fill=CREMA)
    return componer(lienzo, titulo, boton, "feed", 84)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    cfg_ruta = Path(sys.argv[1]).resolve()
    cfg = json.loads(cfg_ruta.read_text())
    carpeta = ruta(cfg_ruta.parent, cfg["carpeta"])
    salida = carpeta / "listas"
    salida.mkdir(exist_ok=True)
    for p in cfg.get("piezas", []):
        w, h = TAMANOS[p.get("formato", "feed")]
        fondo = llenar(carpeta / p["foto"], w, h, p.get("foco_y", 0.5))
        im = componer(fondo, p["titulo"], p.get("boton"), p.get("formato", "feed"),
                      p.get("tam"), p.get("y"))
        destino = salida / p["salida"]
        im.save(destino, quality=92)
        print(destino)
    c = cfg.get("coleccion")
    if c:
        im = coleccion([carpeta / f for f in c["fotos"]], c["titulo"], c.get("boton"))
        destino = salida / c["salida"]
        im.save(destino, quality=92)
        print(destino)


if __name__ == "__main__":
    main()
