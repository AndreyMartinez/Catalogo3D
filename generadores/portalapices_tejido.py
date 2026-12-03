#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Portalápices huevo con piel de mimbre: propuestas para que los lápices
no se vengan hacia el frente.

De dónde sale:

- La forma es el «Portalápices huevo» (Portalápices Moderno, 65 vendidos,
  2.6★): un huevo de ~105 × 143 mm con la boca cortada en diagonal hacia el
  frente. El labio del frente quedaba a ~66 mm y la pata a ~26 mm de radio,
  así que los lápices pasaban por encima del labio y se tumbaban hacia
  afuera («impráctico, todo se viene hacia el frente»).
- La piel es la de `Planter1.3mf` (maceta bola tejida, descargada): varas
  verticales con hiladas que pasan por encima y por debajo, filas
  desfasadas. Allá son 80 varas, filas de ~7.3 mm y 3.6 mm de relieve en
  una bola de 151 mm; aquí se escala al huevo y se genera en paramétrico.

Propuestas (todas con la misma piel):

    original  el huevo de antes, liso, solo para comparar
    erguido   boca horizontal arriba: los lápices se reparten parejo
    sesgado   boca diagonal pero con el labio del frente a media altura
              de lápiz (~92 mm): se ve el huevo de siempre, no se tumban
    panal     la boca diagonal de antes + 7 celdas hexagonales adentro:
              cada lápiz queda casi parado en su celda
    panal_bajo  el mismo panal, todo raso a 68 mm (el labio del frente
              está a 72): de frente no asoma
    muro      la boca diagonal de antes + un muro adentro: los lápices van
              atrás y al frente queda un bolsillo para goma, clips, notas
    muro_bajo   el mismo muro a 68 mm, a la altura del labio del frente
    muro_centro muro a 66 mm corrido al centro: no asoma y el lápiz cae
              lo mismo que con el muro alto
    boca_82     labio del frente a 82 y el de atrás bajado a 124 (se
    boca_88     recuesta hacia atrás); muro al centro 6 mm bajo el labio
    boca_82_libre, boca_88_libre  las mismas bocas sin separador
    rejilla   la boca diagonal de antes + panal de celdas chicas (13 mm) y
              bajas (32 mm) en todo el fondo, escondido bajo el labio: con
              tan poca holgura el lápiz queda a ~11° aunque la celda sea baja
    rejilla_baja  igual con celdas de 22 mm, casi no se ve

    python3 portalapices_tejido.py --salida /ruta                 # todas
    python3 portalapices_tejido.py --salida /ruta --propuesta panal,rejilla
    python3 portalapices_tejido.py --salida /ruta --propuesta boca_82 --sin-hoja \
        --3mf "~/Desktop/own design 3d/Pruebas de productos/Portalapices_Huevo_Tejido.3mf"

Por cada propuesta sale `<nombre>.stl` (la pieza sola, para precheck) y
`propuestas.png`: todas lado a lado con el lápiz en su peor caída al frente.
"""

import argparse
import math
import sys
import time
from pathlib import Path

GEN = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN))

from nucleo import exportar, render       # noqa: E402
from nucleo.malla import Malla            # noqa: E402

PLA = 1.24e-3          # g/mm³
LAPIZ = 175.0          # mm, lápiz de colores / pluma larga
LAPIZ_ANCHO = 7.2

BASE = dict(
    radio=52.5,         # radio máximo del huevo
    alto_huevo=158.0,   # de polo a polo, antes de cortar la base
    asimetria=0.13,     # >0: punta arriba, panza abajo
    pata=37.0,          # radio de la base plana (el original: ~26)
    pared=1.6,          # pared lisa por dentro; el tejido sale hacia afuera
    piso=2.4,
    tejido=True,
    varas=80,           # varas alrededor (la maceta trae 80)
    fila=5.2,           # mm por hilada, medido sobre la pared
    relieve=1.5,        # mm
    labio=None,         # (z del frente, z de atrás) sobre la pared
)

PROPUESTAS = {
    "original": dict(tejido=False, pata=26.0, labio=(66.0, 138.0), pared=2.2),
    "erguido": dict(labio=(112.0, 112.0)),
    "sesgado": dict(labio=(92.0, 130.0)),
    "panal": dict(labio=(72.0, 138.0), panal=dict(celda=21.0, pared=1.2, alto=70.0)),
    # panal_bajo: el mismo panal, todo raso a la altura del labio del frente
    "panal_bajo": dict(labio=(72.0, 138.0),
                       panal=dict(celda=21.0, pared=1.2, alto=68.0, raso=True)),
    "muro": dict(labio=(72.0, 138.0), muro=dict(y=-14.0, grueso=2.0, alto=100.0)),
    # muro a la altura del labio del frente (72): de frente no asoma
    "muro_bajo": dict(labio=(72.0, 138.0), muro=dict(y=-14.0, grueso=2.0, alto=68.0)),
    # igual de bajo pero corrido al centro: el lápiz vuelve a caer como con
    # el muro alto y el bolsillo del frente crece
    "muro_centro": dict(labio=(72.0, 138.0), muro=dict(y=0.0, grueso=2.0, alto=66.0)),
    # boca menos empinada: labio del frente más arriba y el de atrás corrido
    # hacia atrás (más abajo en la espalda) para que el lápiz se recueste;
    # el muro sube con el labio del frente y se queda 6 mm debajo
    "boca_82": dict(labio=(82.0, 124.0), muro=dict(y=0.0, grueso=2.0, alto=76.0)),
    "boca_88": dict(labio=(88.0, 116.0), muro=dict(y=0.0, grueso=2.0, alto=82.0)),
    # las mismas bocas sin separador
    "boca_82_libre": dict(labio=(82.0, 124.0)),
    "boca_88_libre": dict(labio=(88.0, 116.0)),
    # rejilla: celdas chicas y bajas en el fondo, escondidas bajo el labio
    "rejilla": dict(labio=(72.0, 138.0), rejilla=dict(celda=13.0, pared=0.9, alto=32.0)),
    "rejilla_baja": dict(labio=(72.0, 138.0), rejilla=dict(celda=13.0, pared=0.9, alto=22.0)),
}
ORDEN = ["original", "erguido", "sesgado", "panal", "panal_bajo", "muro", "muro_bajo", "muro_centro", "rejilla", "rejilla_baja"]


# ── Perfil ─────────────────────────────────────────────────────────────────

class Perfil:
    """Curva (r, z) muestreada, con normales y largo de arco."""

    def __init__(self, puntos):
        self.p = puntos
        self.n = []
        k = len(puntos)
        for i in range(k):
            a, b = puntos[max(0, i - 1)], puntos[min(k - 1, i + 1)]
            dr, dz = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dr, dz) or 1.0
            self.n.append((dz / L, -dr / L))      # hacia afuera
        self.s = [0.0]
        for i in range(1, k):
            self.s.append(self.s[-1] + math.dist(puntos[i - 1], puntos[i]))

    def en(self, x):
        """Punto, normal y arco en el índice fraccionario x."""
        k = len(self.p) - 1
        x = min(max(x, 0.0), float(k))
        i = min(int(x), k - 1)
        f = x - i
        lerp = lambda A, B: tuple(a + (b - a) * f for a, b in zip(A, B))  # noqa: E731
        return lerp(self.p[i], self.p[i + 1]), lerp(self.n[i], self.n[i + 1]), \
            self.s[i] + (self.s[i + 1] - self.s[i]) * f

    def indice_de_arco(self, s):
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            m = (lo + hi) // 2
            if self.s[m] <= s:
                lo = m
            else:
                hi = m
        d = self.s[hi] - self.s[lo] or 1.0
        return lo + (s - self.s[lo]) / d

    def radio_en_z(self, z):
        for i in range(len(self.p) - 1):
            (r0, z0), (r1, z1) = self.p[i], self.p[i + 1]
            if z0 <= z <= z1 and z1 > z0:
                return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return self.p[0][0] if z < self.p[0][1] else self.p[-1][0]

    def corte(self, plano, seno):
        """Índice fraccionario donde la curva cruza z = a + b·y, y = r·seno."""
        a, b = plano
        f = lambda r, z: z - a - b * r * seno     # noqa: E731
        prev = f(*self.p[0])
        for i in range(1, len(self.p)):
            cur = f(*self.p[i])
            if prev < 0 <= cur:
                return i - 1 + (-prev) / (cur - prev)
            prev = cur
        return float(len(self.p) - 1)


def perfil_huevo(c, n=1400):
    """Huevo de revolución con la base cortada plana a radio `pata`."""
    R, H, k = c["radio"], c["alto_huevo"], c["asimetria"]
    crudo = []
    for i in range(n + 1):
        u = -1.0 + 2.0 * i / n
        r = R * math.sqrt(max(0.0, 1 - u * u)) * (1 - k * u)
        crudo.append((r, H / 2 * (1 + u)))
    escala = R / max(r for r, _ in crudo)
    crudo = [(r * escala, z) for r, z in crudo]
    # base: primer punto de la mitad de abajo donde el radio llega a `pata`
    i0 = next(i for i, (r, _) in enumerate(crudo) if r >= c["pata"])
    z0 = crudo[i0][1]
    return [(r, z - z0) for r, z in crudo[i0:]]


def plano_de_labio(perfil, labio):
    """Plano z = a + b·y por el labio del frente (y<0) y el de atrás."""
    zf, zb = labio
    rf, rb = perfil.radio_en_z(zf), perfil.radio_en_z(zb)
    b = (zb - zf) / (rf + rb)
    return (zf + b * rf, b)


# ── Tejido ─────────────────────────────────────────────────────────────────

def _liso(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def tejido(c, ang, s, r):
    """Relieve 0..1 del mimbre en (ángulo, arco sobre la pared, radio)."""
    a = ang * c["varas"] / (2 * math.pi)          # varas en los enteros
    b = s / c["fila"]
    j = math.floor(b)
    q = 2 * (b - j) - 1
    hilada = math.sqrt(max(0.0, 1 - q * q))       # media caña por fila
    encima = 0.5 + 0.5 * math.cos(math.pi * (a + j))
    alto = hilada * (0.5 + 0.5 * encima)
    paso = 2 * math.pi * r / c["varas"]
    d = abs(a - round(a)) * paso
    vara = 0.72 * math.sqrt(max(0.0, 1 - (d / (0.34 * paso)) ** 2))
    return max(alto, vara)


def relieve(c, ang, s, s_corte, r):
    """mm hacia afuera: tejido que se desvanece abajo y una ceja lisa arriba."""
    if not c["tejido"]:
        return 0.0
    al_borde = s_corte - s
    if al_borde < 3.6:                             # ceja redonda del labio
        q = (al_borde - 1.8) / 1.8
        return 0.8 * c["relieve"] * math.sqrt(max(0.0, 1 - q * q))
    f = _liso((al_borde - 4.6) / 2.0) * _liso((s - 1.0) / 3.0)
    return c["relieve"] * f * tejido(c, ang, s, r)


# ── Cascarón ───────────────────────────────────────────────────────────────

def cascaron(c, columnas=560, filas=300, filas_dentro=90):
    afuera = Perfil(perfil_huevo(c))
    # pared lisa por dentro: el perfil corrido hacia adentro
    crudo = [(r - nr * c["pared"], z - nz * c["pared"])
             for (r, z), (nr, nz) in zip(afuera.p, afuera.n)]
    crudo = [p for p in crudo if p[1] >= c["piso"] and p[0] > 0.3]
    crudo.insert(0, (afuera.radio_en_z(c["piso"]) - c["pared"] * 1.02, c["piso"]))
    dentro = Perfil(crudo)

    labio = c["labio"]
    plano = plano_de_labio(afuera, labio) if labio else None

    m = Malla()

    def superficie(perfil, nfilas, con_relieve):
        anillos = []
        for j in range(columnas):
            ang = 2 * math.pi * j / columnas
            seno, cos_ = math.sin(ang), math.cos(ang)
            x_top = perfil.corte(plano, seno) if plano else len(perfil.p) - 1.0
            s_top = perfil.en(x_top)[2]
            col = []
            for i in range(nfilas + 1):
                s = s_top * i / nfilas
                (r, z), (nr, nz), _ = perfil.en(perfil.indice_de_arco(s))
                h = relieve(c, ang, s, s_top, r) if con_relieve else 0.0
                rr, zz = r + nr * h, z + nz * h
                if i == nfilas and plano:          # exacto sobre el plano
                    zz = plano[0] + plano[1] * rr * seno
                col.append(m.punto(rr * cos_, rr * seno, zz))
            anillos.append(col)
        return anillos

    A = superficie(afuera, filas, True)
    D = superficie(dentro, filas_dentro, False)
    J = columnas
    for j in range(J):
        k = (j + 1) % J
        for i in range(filas):
            m.quad(A[j][i], A[k][i], A[k][i + 1], A[j][i + 1])
        for i in range(filas_dentro):
            m.quad(D[j][i], D[j][i + 1], D[k][i + 1], D[k][i])
        m.quad(A[j][filas], A[k][filas], D[k][filas_dentro], D[j][filas_dentro])
    ca = m.punto(0, 0, 0)
    cd = m.punto(0, 0, c["piso"])
    for j in range(J):
        k = (j + 1) % J
        m.cara(ca, A[k][0], A[j][0])
        m.cara(cd, D[j][0], D[k][0])
    return m, afuera, dentro, plano


# ── Interiores ─────────────────────────────────────────────────────────────

def _apretar(m, dentro, holgura=0.4):
    """Cada vértice queda dentro del hueco del huevo (+holgura en la pared)."""
    v = []
    for x, y, z in m.v:
        lim = dentro.radio_en_z(z) + holgura
        rho = math.hypot(x, y)
        if rho > lim:
            x, y = x * lim / rho, y * lim / rho
        v.append((x, y, z))
    m.v = v
    return m


def _prisma(contorno_ext, contorno_int, z0, z1, pisos=24):
    """Tubo cerrado entre dos contornos (mismo número de puntos)."""
    m = Malla()
    K = len(contorno_ext)
    E, I = [], []
    for i in range(pisos + 1):
        z = z0 + (z1 - z0) * i / pisos
        E.append([m.punto(x, y, z) for x, y in contorno_ext])
        I.append([m.punto(x, y, z) for x, y in contorno_int])
    for i in range(pisos):
        for j in range(K):
            k = (j + 1) % K
            m.quad(E[i][j], E[i][k], E[i + 1][k], E[i + 1][j])
            m.quad(I[i][j], I[i + 1][j], I[i + 1][k], I[i][k])
    for j in range(K):
        k = (j + 1) % K
        m.quad(E[pisos][j], E[pisos][k], I[pisos][k], I[pisos][j])
        m.quad(E[0][j], I[0][j], I[0][k], E[0][k])
    return m


def _hexagono(cx, cy, apotema, por_lado=6):
    R = apotema / math.cos(math.pi / 6)
    vert = [(cx + R * math.cos(math.pi / 6 + i * math.pi / 3),
             cy + R * math.sin(math.pi / 6 + i * math.pi / 3)) for i in range(6)]
    pts = []
    for i in range(6):
        (ax, ay), (bx, by) = vert[i], vert[(i + 1) % 6]
        for t in range(por_lado):
            f = t / por_lado
            pts.append((ax + (bx - ax) * f, ay + (by - ay) * f))
    return pts


def panal(c, dentro, plano):
    p = c["panal"]
    a_in = p["celda"] / 2
    paso = p["celda"] + p["pared"]
    centros = [(0.0, 0.0)] + [(paso * math.cos(math.pi / 2 + i * math.pi / 3),
                               paso * math.sin(math.pi / 2 + i * math.pi / 3))
                              for i in range(6)]
    total = Malla()
    altos = []
    for cx, cy in centros:
        tope = p["alto"] + (0.0 if p.get("raso") or (cx, cy) != (0.0, 0.0) else 6.0)
        tope = min(tope, plano[0] + plano[1] * (cy - paso / 2) - 5.0)
        altos.append(tope)
        tubo = _prisma(_hexagono(cx, cy, a_in + p["pared"]), _hexagono(cx, cy, a_in),
                       c["piso"] - 0.4, tope)
        total.unir(_apretar(tubo, dentro))
    return total, centros, altos


def rejilla(c, dentro):
    """Panal de celdas chicas que cubre todo el fondo. Cada tubo lleva media
    pared (+0.05 de traslape) para que los vecinos se fundan sin caras
    encimadas; los del borde se aprietan contra el huevo."""
    p = c["rejilla"]
    a_in = p["celda"] / 2
    paso = p["celda"] + p["pared"]
    z0, z1 = c["piso"] - 0.4, c["piso"] + p["alto"]
    r_max = dentro.radio_en_z(z1)
    total = Malla()
    centros = []
    n = int(r_max / paso) + 2
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            cx = paso * (i + 0.5 * j)
            cy = paso * j * math.sqrt(3) / 2
            if math.hypot(cx, cy) - a_in > r_max - 1.5:
                continue
            centros.append((cx, cy))
            tubo = _prisma(_hexagono(cx, cy, a_in + p["pared"] / 2 + 0.05),
                           _hexagono(cx, cy, a_in), z0, z1, pisos=10)
            total.unir(_apretar(tubo, dentro))
    return total, centros


def inclinacion_en_celda(ancho, alto, d=LAPIZ_ANCHO):
    """Ángulo con que un lápiz de grueso d se recarga en una celda de
    `ancho` × `alto`: alto·sen θ + d·cos θ = ancho."""
    lo, hi = 0.0, math.pi / 2
    for _ in range(60):
        m = (lo + hi) / 2
        if alto * math.sin(m) + d * math.cos(m) < ancho:
            lo = m
        else:
            hi = m
    return lo


def muro(c, dentro):
    p = c["muro"]
    y0, g = p["y"], p["grueso"]
    m = Malla()
    pisos = 60
    filas = []
    for i in range(pisos + 1):
        z = c["piso"] - 0.4 + (p["alto"] - c["piso"] + 0.4) * i / pisos
        lim = dentro.radio_en_z(z) + 0.4
        yy = max(abs(y0 - g / 2), abs(y0 + g / 2))
        X = math.sqrt(max(0.0, lim * lim - yy * yy))
        filas.append([m.punto(-X, y0 - g / 2, z), m.punto(X, y0 - g / 2, z),
                      m.punto(X, y0 + g / 2, z), m.punto(-X, y0 + g / 2, z)])
    for i in range(pisos):
        for j in range(4):
            k = (j + 1) % 4
            m.quad(filas[i][j], filas[i][k], filas[i + 1][k], filas[i + 1][j])
    a, b = filas[0], filas[-1]
    m.quad(a[0], a[3], a[2], a[1])
    m.quad(b[0], b[1], b[2], b[3])
    return m


# ── Lápiz en su peor caída al frente ───────────────────────────────────────

def lapiz(base, apoyo, largo=LAPIZ, separar=True):
    """Prisma hexagonal con punta, de `base` hacia `apoyo` (plano y-z)."""
    by, bz = base
    dy, dz = apoyo[0] - by, apoyo[1] - bz
    L = math.hypot(dy, dz)
    dy, dz = dy / L, dz / L
    # se separa del apoyo medio ancho de lápiz hacia arriba/atrás
    ny, nz = -dz, dy
    if nz < 0:
        ny, nz = -ny, -nz
    off = LAPIZ_ANCHO / 2
    if separar:
        by, bz = by + ny * off, bz + nz * off
    m = Malla()
    cuerpo = largo - 14.0
    ex = (1.0, 0.0, 0.0)
    ey = (0.0, ny, nz)                  # perpendicular en el plano y-z
    anillos = []
    for t in (0.0, cuerpo):
        cy, cz = by + dy * t, bz + dz * t
        anillos.append([m.punto(ex[0] * math.cos(a) * off,
                                cy + ey[1] * math.sin(a) * off,
                                cz + ey[2] * math.sin(a) * off)
                        for a in (i * math.pi / 3 for i in range(6))])
    punta = m.punto(0.0, by + dy * largo, bz + dz * largo)
    c0 = m.punto(0.0, by, bz)
    for j in range(6):
        k = (j + 1) % 6
        m.quad(anillos[0][j], anillos[0][k], anillos[1][k], anillos[1][j])
        m.cara(c0, anillos[0][k], anillos[0][j])
    pt = len(m.t)
    for j in range(6):
        k = (j + 1) % 6
        m.cara(anillos[1][j], anillos[1][k], punta)
    angulo = math.degrees(math.atan2(-(apoyo[0] - base[0]), apoyo[1] - base[1]))
    return m, pt, angulo


def peor_caida(nombre, c, afuera, dentro, plano, extra):
    """(base y, base z), (apoyo y, apoyo z): el lápiz más atrás posible en el
    piso recargado en lo más bajo y adelantado que lo detiene."""
    piso = c["piso"]
    r_piso = dentro.radio_en_z(piso + 0.5)
    if "panal" in c:
        centros, altos = extra
        # celda del frente (la de y más negativa)
        i = min(range(len(centros)), key=lambda k: centros[k][1])
        cy = centros[i][1]
        a_in = c["panal"]["celda"] / 2
        th = inclinacion_en_celda(c["panal"]["celda"], altos[i] - piso)
        by = cy + a_in - LAPIZ_ANCHO / 2 * math.cos(th)
        return (by, piso), (by - math.sin(th) * 10, piso + math.cos(th) * 10), False
    if "rejilla" in c:
        centros = extra
        p = c["rejilla"]
        cy = min(cc[1] for cc in centros
                 if abs(cc[0]) < 1 and math.hypot(*cc) + p["celda"] / 2 < r_piso)
        th = inclinacion_en_celda(p["celda"], p["alto"])
        by = cy + p["celda"] / 2 - LAPIZ_ANCHO / 2 * math.cos(th)
        return (by, piso), (by - math.sin(th) * 10, piso + math.cos(th) * 10), False
    if "muro" in c:
        p = c["muro"]
        return (r_piso - 1.0, piso), (p["y"] + p["grueso"] / 2, p["alto"]), True
    zf = c["labio"][0]
    return (r_piso - 1.0, piso), (-dentro.radio_en_z(zf), zf), True


def recostado(c, dentro):
    """Lápiz recostado hacia atrás: pie pegado al muro, cuerpo recargado
    en el primer punto de la pared de atrás que toca (hasta el labio)."""
    piso, zb = c["piso"], c["labio"][1]
    if "muro" in c:
        y0 = c["muro"]["y"] + c["muro"]["grueso"] / 2 + LAPIZ_ANCHO / 2
    else:                               # sin muro: el pie va hasta el frente
        y0 = -dentro.radio_en_z(piso + 0.5) + 1.0 + LAPIZ_ANCHO / 2
    mejor = None
    z = piso + 20.0
    while z <= zb:
        r = dentro.radio_en_z(z)
        ang = math.atan2(r - y0, z - piso)
        if mejor is None or ang < mejor[0]:
            mejor = (ang, r, z)
        z += 0.5
    return (y0, piso), (mejor[1], mejor[2])


# ── Armar ──────────────────────────────────────────────────────────────────

def propuesta(nombre):
    c = dict(BASE)
    c.update(PROPUESTAS[nombre])
    m, afuera, dentro, plano = cascaron(c)
    assert m.aristas_sueltas() == 0, "cascarón abierto"
    vol = m.volumen()
    extra = None
    if "panal" in c:
        pz, centros, altos = panal(c, dentro, plano)
        vol += pz.volumen()
        m.unir(pz)
        extra = (centros, altos)
    if "rejilla" in c:
        rj, extra = rejilla(c, dentro)
        vol += rj.volumen()
        m.unir(rj)
    if "muro" in c:
        mu = muro(c, dentro)
        vol += mu.volumen()
        m.unir(mu)
    base, apoyo, separar = peor_caida(nombre, c, afuera, dentro, plano, extra)
    atras = recostado(c, dentro) if c["labio"] and "panal" not in c and "rejilla" not in c else None
    (x0, y0, z0), (x1, y1, z1) = m.caja()
    datos = dict(nombre=nombre, ancho=x1 - x0, fondo=y1 - y0, alto=z1 - z0,
                 gramos=vol * PLA, pata=c["pata"], labio=c["labio"],
                 base=base, apoyo=apoyo, separar=separar, atras=atras)
    return m, datos


def hoja(piezas, ruta, tam=480, vistas=((90, 6), (28, 34))):
    """Todas las propuestas con su lápiz: una fila de costado (se lee la
    caída al frente) y otra de 3/4 desde arriba (se ve el interior)."""
    import precheck
    cuadros = []
    for giro, elev in vistas:
        for m, d in piezas:
            lp, punta_desde, ang = lapiz(d["base"], d["apoyo"], separar=d["separar"])
            d["caida"] = ang
            lapices = [(lp, punta_desde)]
            if d.get("atras"):
                la, pa, ang_a = lapiz(*d["atras"], separar=False)
                d["recostado"] = -ang_a
                lapices.append((la, pa))
            v, t = list(m.v), list(m.t)
            col = [render.MATERIAL] * len(m.t)
            for lp, punta_desde in lapices:
                base = len(v)
                v += list(lp.v)
                t += [(a + base, b + base, cc + base) for a, b, cc in lp.t]
                col += ([(236, 178, 48)] * punta_desde
                        + [(214, 168, 120)] * (len(lp.t) - punta_desde))
            cuadros.append(render.render(v, t, tam=tam, suavizado=1, crudo=True,
                                         direccion=render.vector_vista(giro, elev),
                                         colores=col))
    ancho, alto, px = precheck.mosaico(cuadros, len(piezas), tam)
    render.escribir_png(ruta, ancho, alto, px)


# ── Plato de la P2S ────────────────────────────────────────────────────────

PLATO = 256.0
SEPARA = 7.0


def plato_lleno(m):
    """Cuantas copias caben en rejilla sobre el plato, centradas."""
    (x0, y0, _), (x1, y1, _) = m.caja()
    ancho, fondo = x1 - x0, y1 - y0
    nx = int((PLATO - 4 + SEPARA) // (ancho + SEPARA))
    ny = int((PLATO - 4 + SEPARA) // (fondo + SEPARA))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    piezas = []
    for j in range(ny):
        for i in range(nx):
            dx = PLATO / 2 + (i - (nx - 1) / 2) * (ancho + SEPARA) - cx
            dy = PLATO / 2 + (j - (ny - 1) / 2) * (fondo + SEPARA) - cy
            piezas.append(("pieza %d" % (len(piezas) + 1), m, dx, dy))
    return piezas


def armar_3mf(nombre, m, ruta):
    """El .3mf de la propuesta con el plato lleno y el perfil de la P2S del
    portacontroles tejido (misma piel: Arachne 0.62, 2 vueltas, capa 0.24,
    relleno rayo), embebido para que el CLI y Studio laminen con él."""
    import portacontroles_tejido as pt
    png = render.render(m.v, m.t, tam=512, suavizado=2,
                        direccion=render.vector_vista(28, 22),
                        ruta=str(Path(ruta).with_suffix(".png")))
    plato = plato_lleno(m)
    c = dict(BASE)
    c.update(PROPUESTAS[nombre])
    exportar.guardar_3mf(plato, str(ruta), Path(ruta).stem, miniatura=png,
                         notas="%s · portalápices huevo tejido · %d por plato"
                         % (nombre, len(plato)),
                         parametros=dict(c, diseno="portalapices_tejido",
                                         propuesta=nombre))
    pt.embeber_ajustes(ruta, pt.AJUSTES_P2S)
    return len(plato)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", required=True)
    ap.add_argument("--propuesta", default="todas",
                    help="todas o lista separada por comas: " + ", ".join(ORDEN))
    ap.add_argument("--sin-hoja", action="store_true")
    ap.add_argument("--3mf", dest="tres_mf", default=None, metavar="RUTA",
                    help="arma el .3mf con plato lleno de la (única) propuesta")
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    nombres = ORDEN if a.propuesta == "todas" else a.propuesta.split(",")
    piezas = []
    for n in nombres:
        t0 = time.time()
        m, d = propuesta(n)
        exportar.guardar_stl([(n, m, 0.0, 0.0)], str(out / (n + ".stl")), n)
        piezas.append((m, d))
        if a.tres_mf:
            n_plato = armar_3mf(n, m, Path(a.tres_mf).expanduser())
            print("%s → %s (%d por plato)" % (n, a.tres_mf, n_plato))
        print("%-9s %5.1f × %5.1f × %5.1f mm  ~%5.1f g  pata r%.0f  labio %s  %d tri  (%.0f s)"
              % (n, d["ancho"], d["fondo"], d["alto"], d["gramos"], d["pata"],
                 d["labio"], len(m.t), time.time() - t0))
    if not a.sin_hoja:
        hoja(piezas, str(out / "propuestas.png"))
        for _, d in piezas:
            print("%-9s lápiz cae al frente %4.0f° de la vertical" % (d["nombre"], d["caida"])
                  + ("   recostado atrás %4.0f°" % d["recostado"] if d.get("recostado") else ""))


if __name__ == "__main__":
    main()
