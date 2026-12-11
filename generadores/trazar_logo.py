#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contornos de un logo a partir de un PNG plano (logo oscuro sobre fondo claro).

    python3 trazar_logo.py logo.png --salida logo_contornos.json
    python3 trazar_logo.py logo.png --salida ... --umbral 0.5 --tolerancia 0.25

Lee el PNG sin bibliotecas (zlib + filtros), saca la «tinta» de cada píxel
(qué tan lejos está del fondo), la pasa por marching squares con el cruce
interpolado —el borde sale entre píxeles, no en escalera— y simplifica cada
contorno con Douglas-Peucker. Los contornos se agrupan en piezas (exterior,
huecos) por anidamiento.

El .json sale con el mismo formato que usa `esfera_navidena.logo_contornos`:
{"piezas": [[exterior, [hueco, ...]], ...]}, en px con y hacia arriba. Los
logos de clientes no van al repo (es público): guardar el .json fuera.

Solo biblioteca estándar.
"""

import argparse
import json
import math
import struct
import sys
import zlib
from pathlib import Path


# ─── PNG ───────────────────────────────────────────────────────────────────

def leer_png(ruta):
    """(ancho, alto, filas) con cada fila como lista de (r, g, b, a) 0–255.
    8 bits por canal; gris, gris+alfa, RGB, RGBA y paleta; sin entrelazado."""
    datos = Path(ruta).read_bytes()
    if datos[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit("No es un PNG: %s" % ruta)
    i, idat, paleta, trns = 8, b"", None, None
    while i < len(datos):
        largo, tipo = struct.unpack(">I4s", datos[i:i + 8])
        cuerpo = datos[i + 8:i + 8 + largo]
        if tipo == b"IHDR":
            w, h, bits, color, _, _, entrelazado = struct.unpack(">IIBBBBB", cuerpo)
        elif tipo == b"PLTE":
            paleta = [tuple(cuerpo[k:k + 3]) for k in range(0, len(cuerpo), 3)]
        elif tipo == b"tRNS":
            trns = cuerpo
        elif tipo == b"IDAT":
            idat += cuerpo
        i += 12 + largo
    if bits != 8 or entrelazado:
        sys.exit("PNG no soportado (bits=%d, entrelazado=%d)" % (bits, entrelazado))
    canales = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    crudo = zlib.decompress(idat)
    paso = w * canales
    filas, previa, k = [], bytearray(paso), 0
    for _ in range(h):
        filtro, linea = crudo[k], bytearray(crudo[k + 1:k + 1 + paso])
        k += 1 + paso
        for x in range(paso):
            a = linea[x - canales] if x >= canales else 0
            b = previa[x]
            c = previa[x - canales] if x >= canales else 0
            if filtro == 1:
                linea[x] = (linea[x] + a) & 255
            elif filtro == 2:
                linea[x] = (linea[x] + b) & 255
            elif filtro == 3:
                linea[x] = (linea[x] + (a + b) // 2) & 255
            elif filtro == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                linea[x] = (linea[x] + pr) & 255
        previa = linea
        fila = []
        for x in range(w):
            q = linea[x * canales:(x + 1) * canales]
            if color == 0:
                fila.append((q[0], q[0], q[0], 255))
            elif color == 4:
                fila.append((q[0], q[0], q[0], q[1]))
            elif color == 2:
                fila.append((q[0], q[1], q[2], 255))
            elif color == 6:
                fila.append(tuple(q))
            else:
                r, g, b_ = paleta[q[0]]
                al = trns[q[0]] if trns and q[0] < len(trns) else 255
                fila.append((r, g, b_, al))
        filas.append(fila)
    return w, h, filas


def tinta(filas):
    """0 = fondo (blanco o transparente), 1 = tinta plena. Se mide como
    oscuridad sobre fondo blanco (el alfa compone contra blanco)."""
    salida = []
    for fila in filas:
        s = []
        for r, g, b, a in fila:
            al = a / 255.0
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            lum = lum * al + (1 - al)
            s.append(1.0 - lum)
        salida.append(s)
    # Normalizar: la tinta más oscura del logo vale 1.
    tope = max(max(f) for f in salida) or 1.0
    return [[v / tope for v in f] for f in salida]


# ─── Marching squares ──────────────────────────────────────────────────────

def contornos(campo, umbral):
    """Contornos cerrados de campo = umbral (tinta adentro), en coordenadas
    de píxel (x, y con y hacia abajo). Se rodea el campo con un marco de
    fondo para que todo cierre."""
    h, w = len(campo), len(campo[0])
    v = lambda x, y: campo[y][x] if 0 <= x < w and 0 <= y < h else 0.0

    def cruce(x0, y0, x1, y1):
        a, b = v(x0, y0), v(x1, y1)
        t = (umbral - a) / (b - a) if b != a else 0.5
        return (x0 + t * (x1 - x0), y0 + t * (y1 - y0))

    # Cada celda (x, y) va de los centros de píxel (x, y) a (x+1, y+1).
    # Aristas: arriba (x,y)-(x+1,y), derecha, abajo, izquierda.
    siguiente = {}
    for y in range(-1, h):
        for x in range(-1, w):
            c = [v(x, y) >= umbral, v(x + 1, y) >= umbral,
                 v(x + 1, y + 1) >= umbral, v(x, y + 1) >= umbral]
            idx = c[0] * 8 + c[1] * 4 + c[2] * 2 + c[3]
            if idx in (0, 15):
                continue
            ar = ("h", x, y)
            de = ("v", x + 1, y)
            ab = ("h", x, y + 1)
            iz = ("v", x, y)
            # Segmentos orientados con la tinta a la izquierda (y hacia abajo
            # en píxeles: al voltear y queda antihorario el exterior).
            tabla = {
                1: [(ab, iz)], 2: [(de, ab)], 3: [(de, iz)], 4: [(ar, de)],
                6: [(ar, ab)], 7: [(ar, iz)], 8: [(iz, ar)], 9: [(ab, ar)],
                11: [(de, ar)], 12: [(iz, de)], 13: [(ab, de)], 14: [(iz, ab)],
            }
            if idx in (5, 10):
                centro = (v(x, y) + v(x + 1, y) + v(x + 1, y + 1) + v(x, y + 1)) / 4 >= umbral
                if idx == 5:
                    segs = [(ar, iz), (ab, de)] if centro else [(ar, de), (ab, iz)]
                else:
                    segs = [(iz, ar), (de, ab)] if centro else [(iz, ab), (de, ar)]
            else:
                segs = tabla[idx]
            for a, b in segs:
                siguiente[a] = b

    def punto(arista):
        t, x, y = arista
        return cruce(x, y, x + 1, y) if t == "h" else cruce(x, y, x, y + 1)

    vistos, salida = set(), []
    for inicio in list(siguiente):
        if inicio in vistos:
            continue
        lazo, a = [], inicio
        while a not in vistos and a in siguiente:
            vistos.add(a)
            lazo.append(punto(a))
            a = siguiente[a]
        if len(lazo) >= 3:
            salida.append(lazo)
    return salida


def area(c):
    return sum(c[i][0] * c[i - 1][1] - c[i - 1][0] * c[i][1] for i in range(len(c))) / 2


def _dp(pts, tol):
    if len(pts) < 3:
        return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    dx, dy = bx - ax, by - ay
    largo = math.hypot(dx, dy) or 1e-12
    peor, idx = -1.0, 0
    for i in range(1, len(pts) - 1):
        d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / largo
        if d > peor:
            peor, idx = d, i
    if peor <= tol:
        return [pts[0], pts[-1]]
    return _dp(pts[:idx + 1], tol)[:-1] + _dp(pts[idx:], tol)


def simplificar(c, tol):
    """Douglas-Peucker sobre el lazo cerrado, partido en el punto más lejano
    del primero."""
    lejos = max(range(len(c)), key=lambda i: (c[i][0] - c[0][0]) ** 2 + (c[i][1] - c[0][1]) ** 2)
    a = _dp(c[:lejos + 1], tol)
    b = _dp(c[lejos:] + [c[0]], tol)
    return a[:-1] + b[:-1]


def dentro(c, q):
    x, y, d = q[0], q[1], False
    for i in range(len(c)):
        (ax, ay), (bx, by) = c[i - 1], c[i]
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
            d = not d
    return d


def agrupar(lazos):
    """[(exterior, [huecos])] por profundidad de anidamiento (par = tinta)."""
    prof = [sum(dentro(o, c[0]) for j, o in enumerate(lazos) if j != i)
            for i, c in enumerate(lazos)]
    piezas = []
    for i, c in enumerate(lazos):
        if prof[i] % 2:
            continue
        huecos = [h for j, h in enumerate(lazos)
                  if prof[j] == prof[i] + 1 and dentro(c, h[0])]
        piezas.append((c, huecos))
    return piezas


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("png")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--umbral", type=float, default=0.5)
    ap.add_argument("--tolerancia", type=float, default=0.2, help="px, Douglas-Peucker")
    ap.add_argument("--area-minima", type=float, default=4.0, help="px², quita motas")
    a = ap.parse_args()

    w, h, filas = leer_png(a.png)
    lazos = [c for c in contornos(tinta(filas), a.umbral) if abs(area(c)) >= a.area_minima]
    lazos = [simplificar(c, a.tolerancia) for c in lazos]
    # y hacia arriba.
    lazos = [[(x, h - y) for x, y in c] for c in lazos]
    piezas = agrupar(lazos)
    Path(a.salida).expanduser().write_text(json.dumps(
        {"fuente": Path(a.png).name, "px": [w, h], "umbral": a.umbral,
         "piezas": [[[[round(x, 3), round(y, 3)] for x, y in e],
                     [[[round(x, 3), round(y, 3)] for x, y in hh] for hh in hs]]
                    for e, hs in piezas]}))
    print("%d piezas, %d contornos, %d puntos → %s" % (
        len(piezas), len(lazos), sum(len(c) for c in lazos), a.salida))


if __name__ == "__main__":
    main()
