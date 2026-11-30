#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Arma un clip vertical (reel) para MercadoLibre Clips a partir de un guion
JSON: tomas (video de Gemini Omni o fotos con zoom lento), textos que entran
con «pop» y el cierre de marca con precio y Arepo guiñando.

    python3 reels/reel_ml.py reels/guiones/portacontroles_japandi.json
    python3 reels/reel_ml.py guion.json --cuadro 13.5   # solo un PNG de ese segundo

A diferencia de generadores/, aquí se usa Pillow (los textos) y ffmpeg (el
video): el ffmpeg de esta Mac no trae drawtext.

Formato del guion (rutas relativas al propio JSON o absolutas, ~ permitido):
{
  "salida": "~/Desktop/.../reel.mp4",
  "tomas": [
    {"video": "toma.mp4", "desde": 0, "hasta": 12},
    {"imagen": "foto.jpg", "dur": 3, "zoom": "in"}       # in | out
  ],
  "textos": [
    {"t0": 0.2, "t1": 2.6, "texto": "¿Otra vez perdiste\\nel *control*?",
     "y": 0.30, "tam": 92}                                  # *palabra* = rosa
  ],
  "sello": {"t0": 9.9, "t1": 12, "guino": [10.7, 11.5], "lado": 230, "x": 175, "y": 330},
  "cierre": {...}            # tarjeta con precio: NO para Clips de ML (ver abajo)
}
Un texto con "boton": true va en píldora rosa y late suave.

Reglas de ML para aprobar el video (11-29, Central de aprendizaje): vertical
9:16, video real (no fotos fijas ni animación), sin precios, promociones ni
condiciones de venta (envío gratis incluido), sin contacto ni redes, logo solo
chico en una esquina, nada en las zonas de los botones (abajo y a la derecha),
música propia o sin derechos, el producto igual al de la publicación.
"""

import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ANCHO, ALTO, FPS = 1080, 1920, 30
RAIZ = Path(__file__).resolve().parent.parent
LOGO = RAIZ / "marca" / "logo_oficial.jpg"
FUENTE = "/System/Library/Fonts/Avenir Next.ttc"
PESO = {"heavy": 8, "bold": 0, "demi": 2, "medium": 5, "regular": 7}
CREMA, CARBON, ROSA = (241, 237, 226), (29, 25, 19), (201, 115, 128)
# Ojo de Arepo en el logo de 1024 px (va de perfil, el original no lo dibuja).
OJO = (578, 322)


def fuente(tam, peso="heavy"):
    return ImageFont.truetype(FUENTE, tam, index=PESO[peso])


def ruta(base, p):
    p = Path(p).expanduser()
    return p if p.is_absolute() else (base / p).resolve()


# ---------------------------------------------------------------- animación

def ease_out_back(x, s=1.7):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def ease_out(x):
    return 1 - (1 - x) ** 3


def estado_texto(t, t0, t1, entra=0.32, sale=0.22):
    """(opacidad, escala, desplazamiento y) del texto en el segundo t."""
    if t < t0 or t > t1:
        return 0, 1, 0
    if t < t0 + entra:
        x = (t - t0) / entra
        return min(1, x * 1.6), 0.82 + 0.18 * ease_out_back(x), 40 * (1 - ease_out(x))
    if t > t1 - sale:
        x = (t1 - t) / sale
        return x, 1, 0
    return 1, 1, 0


# ---------------------------------------------------------------- textos

def partes_marcadas(linea):
    """'el *control*' -> [('el ', False), ('control', True)]"""
    trozos, rosa = [], False
    for i, pedazo in enumerate(linea.split("*")):
        if pedazo:
            trozos.append((pedazo, i % 2 == 1))
    return trozos


def etiqueta(texto, tam=88, peso="heavy", fondo=CREMA, color=CARBON, acento=ROSA,
             pad=(44, 26), radio=34, sombra=True):
    """Texto en una etiqueta crema redondeada, centrado por línea. RGBA."""
    f = fuente(tam, peso)
    lineas = texto.split("\n")
    asc, desc = f.getmetrics()
    alto_l = asc + desc
    anchos = [sum(f.getlength(p) for p, _ in partes_marcadas(l)) for l in lineas]
    w = int(max(anchos) + 2 * pad[0])
    h = int(alto_l * len(lineas) + 2 * pad[1] - desc * 0.4)
    m = 30  # margen para la sombra
    im = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
    if sombra:
        s = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(s).rounded_rectangle([m, m + 8, m + w, m + h + 8], radio,
                                            fill=(0, 0, 0, 90))
        im = Image.alpha_composite(im, s.filter(ImageFilter.GaussianBlur(12)))
    d = ImageDraw.Draw(im)
    if fondo is not None:  # None = texto suelto, sin etiqueta
        d.rounded_rectangle([m, m, m + w, m + h], radio, fill=fondo + (255,))
    y = m + pad[1] - desc * 0.2
    for l, aw in zip(lineas, anchos):
        x = m + (w - aw) / 2
        for pedazo, es_rosa in partes_marcadas(l):
            d.text((x, y), pedazo, font=f, fill=acento if es_rosa else color)
            x += f.getlength(pedazo)
        y += alto_l
    return im


def pegar_animado(lienzo, im, cx, cy, opac, escala, dy=0):
    if opac <= 0:
        return
    if abs(escala - 1) > 1e-3:
        im = im.resize((max(1, int(im.width * escala)), max(1, int(im.height * escala))),
                       Image.LANCZOS)
    if opac < 1:
        a = im.getchannel("A").point(lambda v: int(v * opac))
        im = im.copy()
        im.putalpha(a)
    lienzo.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2 + dy)))


# ---------------------------------------------------------------- cierre

def logo_con_ojo(estado, lado):
    s = 3
    im = Image.open(LOGO).convert("RGB").resize((1024 * s, 1024 * s), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    X, Y = OJO[0] * s, OJO[1] * s
    if estado == "abierto":
        d.ellipse([X - 9 * s, Y - 9 * s, X + 9 * s, Y + 9 * s], fill=CARBON)
        d.ellipse([X - 1 * s, Y - 6 * s, X + 4 * s, Y - 1 * s], fill=CREMA)
    else:  # guiño: arco feliz y tres puntitos rosas
        d.arc([X - 18 * s, Y - 7 * s, X + 18 * s, Y + 20 * s], 200, 340,
              fill=CARBON, width=7 * s)
        for dx, dy, r in [(30, -26, 5), (42, -10, 4), (24, -40, 3)]:
            d.ellipse([X + (dx - r) * s, Y + (dy - r) * s, X + (dx + r) * s, Y + (dy + r) * s],
                      fill=ROSA)
    return im.resize((lado, lado), Image.LANCZOS).convert("RGBA")


def sello_redondo(estado, lado):
    """El logo recortado en círculo crema con sombra, para la esquina.

    ML permite un logo «pequeño y discreto en una esquina»; una tarjeta final
    a pantalla completa con precio no pasa la moderación.
    """
    s = 4
    L = lado * s
    logo = logo_con_ojo(estado, int(L * 1.02)).convert("RGB")
    # el sello del logo vive en un círculo centrado un poco abajo del centro
    cx, cy = logo.width / 2, logo.height * 0.535
    r = logo.width * 0.475
    recorte = logo.crop((int(cx - r), int(cy - r), int(cx + r), int(cy + r))).resize((L, L))
    mascara = Image.new("L", (L, L), 0)
    ImageDraw.Draw(mascara).ellipse([0, 0, L - 1, L - 1], fill=255)
    m = 14 * s
    im = Image.new("RGBA", (L + 2 * m, L + 2 * m), (0, 0, 0, 0))
    sombra = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra).ellipse([m, m + 4 * s, m + L, m + L + 4 * s], fill=(0, 0, 0, 110))
    im = Image.alpha_composite(im, sombra.filter(ImageFilter.GaussianBlur(8 * s)))
    fondo = Image.new("RGBA", (L, L), CREMA + (255,))
    fondo.paste(ImageChops.darker(fondo.convert("RGB"), recorte), (0, 0))
    im.paste(fondo, (m, m), mascara)
    return im.resize((im.width // s, im.height // s), Image.LANCZOS)


class Sello:
    """Arepo en la esquina: entra con pop en t0 y guiña en los tiempos dados."""

    def __init__(self, c):
        lado = int(c.get("lado", 230))
        self.im = {e: sello_redondo(e, lado) for e in ("abierto", "guino")}
        self.t0 = float(c.get("t0", 0))
        self.t1 = float(c.get("t1", 1e9))
        g = c.get("guino", [])
        self.guinos = g if isinstance(g, list) else [g]
        self.x, self.y = float(c.get("x", 175)), float(c.get("y", 330))

    def pegar(self, lienzo, t):
        o, e, dy = estado_texto(t, self.t0, self.t1)
        guina = any(g <= t < g + 0.45 for g in self.guinos)
        pegar_animado(lienzo, self.im["guino" if guina else "abierto"], self.x, self.y,
                      o, e, dy)


class Cierre:
    """Tarjeta final crema: logo (con guiño), precio, línea y botón.

    Ojo: ML rechaza precios y condiciones de venta en los videos; para clips
    usar «sello» y un texto de llamado sin precio.
    """

    def __init__(self, c):
        self.c = c
        self.dur = float(c.get("dur", 3.4))
        lado = int(c.get("logo", 720))
        self.logo = {e: logo_con_ojo(e, lado) for e in ("abierto", "guino")}
        self.precio = etiqueta(c.get("precio", ""), tam=150, fondo=None, sombra=False,
                               pad=(10, 0)) if c.get("precio") else None
        self.linea = etiqueta(c.get("linea", ""), tam=50, peso="demi", fondo=None,
                              sombra=False, pad=(10, 0)) if c.get("linea") else None
        self.boton = etiqueta(c.get("boton", ""), tam=64, fondo=ROSA, color=(255, 255, 255),
                              pad=(70, 22), radio=60) if c.get("boton") else None
        self.guino = float(c.get("guino", 1.7))

    def cuadro(self, t):
        im = Image.new("RGBA", (ANCHO, ALTO), CREMA + (255,))
        # logo: crece suave al entrar
        x = min(1, t / 0.5)
        esc = 0.9 + 0.1 * ease_out(x)
        guinando = self.guino <= t < self.guino + 0.45
        # El JPG del logo trae un crema que varía unos tonos: se funde con
        # «el más oscuro de los dos» para que no se note el recuadro.
        capa = Image.new("RGBA", (ANCHO, ALTO), (255, 255, 255, 255))
        pegar_animado(capa, self.logo["guino" if guinando else "abierto"], ANCHO / 2, 600,
                      min(1, t / 0.3), esc)
        im = ImageChops.darker(im.convert("RGB"), capa.convert("RGB")).convert("RGBA")
        for el, cy, t0 in [(self.precio, 1080, 0.35), (self.linea, 1200, 0.55),
                           (self.boton, 1330, 0.75)]:
            if el is not None:
                o, e, dy = estado_texto(t, t0, self.dur + 1)
                if el is self.boton and t > 1.2:  # late suave para llamar al toque
                    e *= 1 + 0.035 * math.sin((t - 1.2) * 2 * math.pi * 1.2)
                pegar_animado(im, el, ANCHO / 2, cy, o, e, dy)
        return im


# ---------------------------------------------------------------- video

def ff(*args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args])
    if r.returncode:
        sys.exit("ffmpeg falló: " + " ".join(args[:6]))


def duracion(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return float(out.stdout.strip())


def tiene_audio(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a",
                          "-show_entries", "stream=index", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True)
    return bool(out.stdout.strip())


VF_9x16 = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,fps=%d,"
           "format=yuv420p" % (ANCHO, ALTO, ANCHO, ALTO, FPS))


def normalizar(toma, base, tmp, i):
    out = tmp / ("toma%02d.mp4" % i)
    if "video" in toma:
        src = ruta(base, toma["video"])
        a, b = float(toma.get("desde", 0)), toma.get("hasta")
        b = float(b) if b is not None else duracion(src)
        entrada = ["-ss", str(a), "-t", str(b - a), "-i", str(src)]
        if tiene_audio(src):
            ff(*entrada, "-vf", VF_9x16, "-c:v", "libx264", "-crf", "16", "-c:a", "aac",
               "-ar", "48000", "-ac", "2", str(out))
        else:
            ff(*entrada, "-f", "lavfi", "-t", str(b - a), "-i", "anullsrc=r=48000:cl=stereo",
               "-map", "0:v", "-map", "1:a", "-vf", VF_9x16, "-c:v", "libx264", "-crf", "16",
               "-c:a", "aac", "-shortest", str(out))
    else:
        src = ruta(base, toma["imagen"])
        dur = float(toma.get("dur", 3))
        n = int(dur * FPS)
        z = "1+0.12*on/%d" % n if toma.get("zoom", "in") == "in" else "1.12-0.12*on/%d" % n
        vf = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
              "zoompan=z='%s':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=%d:s=%dx%d:fps=%d,"
              "format=yuv420p" % (ANCHO * 2, ALTO * 2, ANCHO * 2, ALTO * 2, z, n, ANCHO, ALTO,
                                  FPS))
        ff("-loop", "1", "-i", str(src), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
           "-t", str(dur), "-vf", vf, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
           "-crf", "16", "-c:a", "aac", "-shortest", str(out))
    return out


def armar(guion_ruta, solo_cuadro=None):
    guion_ruta = Path(guion_ruta).resolve()
    base = guion_ruta.parent
    g = json.loads(guion_ruta.read_text(encoding="utf-8"))
    salida = ruta(base, g["salida"])
    salida.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        tomas = [normalizar(t, base, tmp, i) for i, t in enumerate(g["tomas"])]
        lista = tmp / "lista.txt"
        lista.write_text("".join("file '%s'\n" % p for p in tomas))
        cuerpo = tmp / "cuerpo.mp4"
        ff("-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(cuerpo))
        d_cuerpo = duracion(cuerpo)

        cierre = Cierre(g["cierre"]) if g.get("cierre") else None
        d_cierre = cierre.dur if cierre else 0
        fundido = 0.35
        total = d_cuerpo + d_cierre - (fundido if cierre else 0)
        textos = [(t, etiqueta(t["texto"], tam=int(t.get("tam", 88)),
                               fondo=ROSA if t.get("boton") else CREMA,
                               color=(255, 255, 255) if t.get("boton") else CARBON,
                               radio=60 if t.get("boton") else 34))
                  for t in g["textos"]]
        sello = Sello(g["sello"]) if g.get("sello") else None

        def componer(cuadro_base, t):
            im = cuadro_base.convert("RGBA")
            if t < d_cuerpo:
                for spec, et in textos:
                    o, e, dy = estado_texto(t, spec["t0"], spec["t1"])
                    if spec.get("boton") and o == 1:  # late suave para llamar al toque
                        e *= 1 + 0.035 * math.sin((t - spec["t0"]) * 2 * math.pi * 1.2)
                    pegar_animado(im, et, ANCHO / 2, ALTO * float(spec.get("y", 0.3)), o, e, dy)
                if sello:
                    sello.pegar(im, t)
            if cierre and t >= d_cuerpo - fundido:
                tc = t - (d_cuerpo - fundido)
                c = cierre.cuadro(tc)
                a = min(1, tc / fundido)
                im = Image.blend(im, c, a) if a < 1 else c
            return im.convert("RGB")

        if solo_cuadro is not None:
            t = float(solo_cuadro)
            tb = min(t, d_cuerpo - 0.2)
            png = tmp / "c.png"
            ff("-ss", str(tb), "-i", str(cuerpo), "-frames:v", "1", str(png))
            dest = salida.with_name(salida.stem + "_t%04.1f.png" % t)
            componer(Image.open(png), t).save(dest)
            print(dest)
            return

        lector = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(cuerpo), "-f",
                                   "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
        escritor = subprocess.Popen(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (ANCHO, ALTO),
             "-r", str(FPS), "-i", "-", "-i", str(cuerpo),
             "-filter_complex", "[1:a]apad,atrim=0:%.3f,afade=t=out:st=%.3f:d=1.2[a]"
             % (total, max(0, total - 1.2)),
             "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
             str(salida)], stdin=subprocess.PIPE)
        n_total = int(round(total * FPS))
        tam = ANCHO * ALTO * 3
        ultimo = None
        for i in range(n_total):
            t = i / FPS
            crudo = lector.stdout.read(tam) if t < d_cuerpo else b""
            if len(crudo) == tam:
                ultimo = Image.frombytes("RGB", (ANCHO, ALTO), crudo)
            escritor.stdin.write(componer(ultimo, t).tobytes())
        escritor.stdin.close()
        escritor.wait()
        lector.kill()
    print("Listo: %s (%.1f s)" % (salida, total))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("guion")
    ap.add_argument("--cuadro", type=float, help="solo guarda el PNG de ese segundo")
    a = ap.parse_args()
    armar(a.guion, a.cuadro)
