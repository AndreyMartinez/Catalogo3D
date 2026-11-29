#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Portacelular llavero plegable con el logo de Stratboost.

Sale del «SOPORTE JESUS OBEJA» (11-25): una barra de 76 × 30 × 11.8 mm con
un gancho en una punta y una aleta que se abre a 30°. El celular se para en
el gancho y se recarga en la aleta. Todo el mecanismo es un perfil 2D
extruido a lo ancho, así que se imprime de lado, con la bisagra ya armada.

Medido del original y cambiado en dos cosas:

  · la cuna del perno abraza 166° en el original: la aleta se sale si se
    jala. Aquí abraza ~250°, con el hueco justo para que pase el cuello de
    la aleta entre cerrada y abierta, y un collar en el perno (con su ranura
    en el cuerpo) que impide que la aleta se deslice de lado.
  · el logo va incrustado a ras, a color, en la misma impresión: la palabra
    «Stratboost» (Strat azul, boost gris, Helvetica Bold como en el SVG de
    la marca) a todo lo largo del reverso, y al frente de la aleta un escudo
    con una flecha que sube — «impulsa seguros» — en el azul de la marca.

    python3 portacelular_llavero.py --salida /ruta            # STL + PNG
    python3 portacelular_llavero.py --salida /ruta --3mf      # además el .3mf
    python3 portacelular_llavero.py --salida /ruta --esquema gris    # negro + gris
    python3 portacelular_llavero.py --salida /ruta --esquema negro   # grabado

Ejes de impresión: X a lo largo, Y el grueso (perfil en el plato), Z el
ancho de 30 mm. La argolla entra por la cara de arriba (Z = 30) junto a la
punta del bloque y sale por la punta.
"""

import argparse
import json
import math
import struct
import sys
import zipfile
from pathlib import Path

GEN = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN))

from nucleo import exportar, malla as M, render   # noqa: E402
import precheck                                    # noqa: E402

DENSIDAD = 1.24          # g/cm³, PLA
FUENTE = Path("/System/Library/Fonts/Helvetica.ttc")
ESTILO = "Helvetica Bold"

# Qué extrusor lleva cada parte y de qué color es cada extrusor. «marca» es
# el logo tal cual (stratboost-logo.svg) sobre blanco; «gris» sirve con dos
# filamentos (cuerpo negro, logo gris); «negro», con uno solo: no hay partes
# de color, el logo queda grabado `grabado` mm y se puede rellenar con
# marcador de pintura.
ESQUEMAS = {
    "marca": ({"Cuerpo": 1, "Aleta": 1, "Strat": 2, "boost": 3, "Escudo": 2},
              {1: "#FFFFFF", 2: "#4E80BD", 3: "#A6A6A6"}),
    "gris": ({"Cuerpo": 1, "Aleta": 1, "Strat": 2, "boost": 2, "Escudo": 2},
             {1: "#2B2B2B", 2: "#A6A6A6"}),
    "negro": ({"Cuerpo": 1, "Aleta": 1}, {1: "#2B2B2B"}),
}

P = {
    # Barra
    "largo": 76.0,
    "ancho": 30.0,           # lo que se extruye (Z al imprimir)
    "alto": 11.8,            # grueso cerrado
    "losa": 3.8,             # piso bajo la aleta
    "gancho": 6.9,           # ancho del gancho
    "r_ext": 4.0,            # esquinas de las puntas
    "r_int": 3.0,            # rincón del gancho
    # Bisagra
    "eje": (45.9, 6.2),      # centro del perno en el perfil
    "perno": 3.5,
    "holgura": 0.3,
    "cuello_abajo": 2.0,     # cuello de la aleta, medido desde el eje
    "cuello_arriba": 2.4,
    "codo": (4.0, 7.0),      # donde el cuello engorda al grueso de la aleta
    "aleta_largo": 38.3,     # del eje a la punta
    "abierta": 30.0,         # grados sobre la horizontal
    "collar": 4.3,           # radio del collar del perno
    "collar_z": (3.8, 6.6),  # tramo del ancho con collar
    "ranura_z": (3.4, 7.0),  # su ranura en el cuerpo (0.4 de aire arriba y abajo)
    # Argolla: hoyo vertical desde la cara de arriba y túnel a la punta
    "argolla_u": 70.5,
    "argolla_r": 2.0,
    "argolla_z": 22.6,       # fondo del hoyo = piso del túnel
    "tunel_alto": 4.0,
    # Incrustaciones
    "incrustacion": 0.8,     # hondura del color
    "grabado": 1.0,          # hondura del logo cuando va en un solo color
    "logo_ancho": 62.0,
    "logo_espaciado": -3.0 / 132.0,   # letter-spacing del SVG, en em
    "frente": (9.0, 33.0),   # tramo de la aleta (desde el eje) con piel
    "escudo_s": 20.75,       # centro del escudo sobre la aleta
}


# ─── Letras: lector mínimo de TrueType ─────────────────────────────────────

class Fuente:
    """Lo justo de un .ttf/.ttc para sacar contornos: cmap 4, loca, glyf,
    hmtx. Solo glifos simples (los de «Stratboost» lo son)."""

    def __init__(self, ruta, nombre):
        d = Path(ruta).read_bytes()
        inicios = [0]
        if d[:4] == b"ttcf":
            n = struct.unpack(">I", d[8:12])[0]
            inicios = struct.unpack(">%dI" % n, d[12:12 + 4 * n])
        for ini in inicios:
            tablas = self._tablas(d, ini)
            if self._nombre(d, tablas) == nombre:
                break
        else:
            sys.exit("No encontré «%s» en %s" % (nombre, ruta))
        self.d, self.t = d, tablas
        head = tablas[b"head"]
        self.em = self._u16(head + 18)
        self.loca_larga = self._i16(head + 50) == 1
        hhea = tablas[b"hhea"]
        self.n_metricas = self._u16(hhea + 34)
        self._leer_cmap()

    def _u16(self, o):
        return struct.unpack(">H", self.d[o:o + 2])[0]

    def _i16(self, o):
        return struct.unpack(">h", self.d[o:o + 2])[0]

    @staticmethod
    def _tablas(d, ini):
        n = struct.unpack(">H", d[ini + 4:ini + 6])[0]
        tablas = {}
        for i in range(n):
            r = ini + 12 + 16 * i
            tablas[d[r:r + 4]] = struct.unpack(">I", d[r + 8:r + 12])[0]
        return tablas

    @staticmethod
    def _nombre(d, tablas):
        o = tablas[b"name"]
        cuenta, base = struct.unpack(">HH", d[o + 2:o + 6])
        for i in range(cuenta):
            plat, _, _, nid, largo, off = struct.unpack(">6H", d[o + 6 + 12 * i:o + 18 + 12 * i])
            if nid == 4:
                s = d[o + base + off:o + base + off + largo]
                return s.decode("utf-16-be") if plat in (0, 3) else s.decode("mac_roman")
        return None

    def _leer_cmap(self):
        o = self.t[b"cmap"]
        for i in range(self._u16(o + 2)):
            plat, enc, off = struct.unpack(">HHI", self.d[o + 4 + 8 * i:o + 12 + 8 * i])
            sub = o + off
            if self._u16(sub) == 4 and (plat, enc) in ((3, 1), (0, 3), (0, 4)):
                self.cmap = sub
                return
        sys.exit("La fuente no trae cmap de formato 4")

    def glifo(self, car):
        sub, c = self.cmap, ord(car)
        seg = self._u16(sub + 6) // 2
        for i in range(seg):
            fin = self._u16(sub + 14 + 2 * i)
            if fin < c:
                continue
            ini = self._u16(sub + 16 + 2 * seg + 2 * i)
            if ini > c:
                return 0
            delta = self._u16(sub + 16 + 4 * seg + 2 * i)
            dir_ro = sub + 16 + 6 * seg + 2 * i
            ro = self._u16(dir_ro)
            if ro == 0:
                return (c + delta) & 0xFFFF
            g = self._u16(dir_ro + ro + 2 * (c - ini))
            return (g + delta) & 0xFFFF if g else 0
        return 0

    def avance(self, g):
        hmtx = self.t[b"hmtx"]
        return self._u16(hmtx + 4 * min(g, self.n_metricas - 1))

    def contornos(self, g, paso=0.02):
        """Contornos del glifo en unidades em (y hacia arriba), con las
        curvas cuadráticas aplanadas a lados de ~`paso` em."""
        loca, glyf = self.t[b"loca"], self.t[b"glyf"]
        if self.loca_larga:
            a, b = struct.unpack(">II", self.d[loca + 4 * g:loca + 4 * g + 8])
        else:
            a, b = (2 * x for x in struct.unpack(">HH", self.d[loca + 2 * g:loca + 2 * g + 4]))
        if a == b:
            return []
        o = glyf + a
        nc = self._i16(o)
        if nc < 0:
            sys.exit("Glifo compuesto: este lector no los arma")
        fines = [self._u16(o + 10 + 2 * i) for i in range(nc)]
        n = fines[-1] + 1
        p = o + 10 + 2 * nc
        p += 2 + self._u16(p)
        banderas = []
        while len(banderas) < n:
            f = self.d[p]
            p += 1
            banderas.append(f)
            if f & 8:
                banderas += [f] * self.d[p]
                p += 1
        coords = []
        for corto, igual in ((2, 16), (4, 32)):
            v, vals = 0, []
            for f in banderas:
                if f & corto:
                    dv = self.d[p]
                    p += 1
                    v += dv if f & igual else -dv
                elif not f & igual:
                    v += self._i16(p)
                    p += 2
                vals.append(v)
            coords.append(vals)
        puntos = [(x / self.em, y / self.em, bool(f & 1))
                  for x, y, f in zip(coords[0], coords[1], banderas)]

        salida, ini = [], 0
        for fin in fines:
            salida.append(_aplanar(puntos[ini:fin + 1], paso))
            ini = fin + 1
        return salida


def _aplanar(pts, paso):
    """Contorno TrueType (puntos sobre y fuera de la curva) a polígono."""
    if not any(on for _, _, on in pts):
        x0, y0, _ = pts[0]
        x1, y1, _ = pts[1]
        pts = [((x0 + x1) / 2, (y0 + y1) / 2, True)] + pts
    k = next(i for i, q in enumerate(pts) if q[2])
    pts = pts[k:] + pts[:k]
    poly = [pts[0][:2]]
    actual = pts[0][:2]
    i, n = 1, len(pts)
    while i <= n:
        x, y, on = pts[i % n]
        if on:
            actual = (x, y)
            poly.append(actual)
            i += 1
            continue
        sx, sy, son = pts[(i + 1) % n]
        fin = (sx, sy) if son else ((x + sx) / 2, (y + sy) / 2)
        largo = math.dist(actual, (x, y)) + math.dist((x, y), fin)
        pasos = max(2, int(math.ceil(largo / paso)))
        for j in range(1, pasos + 1):
            t = j / pasos
            poly.append(((1 - t) ** 2 * actual[0] + 2 * t * (1 - t) * x + t * t * fin[0],
                         (1 - t) ** 2 * actual[1] + 2 * t * (1 - t) * y + t * t * fin[1]))
        actual = fin
        i += 2 if son else 1
    if math.dist(poly[0], poly[-1]) < 1e-9:
        poly.pop()
    return poly


def agrupar(contornos):
    """TrueType: exteriores en sentido horario, huecos al revés. Devuelve
    [(exterior, [huecos])] ya en sentido antihorario el exterior."""
    exteriores = [c for c in contornos if M.area_con_signo(c) < 0]
    huecos = [c for c in contornos if M.area_con_signo(c) > 0]
    grupos = [(M.orientar(e), []) for e in exteriores]
    for h in huecos:
        for e, hs in grupos:
            if M.dentro(e, h[0]):
                hs.append(M.orientar(h, False))
                break
    return grupos


def logo(p=P):
    """«Strat» y «boost» como {palabra: [(exterior, huecos)]} en mm, con la
    tinta centrada en (0, 0) y `logo_ancho` de punta a punta."""
    f = Fuente(FUENTE, ESTILO)
    x, palabras = 0.0, {}
    for palabra in ("Strat", "boost"):
        piezas = []
        for car in palabra:
            g = f.glifo(car)
            for ext, hs in agrupar(f.contornos(g)):
                mover = lambda c, dx=x: [(px + dx, py) for px, py in c]
                piezas.append((mover(ext), [mover(h) for h in hs]))
            x += f.avance(g) / f.em + p["logo_espaciado"]
        palabras[palabra] = piezas
    todos = [q for ps in palabras.values() for e, _ in ps for q in e]
    x0, x1 = min(q[0] for q in todos), max(q[0] for q in todos)
    y0, y1 = min(q[1] for q in todos), max(q[1] for q in todos)
    k = p["logo_ancho"] / (x1 - x0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def a_mm(c):
        return [((px - cx) * k, (py - cy) * k) for px, py in c]

    return {pal: [(a_mm(e), [a_mm(h) for h in hs]) for e, hs in ps]
            for pal, ps in palabras.items()}


# ─── Escudo con flecha ─────────────────────────────────────────────────────

def _bezier(a, c, b, n):
    return [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0],
             (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1])
            for t in (i / n for i in range(n + 1))]


def _arco(cx, cy, r, a0, a1, n=None):
    """Puntos del arco de a0 a a1 (grados, en el sentido que toque)."""
    n = n or max(3, int(abs(a1 - a0) / 6))
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def escudo(ancho=15.0, arriba=7.6, punta=-10.4, esquina=1.6):
    """Escudo de lados rectos que se cierran en punta. Centro en (0, 0)."""
    w = ancho / 2
    derecho = _bezier((0.0, punta), (w, punta * 0.55), (w, 0.0), 24)
    poly = derecho[:-1]
    poly += [(w, 0.0)] + _arco(w - esquina, arriba - esquina, esquina, 0, 90)
    poly += _arco(-w + esquina, arriba - esquina, esquina, 90, 180)
    poly += [(-x, y) for x, y in reversed(derecho)][1:-1]
    return poly


def flecha(trazo=1.7, cabeza=3.6, alas=2.4):
    """Línea de gráfica que sube, en zigzag, con punta de flecha."""
    puntos = [(-4.6, -3.4), (-1.6, 0.2), (0.6, -1.9)]
    tip = (4.6, 3.6)
    dx, dy = tip[0] - puntos[-1][0], tip[1] - puntos[-1][1]
    largo = math.hypot(dx, dy)
    d = (dx / largo, dy / largo)
    base = (tip[0] - cabeza * d[0], tip[1] - cabeza * d[1])
    puntos.append(base)
    h = trazo / 2

    def normal(a, b):
        ux, uy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ux, uy)
        return (-uy / n, ux / n)

    izq, der = [], []
    for i, q in enumerate(puntos):
        ns = []
        if i > 0:
            ns.append(normal(puntos[i - 1], q))
        if i < len(puntos) - 1:
            ns.append(normal(q, puntos[i + 1]))
        mx, my = sum(n[0] for n in ns), sum(n[1] for n in ns)
        m = math.hypot(mx, my)
        mx, my = mx / m, my / m
        k = h / (mx * ns[0][0] + my * ns[0][1])     # inglete
        izq.append((q[0] + mx * k, q[1] + my * k))
        der.append((q[0] - mx * k, q[1] - my * k))
    perp = (-d[1], d[0])
    ala_i = (base[0] + alas * perp[0], base[1] + alas * perp[1])
    ala_d = (base[0] - alas * perp[0], base[1] - alas * perp[1])
    return M.orientar(der + [ala_d, tip, ala_i] + list(reversed(izq)))


# ─── Perfiles ──────────────────────────────────────────────────────────────

def _angulos_cuna(r, p):
    """Ángulos (grados) donde termina la cuna de radio r: arriba es el tope
    que detiene la aleta abierta; abajo deja pasar el cuello cerrada."""
    h = p["holgura"]
    abierta = 180.0 - p["abierta"]
    arriba = abierta - math.degrees(math.asin((p["cuello_arriba"] + h) / r))
    abajo = 180.0 + math.degrees(math.asin((p["cuello_abajo"] + h) / r))
    return arriba, abajo


def perfil_cuerpo(zona, p=P):
    """Contorno antihorario del cuerpo en (u, v). `zona`: normal, collar
    (cuna más ancha para el collar), tunel (muesca de la argolla hasta la
    punta) o hoyo. Devuelve (exterior, huecos)."""
    L, H, t = p["largo"], p["alto"], p["losa"]
    g, re, ri = p["gancho"], p["r_ext"], p["r_int"]
    uc, vc = p["eje"]
    rs = (p["collar"] if zona == "collar" else p["perno"]) + p["holgura"]
    d = p["incrustacion"]
    a_arr, a_ab = _angulos_cuna(rs, p)

    c = _arco(re, re, re, 180, 270)
    c += [(5.0, 0.0), (5.0, d), (L - 5.0, d), (L - 5.0, 0.0)]       # muesca del logo
    c += _arco(L - re, re, re, 270, 360)
    if zona == "tunel":
        au, ar, mitad = p["argolla_u"], p["argolla_r"], H / 2
        v0, v1 = re, H - re
        du = math.sqrt(ar * ar - (v0 - mitad) ** 2)
        a0 = math.degrees(math.atan2(v0 - mitad, du))
        c += [(au + du, v0)] + _arco(au, mitad, ar, a0, -360 - a0, 30)[1:-1]
        c += [(au + du, v1)]
    c += _arco(L - re, H - re, re, 0, 90)
    tope = (uc + rs * math.cos(math.radians(a_arr)), vc + rs * math.sin(math.radians(a_arr)))
    c += [(tope[0], H)]
    c += _arco(uc, vc, rs, a_arr, a_ab - 360, 48)                     # cuna, en reversa
    pie = c[-1]
    c += [(pie[0], t)]
    c += _arco(g + ri, t + ri, ri, 270, 180)
    c += _arco(g / 2, H - g / 2, g / 2, 0, 180)
    c = _sin_repetidos(c)
    huecos = []
    if zona == "hoyo":
        huecos.append(M.circulo_puntos(p["argolla_u"], H / 2, p["argolla_r"], 32))
    return c, huecos


def perfil_aleta(collar=False, p=P):
    """Contorno antihorario de la aleta en su propio marco: eje en el origen
    y la aleta hacia −u, cerrada (como queda sobre la losa)."""
    r = p["collar"] if collar else p["perno"]
    ab, ar = p["cuello_abajo"], p["cuello_arriba"]
    s1, s2 = p["codo"]
    lf = p["aleta_largo"]
    top = p["alto"] - p["eje"][1]
    rt = (top + ab) / 2
    d = p["incrustacion"]
    fa, fb = p["frente"]
    a_ab = 180 + math.degrees(math.asin(ab / r))
    a_ar = 180 - math.degrees(math.asin(ar / r))
    c = _arco(0, 0, r, a_ab, a_ar + 360, 60)
    c += [(-s1, ar), (-s2, top), (-fa, top), (-fa, top - d), (-fb, top - d), (-fb, top)]
    c += _arco(-(lf - rt), top - rt, rt, 90, 270, 30)
    return _sin_repetidos(c)


def _sin_repetidos(c):
    out = []
    for q in c:
        if not out or math.dist(out[-1], q) > 1e-6:
            out.append(q)
    if math.dist(out[0], out[-1]) < 1e-6:
        out.pop()
    return out


def girar(poly, grados, centro=(0.0, 0.0)):
    a = math.radians(grados)
    ca, sa = math.cos(a), math.sin(a)
    return [(centro[0] + x * ca - y * sa, centro[1] + x * sa + y * ca) for x, y in poly]


# ─── Sólidos ───────────────────────────────────────────────────────────────

def prisma(ext, huecos, z0, z1):
    m = M.placa(ext, huecos, z0, z1)
    if m is None:
        sys.exit("No salió la triangulación de un perfil (z %.1f–%.1f)" % (z0, z1))
    return m


def transformar(m, fn):
    otra = M.Malla()
    otra.v = [fn(*q) for q in m.v]
    otra.t = list(m.t)
    return otra.normalizar()


def tramos(cortes, total):
    bordes = [0.0] + sorted(cortes) + [total]
    return list(zip(bordes[:-1], bordes[1:]))


def construir(p=P, esquema="marca"):
    """Devuelve {parte: (malla, extrusor)} en el marco de impresión."""
    asignacion = ESQUEMAS[esquema][0]
    if "Strat" not in asignacion:
        p = dict(p, incrustacion=p["grabado"])
    W, H = p["ancho"], p["alto"]
    uc, vc = p["eje"]
    d = p["incrustacion"]
    z_ran, z_col = p["ranura_z"], p["collar_z"]
    z_arg = p["argolla_z"]
    z_tun = z_arg + p["tunel_alto"]

    # Cuerpo: un prisma por tramo del ancho.
    cuerpo = M.Malla()
    for z0, z1 in tramos([*z_ran, z_arg, z_tun], W):
        if z_ran[0] <= z0 < z_ran[1]:
            zona = "collar"
        elif z_arg <= z0 < z_tun:
            zona = "tunel"
        elif z0 >= z_tun:
            zona = "hoyo"
        else:
            zona = "normal"
        cuerpo.unir(prisma(*perfil_cuerpo(zona, p), z0, z1))

    # Reverso: piel con el logo calado; las letras y sus ojos aparte.
    letras = logo(p)
    centro_u, centro_w = p["largo"] / 2, W / 2
    al_reverso = lambda x, y, z: (centro_u + x, z, centro_w + y)
    piel = [(5.0 - centro_u, -centro_w), (p["largo"] - 5.0 - centro_u, -centro_w),
            (p["largo"] - 5.0 - centro_u, centro_w), (5.0 - centro_u, centro_w)]
    exts = [e for ps in letras.values() for e, _ in ps]
    cuerpo.unir(transformar(prisma(piel, exts, 0.0, d), al_reverso))
    for ps in letras.values():
        for _, hs in ps:
            for h in hs:
                cuerpo.unir(transformar(prisma(M.orientar(h), [], 0.0, d), al_reverso))
    partes_letras = {}
    for palabra, ps in letras.items():
        m = M.Malla()
        for e, hs in ps:
            m.unir(transformar(prisma(e, hs, 0.0, d), al_reverso))
        partes_letras[palabra] = m

    # Aleta, impresa abierta.
    giro = p["abierta"] * -1.0
    a_marco = lambda x, y, z: (*girar([(x, y)], giro, (uc, vc))[0], z)
    aleta = M.Malla()
    for z0, z1 in tramos(list(z_col), W):
        collar = z_col[0] <= z0 < z_col[1]
        poly = [(x + uc, y + vc) for x, y in girar(perfil_aleta(collar, p), giro)]
        aleta.unir(prisma(poly, [], z0, z1))

    # Frente de la aleta: piel con el escudo calado, escudo con la flecha
    # calada y la flecha en el color del cuerpo.
    top = H - vc
    sc = p["escudo_s"]
    fa, fb = p["frente"]
    al_frente = lambda x, y, z: a_marco(-(sc + x), z, y)
    esc, fle = [(x, y + centro_w) for x, y in escudo()], [(x, y + centro_w) for x, y in flecha()]
    piel_f = [(fa - sc, 0.0), (fb - sc, 0.0), (fb - sc, W), (fa - sc, W)]
    aleta.unir(transformar(prisma(piel_f, [esc], top - d, top), al_frente))
    aleta.unir(transformar(prisma(fle, [], top - d, top), al_frente))
    escudo_m = transformar(prisma(esc, [fle], top - d, top), al_frente)

    partes = {"Cuerpo": cuerpo, "Aleta": aleta, "Strat": partes_letras["Strat"],
              "boost": partes_letras["boost"], "Escudo": escudo_m}
    return {n: (m, asignacion[n]) for n, m in partes.items() if n in asignacion}


# ─── Revisiones ────────────────────────────────────────────────────────────

def _dist_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    u = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)


def holgura_minima(a, b):
    """Distancia mínima entre dos polígonos; negativa si se enciman."""
    for q in a:
        if M.dentro(b, q):
            return -1.0
    for q in b:
        if M.dentro(a, q):
            return -1.0
    mejor = float("inf")
    for x, y in ((a, b), (b, a)):
        for q in x:
            for i in range(len(y)):
                mejor = min(mejor, _dist_seg(q, y[i], y[(i + 1) % len(y)]))
    return mejor


def revisar_bisagra(p=P):
    """La aleta tiene que girar de cerrada a abierta sin tocar el cuerpo.
    Devuelve la holgura mínima por zona y el ángulo donde ocurre."""
    uc, vc = p["eje"]
    salida = {}
    for zona, collar in (("normal", False), ("collar", True)):
        cuerpo = perfil_cuerpo(zona, p)[0]
        peor = (float("inf"), None)
        for k in range(0, int(p["abierta"]) + 1):
            poly = [(x + uc, y + vc) for x, y in girar(perfil_aleta(collar, p), -k)]
            h = holgura_minima(cuerpo, poly)
            peor = min(peor, (h, k))
        salida[zona] = peor
    return salida


def revisar_logo(letras):
    """Las letras no deben tocarse entre sí (la piel las rodea)."""
    exts = [e for ps in letras.values() for e, _ in ps]
    peor = float("inf")
    for i in range(len(exts)):
        for j in range(i + 1, len(exts)):
            peor = min(peor, holgura_minima(exts[i], exts[j]))
    return peor


# ─── Salida ────────────────────────────────────────────────────────────────

def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def juntar(partes, colores):
    """Una sola lista de vértices y triángulos, con el color de cada uno."""
    v, t, col = [], [], []
    for m, ext in partes.values():
        base = len(v)
        v += m.v
        t += [(i + base, j + base, k + base) for i, j, k in m.t]
        rgb = _hex(colores[ext])
        col += [rgb] * len(m.t)
    return v, t, col


def mosaico_color(partes, colores, ruta, tam=420, extra=()):
    """El precheck de todos los lados, pero con el color de cada parte (si
    no, el logo a ras no se ve)."""
    v, t, col = juntar(partes, colores)
    cuadros = [render.render(v, t, tam=tam, suavizado=1, colores=col,
                             direccion=render.vector_vista(g, e), crudo=True)
               for _, g, e in list(precheck.VISTAS) + list(extra)]
    ancho, alto, px = precheck.mosaico(cuadros, 3, tam)
    render.escribir_png(ruta, ancho, alto, px)


def volumen_cm3(partes):
    return sum(abs(m.volumen()) for m, _ in partes.values()) / 1000.0


def guardar_3mf(partes, ruta, nombre, miniatura=None, parametros=None):
    """Un objeto con varias partes, cada una con su extrusor, como los arma
    Bambu Studio: mallas sueltas y un objeto de componentes que las junta."""
    xs = [q[0] for m, _ in partes.values() for q in m.v]
    ys = [q[1] for m, _ in partes.values() for q in m.v]
    dx = 128.0 - (min(xs) + max(xs)) / 2
    dy = 128.0 - (min(ys) + max(ys)) / 2
    modelo = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<model unit="millimeter" xml:lang="es-MX" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
              '<metadata name="Application">BambuStudio-02.07.01.62</metadata>',
              '<metadata name="BambuStudio:3mfVersion">1</metadata>',
              '<metadata name="Title">%s</metadata>' % exportar._escapar(nombre),
              '<metadata name="Designer">Catálogo 3D</metadata>']
    if parametros:
        modelo.append('<metadata name="%s">%s</metadata>' % (
            exportar.CLAVE_PARAMETROS, exportar._escapar(json.dumps(parametros, sort_keys=True))))
    modelo.append('<resources>')
    nombres = list(partes)
    for i, nom in enumerate(nombres, start=1):
        m = partes[nom][0]
        modelo.append('<object id="%d" type="model"><mesh><vertices>' % i)
        modelo += ['<vertex x="%.4f" y="%.4f" z="%.4f"/>' % q for q in m.v]
        modelo.append('</vertices><triangles>')
        modelo += ['<triangle v1="%d" v2="%d" v3="%d"/>' % tr for tr in m.t]
        modelo.append('</triangles></mesh></object>')
    ensamble = len(nombres) + 1
    modelo.append('<object id="%d" type="model"><components>' % ensamble)
    modelo += ['<component objectid="%d"/>' % i for i in range(1, ensamble)]
    modelo.append('</components></object></resources><build>')
    modelo.append('<item objectid="%d" transform="1 0 0 0 1 0 0 0 1 %.4f %.4f 0" printable="1"/>'
                  % (ensamble, dx, dy))
    modelo.append('</build></model>')

    ajustes = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>',
               '  <object id="%d">' % ensamble,
               '    <metadata key="name" value="%s"/>' % exportar._escapar(nombre),
               '    <metadata key="extruder" value="1"/>']
    for i, nom in enumerate(nombres, start=1):
        ajustes += ['    <part id="%d" subtype="normal_part">' % i,
                    '      <metadata key="name" value="%s"/>' % nom,
                    '      <metadata key="extruder" value="%d"/>' % partes[nom][1],
                    '    </part>']
    ajustes += ['  </object>', '  <plate>', '    <metadata key="plater_id" value="1"/>',
                '    <model_instance>',
                '      <metadata key="object_id" value="%d"/>' % ensamble,
                '      <metadata key="instance_id" value="0"/>',
                '    </model_instance>', '  </plate>', '</config>']

    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", exportar.TIPOS)
        z.writestr("_rels/.rels", exportar.RELS)
        z.writestr("3D/3dmodel.model", "\n".join(modelo))
        z.writestr("Metadata/model_settings.config", "\n".join(ajustes))
        if miniatura:
            z.writestr("Metadata/plate_1.png", miniatura)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", required=True, help="carpeta de salida")
    ap.add_argument("--nombre", default="Portacelular Stratboost")
    ap.add_argument("--esquema", choices=sorted(ESQUEMAS), default="marca",
                    help="marca (3 colores), gris (negro + gris) o negro (grabado)")
    ap.add_argument("--3mf", dest="tmf", action="store_true", help="además el .3mf")
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)

    for zona, (h, k) in revisar_bisagra().items():
        print("Bisagra %-6s holgura mínima %.2f mm (a %d° de cerrar)" % (zona, h, int(P["abierta"]) - k))
        if h < 0.2:
            sys.exit("La aleta roza el cuerpo: revisa la bisagra")
    print("Letras: separación mínima %.2f mm" % revisar_logo(logo()))

    partes = construir(esquema=a.esquema)
    colores = ESQUEMAS[a.esquema][1]
    v, t, _ = juntar(partes, colores)
    xs, ys, zs = zip(*v)
    vol = volumen_cm3(partes)
    print("%d triángulos, %.1f × %.1f × %.1f mm, %.1f cm³ macizo (%.1f g al 100 %%)"
          % (len(t), max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), vol, vol * DENSIDAD))
    for nom, (m, ext) in partes.items():
        print("  %-7s extrusor %d  %6d triángulos  %.2f cm³" % (nom, ext, len(m.t), abs(m.volumen()) / 1000))

    if a.esquema != "marca":
        a.nombre += " " + a.esquema
    base = out / a.nombre
    exportar.guardar_stl([(n, m, 0.0, 0.0) for n, (m, _) in partes.items()],
                         str(base) + ".stl", a.nombre)
    mosaico_color(partes, colores, str(base) + ".precheck.png")
    print("Mosaico →", str(base) + ".precheck.png")
    if a.tmf:
        mini = render.render(v, t, tam=256, suavizado=2, colores=juntar(partes, colores)[2])
        guardar_3mf(partes, str(base) + ".3mf", a.nombre, miniatura=mini, parametros=P)
        print("3MF →", str(base) + ".3mf")


if __name__ == "__main__":
    main()
