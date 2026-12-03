#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Organizador de baño «Ola»: la foto de los 3 vasos estriados en charola,
hecha con la piel del Oleaje M y en una sola pared.

Tres lóbulos fundidos en fila: cepillos (izq.), pasta/peine (centro) y
cotonetes (der., más chico). El labio baja en «S» del par alto al chico,
sin escalones. Abajo va una base ceñida aparte (`--base diagonal`), alta
atrás y baja al frente, que sigue al cuerpo con 0.8 mm de holgura.

Pieles: «oleaje», «torsion» (v1) y «japandi» (v2, la publicada: cañas
verticales cada 4.65 mm y base lisa).

Solo biblioteca estándar. Uso:
    python3 generadores/organizador_bano_ola.py --piel japandi --ancho 172 \\
        --fusion 16 --base diagonal [--3mf] [--nombre Organizador_Bano_Japandi]
"""

import argparse
import json
import math
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import disenos                                                    # noqa: E402
import organizador_fregadero_ola as FO                            # noqa: E402
import precheck                                                   # noqa: E402
from nucleo import cuerpo, malla as M, render, exportar           # noqa: E402
from nucleo import borde as BO, contornos as C                    # noqa: E402
from nucleo import bandeja as B                                    # noqa: E402

NOMBRE = "Organizador_Bano_Ola"
SALIDA = Path.home() / "Desktop" / "own design 3d" / "Pruebas de productos"
AJUSTES = SALIDA / "Portacubiertos_Oleaje_M.3mf"     # perfil rápido: 1 vuelta Arachne 0.62
PLATO = 256.0
# Encima del perfil del Oleaje M, lo del Torsión v5 (sin pelitos entre piezas):
# termina cada capa en pared interior, costura atrás y en rampa. El piso del
# cuerpo (1.2 mm, con drenaje) y el de la base (1.6) salen macizos: con
# relleno 0 % y 3 capas abajo quedarían huecos por dentro.
LAMINADO = {"seam_position": "back", "wall_sequence": "inner-outer-inner wall",
            "seam_slope_type": "external", "override_filament_scarf_seam_setting": "1",
            "bottom_shell_layers": "8"}

LOBULOS = [(-64, 0, 40, 37),       # cepillos
           (8, 1, 38, 36),         # pasta / peine
           (73, -1, 30, 29)]       # cotonetes
FUSION = 9.0                       # más = cintura más suave
ANCHO = 186.0                      # con las panzas sale ~196: cabe en la caja 20×16×11
ALTO = 104.0                       # el par alto
BAJO = 70.0                        # el lóbulo de cotonetes
GRUESO = 2.0

# Pieles. «oleaje» = la del Oleaje M (dos panzas, cresta en M); «torsion» =
# la del Portacubiertos Torsión (estría de 16 mm que gira, 1.9 que la sigue
# por dentro) sobre una sola panza suave.
PIELES = {
    "oleaje": dict(perfil_intensidad=0.045),
    "torsion": dict(acabado="torsion", onda_amplitud=0.75, onda_paso=16.0,
                    torsion_vueltas=0.12, acabado_desvanece=10, acabado_cierre=0.0,
                    perfil="barril", perfil_intensidad=0.07, pared=1.9,
                    pared_forma="sigue", pared_copia=1.0, grano=0.5),
    # «japandi» (12-03): cañas verticales densas, las del Spülorganizer y el
    # Portacontroles Japandi (paso 4.65), sin torsión ni panza: pared recta.
    "japandi": dict(acabado="ondulado", onda_amplitud=0.7, onda_paso=4.65,
                    acabado_desvanece=8, acabado_cierre=0.0, perfil="recto",
                    perfil_intensidad=0.0, pared=1.9, pared_forma="sigue",
                    pared_copia=1.0),
}

# Bandejita: la misma planta corrida hacia afuera, lisa y baja, de una sola
# pieza con el cuerpo (no un plato aparte donde se paran vasos).
BANDEJA_HOLGURA = 11.0             # de la planta a la cara de adentro: libra la panza
BANDEJA_ALTO = 12.0
BANDEJA_PARED = 1.9
BANDEJA_ABRE = 1.5                 # el borde se abre hacia arriba
BANDEJA_FUSION = 20.0              # cinturas más suaves que las del cuerpo

# Colores del render (PLA Basic): gris y negro.
GRIS = (168, 168, 164)
NEGRO = (52, 52, 55)
FRANJA = 14.0                      # alto de la «charola» de color (mm)


def S(u):
    u = max(0.0, min(1.0, u))
    return 0.5 - 0.5 * math.cos(math.pi * u)


class Pieza:
    def __init__(self, piel="oleaje", ancho=ANCHO, bajo=BAJO, fusion=FUSION):
        self.ancho, self.bajo = ancho, bajo
        self.f = FO.planta(LOBULOS, fusion)
        pts = [self.f(i / 720) for i in range(720)]
        self.x0, self.x1 = min(q[0] for q in pts), max(q[0] for q in pts)
        self.y0, self.y1 = min(q[1] for q in pts), max(q[1] for q in pts)
        self.esc = ancho / (self.x1 - self.x0)          # misma escala en x e y
        self.fondo = (self.y1 - self.y0) * self.esc
        C.CONTORNOS["bano_ola"] = ("Baño ola", lambda p: C._escalar(
            C._encajar(self.f), p["ancho"], p["fondo"]))
        BO.BORDES["bano_ola"] = (
            "Baño ola", lambda p, anillo, alto: [self.labio(x, y) for x, y, *_ in anillo])
        # Cinturas: donde la planta es más angosta entre dos centros.
        self.cinturas = []
        for (a, *_), (b, *_) in zip(LOBULOS, LOBULOS[1:]):
            arriba = [q for q in pts if q[1] > 0 and a < q[0] < b]
            self.cinturas.append(self.fin(*min(arriba, key=lambda q: q[1]))[0])
        self.p = disenos.normalizar(dict(
            disenos.POR_CLAVE["portacubiertos_oleaje_m"]["valores"],
            ancho=ancho, fondo=self.fondo, alto=ALTO, ranuras=1, filas=1,
            **PIELES[piel]))

    def fin(self, x, y):
        return ((x - (self.x0 + self.x1) / 2) * self.esc,
                (y - (self.y0 + self.y1) / 2) * self.esc)

    def labio(self, x, y):
        c = self.cinturas[1]
        return self.bajo + (ALTO - self.bajo) * (1 - S((x - c + 22) / 44))

    def construir(self, extra, mod_p=None):
        p = dict(self.p, contorno="bano_ola", **extra)
        if mod_p:
            p.update(mod_p)
        return cuerpo.construir(p)


def armar(piel="oleaje", ancho=ANCHO, bajo=BAJO, fusion=FUSION, bandeja=False,
          drenaje=False):
    pz = Pieza(piel, ancho, bajo, fusion)
    extra = {"borde": "bano_ola", "borde_hondura": 0.3, "desvanece_al_labio": True}
    if drenaje:
        extra.update(drenaje_diametro=DRENAJE, drenaje_separacion=DRENAJE_SEP,
                     drenaje_evitar_x=costillas_x(pz))
    casco, d = pz.construir(extra)
    for a in d["avisos"]:
        print("  aviso:", a)
    pieza = M.Malla().unir(casco)
    tx = FO.capturar_divisores(pz, 0)
    techo = lambda x, y: pz.labio(x, y) - 5.0
    piso = lambda x, y: 0.0
    for c in pz.cinturas:
        pieza.unir(FO.tabique(tx, 0, c, -300, 300, piso, techo))
    if bandeja:
        pieza.unir(bandejita(pz, float(pz.p["piso"])))
    return pieza, pz


def bandejita(pz, piso):
    """Plato bajo con la silueta del cuerpo corrida hacia afuera."""
    def contorno(sale):
        d = sale / pz.esc
        f = FO.planta([(cx, cy, a + d, b + d) for cx, cy, a, b in LOBULOS],
                      BANDEJA_FUSION)
        return [pz.fin(*f(i / 240)) for i in range(240)]
    h, w, a = BANDEJA_HOLGURA, BANDEJA_PARED, BANDEJA_ABRE
    m = M.Malla()
    e0 = B._aro(m, contorno(h + w), 0.0)
    e1 = B._aro(m, contorno(h + w + a), BANDEJA_ALTO)
    i1 = B._aro(m, contorno(h + a), BANDEJA_ALTO)
    p_in = contorno(h)
    i0 = B._aro(m, p_in, piso)
    for k in range(len(e0)):
        j = (k + 1) % len(e0)
        m.quad(e0[k], e0[j], e1[j], e1[k])            # cara de afuera
        m.quad(i1[k], i1[j], i0[j], i0[k])            # cara de adentro
        m.quad(e1[k], e1[j], i1[j], i1[k])            # canto
    B._abanico(m, e0, contorno(h + w), 0.0, False)
    B._abanico(m, i0, p_in, piso, True)
    m.normalizar()
    return m


# ── Base ceñida: el cuerpo se asienta en ella como el huevo en su copa ──────
# (como la bandeja del Portacepillos Flor). Pieza aparte; la pared de adentro
# sigue al cuerpo a cada altura con HOLGURA, así no queda espacio de sobra.
HOLGURA = 0.8
BASE_PISO = 1.6
BASE_PARED = 2.0
NB = 1080                                  # rayos alrededor (estría de 4.6 mm)
# Drenaje: agujeros en el piso del cuerpo; el agua cae a la base. Las
# costillas de la base lo levantan para que no se quede parado en el charco
# (como las patas de la bandeja del Portacepillos Flor).
DRENAJE = 4.0
DRENAJE_SEP = 11.0
COSTILLA = 1.6                             # alto
COSTILLA_ANCHO = 2.0
# Base «diagonal»: alta atrás y baja al frente con una S suave, en la misma
# proporción que la bandeja del Portacepillos Flor (34/18 sobre vasos de 76).
DIAG_ATRAS = 46.0
DIAG_FRENTE = 24.0


class Rayos:
    """Rayo b: sale de O[b] (sobre el eje largo) en la dirección N[b], la
    normal de una elipse de semiejes a, b ajustada a la planta. Desde un solo
    centro, en las cinturas el rayo rozaba el lóbulo de lado y la base sacaba
    «orejas»; las normales de la elipse pegan de frente en cada lóbulo y no
    se cruzan fuera de ella."""

    def __init__(self, m):
        (x0, y0, _), (x1, y1, _) = m.caja()
        self.a, self.b = (x1 - x0) / 2, (y1 - y0) / 2
        self.c = (self.a ** 2 - self.b ** 2) / self.a
        self.dt = 2 * math.pi / NB
        self.O, self.N = [], []
        for k in range(NB):
            t = (k + 0.5) * self.dt
            nx, ny = self.b * math.cos(t), self.a * math.sin(t)
            L = math.hypot(nx, ny)
            self.O.append((self.c * math.cos(t), 0.0))
            self.N.append((nx / L, ny / L))

    def t_de(self, x, y):
        """Parámetro del punto más cercano de la elipse (Newton)."""
        a, b = self.a, self.b
        t = math.atan2(a * y, b * x)
        for _ in range(6):
            st, ct = math.sin(t), math.cos(t)
            g = (b * b - a * a) * st * ct + a * x * st - b * y * ct
            dg = (b * b - a * a) * (ct * ct - st * st) + a * x * ct + b * y * st
            if abs(dg) < 1e-9:
                break
            t -= g / dg
        return t

    def bin(self, x, y):
        return int(math.floor(self.t_de(x, y) / self.dt)) % NB

    def punto(self, k, r):
        return (self.O[k][0] + r * self.N[k][0], self.O[k][1] + r * self.N[k][1])


def _cortes(m, zmax, paso):
    """(k, [(x, y), …]) por triángulo y plano z = k·paso."""
    nz = int(zmax / paso) + 1
    for ia, ib, ic in m.t:
        P = (m.v[ia], m.v[ib], m.v[ic])
        z0 = min(p[2] for p in P)
        if z0 > zmax:
            continue
        z1 = max(p[2] for p in P)
        for k in range(max(0, int(math.ceil(z0 / paso))), min(nz - 1, int(z1 / paso)) + 1):
            zc = k * paso
            pts = []
            for a, b in ((0, 1), (1, 2), (2, 0)):
                (xa, ya, za), (xb, yb, zb) = P[a], P[b]
                if za == zb or (za - zc) * (zb - zc) > 0:
                    continue
                t = (zc - za) / (zb - za)
                pts.append((xa + t * (xb - xa), ya + t * (yb - ya)))
            if len(pts) >= 2:
                pts.append(((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2))
            yield k, pts


def costillas_x(pz):
    """Debajo de los dos tabiques y en el centro de los lóbulos de las puntas."""
    return sorted(pz.cinturas + [pz.fin(LOBULOS[0][0], 0)[0], pz.fin(LOBULOS[-1][0], 0)[0]])


def envolvente(m, ry, zmax, paso=1.0):
    """r[k][b]: lo más lejos que llega el cuerpo por el rayo b a la altura
    k·paso, suavizado (de aquí sale la parábola; lo fino lo pone `requerido`)."""
    nz = int(zmax / paso) + 1
    r = [[0.0] * NB for _ in range(nz)]
    for k, pts in _cortes(m, zmax, paso):
        fila = r[k]
        for x, y in pts:
            bb = ry.bin(x, y)
            ox, oy = ry.O[bb]
            nx, ny = ry.N[bb]
            rr = (x - ox) * nx + (y - oy) * ny
            if rr > fila[bb]:
                fila[bb] = rr
    for k in range(nz):
        fila = r[k]
        llenos = [bb for bb in range(NB) if fila[bb] > 0.0]
        if not llenos:
            continue
        for i, a0 in enumerate(llenos):          # rayos vacíos: interpolados
            a1 = llenos[(i + 1) % len(llenos)]
            hueco = (a1 - a0) % NB
            for j in range(1, hueco):
                t = j / hueco
                fila[(a0 + j) % NB] = fila[a0] + t * (fila[a1] - fila[a0])
        r[k] = [sum(fila[(bb + j) % NB] for j in range(-6, 7)) / 13 for bb in range(NB)]
    return r, paso


def requerido(m, ry, zmax, h, paso=1.0, ancho=14):
    """q[k][b]: lo mínimo que debe salir la cara de adentro de la base por el
    rayo b a la altura k·paso para librar el cuerpo con `h` de holgura.
    Exacto, sin promediar: cada punto del corte es un disco de radio h y el
    rayo debe salir de él (un promedio se quedaba corto donde la pared va
    sesgada). Acumulado hacia arriba: lo de abajo pasa por ahí al meterlo."""
    nz = int(zmax / paso) + 1
    q = [[0.0] * NB for _ in range(nz)]
    for k, pts in _cortes(m, zmax, paso):
        fila = q[k]
        for x, y in pts:
            b0 = ry.bin(x, y)
            for j in range(-ancho, ancho + 1):
                bb = (b0 + j) % NB
                ox, oy = ry.O[bb]
                nx, ny = ry.N[bb]
                dx, dy = x - ox, y - oy
                s = dx * ny - dy * nx
                if abs(s) >= h:
                    continue
                rr = dx * nx + dy * ny + math.sqrt(h * h - s * s)
                if rr > fila[bb]:
                    fila[bb] = rr
    for k in range(1, nz):
        q[k] = [max(a, b) for a, b in zip(q[k], q[k - 1])]
    return q, paso


def cuerpo_liso(pz):
    """El mismo cuerpo sin la estría: de él sale el asiento (más el relieve)."""
    casco, _ = pz.construir({"borde": "bano_ola", "borde_hondura": 0.3,
                             "desvanece_al_labio": True, "acabado": "liso"})
    return casco


def _suave(vals, w, fn=None):
    n = len(vals)
    if fn is max:
        return [max(vals[(i + j) % n] for j in range(-w, w + 1)) for i in range(n)]
    return [sum(vals[(i + j) % n] for j in range(-w, w + 1)) / (2 * w + 1) for i in range(n)]


def asiento_de(liso, texturado, zmax=40.0):
    """Radio del asiento por rayo como parábola en z: r(z) = c0 + c1·z + c2·z².
    Se ajusta al cuerpo liso, se sube lo que la estría sale de verdad en cada
    rayo (en las cinturas el rayo va sesgado y la cresta sale más que la
    amplitud) y se suaviza de rayo a rayo; la pared queda tersa, sin copiar
    escalones de la malla."""
    ry = Rayos(liso)
    env, paso = envolvente(liso, ry, zmax)
    req, _ = requerido(texturado, ry, zmax, HOLGURA)
    nz = len(env)
    zs = [k * paso for k in range(nz)]
    # Mínimos cuadrados con la misma matriz para todos los rayos.
    S = [[sum(z ** (i + j) for z in zs) for j in range(3)] for i in range(3)]

    def resolver(A, y):
        A = [fila[:] + [v] for fila, v in zip(A, y)]
        for i in range(3):
            piv = A[i][i]
            A[i] = [v / piv for v in A[i]]
            for j in range(3):
                if j != i:
                    f = A[j][i]
                    A[j] = [a - f * b for a, b in zip(A[j], A[i])]
        return [A[i][3] for i in range(3)]

    coef = []
    for b in range(NB):
        y = [sum(env[k][b] * zs[k] ** i for k in range(nz)) for i in range(3)]
        coef.append(resolver(S, y))
    coef = [_suave([c[i] for c in coef], 8) for i in range(3)]

    def pol(b, z):
        return coef[0][b] + coef[1][b] * z + coef[2][b] * z * z
    # Máximo ±10 y luego promedio ±10: nunca queda debajo de lo que falta.
    falta = [max(req[k][b] - HOLGURA - pol(b, zs[k]) for k in range(nz)) for b in range(NB)]
    falta = _suave(_suave(falta, 10, max), 10)
    c0 = [coef[0][b] + falta[b] for b in range(NB)]

    def r(b, z):
        z = min(max(z, 0.0), zmax)
        # creciente: más allá del vértice de la parábola, se queda plana
        if coef[2][b] < 0 and coef[1][b] > 0:
            z = min(z, -coef[1][b] / (2 * coef[2][b]))
        return c0[b] + coef[1][b] * z + coef[2][b] * z * z
    r.rayos = ry
    return r


def base_cenida(pz, asiento_env, estilo, alza=BASE_PISO, piso=None, costillas=()):
    """Base de 4 estilos que abraza el cuerpo. Devuelve la malla de la base.
    `alza`: a qué altura se apoya el cuerpo; `piso`: cara de arriba del piso
    (más bajo que `alza` cuando lleva costillas)."""
    piso = alza if piso is None else piso
    r_cuerpo = asiento_env
    ry = r_cuerpo.rayos

    def asiento(b, z):
        return r_cuerpo(b, z - alza) + HOLGURA

    # Alto del borde en cada rayo, según el estilo.
    xy0 = [ry.punto(b, asiento(b, 0)) for b in range(NB)]
    fondo = max(abs(y) for _, y in xy0)
    centros = [pz.fin(cx, 0)[0] for cx, _, _, _ in LOBULOS]

    def alto(b):
        x, y = xy0[b]
        if estilo == "copa":                        # pareja, como una copa
            return 20.0
        if estilo == "ola":                         # atrás alta, adelante baja, cae en las cinturas
            s = 0.5 + 0.5 * math.sin(math.pi / 2 * max(-1.0, min(1.0, y / fondo)))
            u = min(abs(x - c) for c in pz.cinturas)
            return 14 + 14 * s - 6 * math.exp(-(u / 14) ** 2)
        if estilo == "petalos":                     # un pétalo por lóbulo, adelante y atrás
            u = min(abs(x - c) for c in centros)
            return 11 + 19 * math.cos(min(math.pi / 2, u / 26.0 * math.pi / 2)) ** 2
        if estilo == "estriada":
            return 22.0
        if estilo == "diagonal":                    # como la bandeja del Trenzado y del Flor
            s = 0.5 + 0.5 * math.sin(math.pi / 2 * max(-1.0, min(1.0, y / fondo)))
            return DIAG_FRENTE + (DIAG_ATRAS - DIAG_FRENTE) * s
        raise ValueError(estilo)
    h = [alto(b) for b in range(NB)]
    r_lab = BASE_PARED / 2

    # Estría vertical por fuera (estilo «estriada»): media caña cada ~4.6 mm.
    per = sum(math.dist(xy0[b], xy0[(b + 1) % NB]) for b in range(NB))
    n_est = max(8, int(round(per / 4.6)))
    s_acum, acc = [], 0.0
    for b in range(NB):
        s_acum.append(acc / per)
        acc += math.dist(xy0[b], xy0[(b + 1) % NB])

    def surco(b, z, hb):
        if estilo != "estriada":
            return 0.0
        f = min(1.0, max(0.0, (z - 1.5) / 3), max(0.0, (hb - r_lab - z) / 3))
        return 1.2 * f * (0.5 - 0.5 * math.cos(2 * math.pi * n_est * s_acum[b]))

    m = M.Malla()
    filas = []

    def fila(desf, z_de, afuera=False):
        anillo = []
        for b in range(NB):
            z = z_de(b)
            r = asiento(b, z) + desf - (surco(b, z, h[b]) if afuera else 0.0)
            x, y = ry.punto(b, r)
            anillo.append(m.punto(x, y, z))
        filas.append(anillo)

    W = BASE_PARED
    fila(W - 1.0, lambda b: 0.0)
    fila(W - 0.3, lambda b: 0.3)
    tr = 30 if estilo == "estriada" else 14
    for j in range(tr + 1):
        t = j / tr
        fila(W, lambda b, t=t: 1.0 + t * (h[b] - r_lab - 1.0), afuera=True)
    for j in range(1, 10):
        phi = math.pi * j / 10
        fila(r_lab + r_lab * math.cos(phi), lambda b, phi=phi: h[b] - r_lab + r_lab * math.sin(phi))
    for j in range(15):
        t = j / 14
        fila(0.0, lambda b, t=t: h[b] - r_lab - t * (h[b] - r_lab - alza))
    if piso < alza - 0.05:
        fila(0.0, lambda b: piso)
    for a, bb in zip(filas, filas[1:]):
        for k in range(NB):
            k2 = (k + 1) % NB
            m.quad(a[k], a[k2], bb[k2], bb[k])
    for anillo, abajo in ((filas[0], True), (filas[-1], False)):
        poly = [m.v[i][:2] for i in anillo]
        _, tris, ok = M.triangular(poly)
        assert ok, "no se pudo triangular el piso de la base"
        for i, j, k in tris:
            a, bb, c = anillo[i], anillo[j], anillo[k]
            m.cara(a, c, bb) if abajo else m.cara(a, bb, c)
    m.normalizar()

    # Costillas: tiras de lado a lado, metidas 1 mm en la pared.
    suelo = [(m.v[i][0], m.v[i][1]) for i in filas[-1]]
    for xc in costillas:
        cortes = []
        for (xa, ya), (xb, yb) in zip(suelo, suelo[1:] + suelo[:1]):
            if (xa - xc) * (xb - xc) < 0:
                cortes.append(ya + (xc - xa) / (xb - xa) * (yb - ya))
        y_lo, y_hi = min(cortes) - 1.0, max(cortes) + 1.0
        w = COSTILLA_ANCHO / 2
        m.unir(M.placa(M.orientar([(xc - w, y_lo), (xc + w, y_lo), (xc + w, y_hi),
                                   (xc - w, y_hi)]), [], piso - 0.2, alza))
    return m


def guardar_3mf(ruta, nombre, piezas, miniatura, params, ajustes=AJUSTES):
    """Cuerpo y base como objetos aparte en un plato de la P2S, con el perfil
    de `ajustes` y LAMINADO encima. Sin el metadato Application el CLI de
    Bambu ignora project_settings.config."""
    from portacepillos_rapido import ajustes_por_objeto
    exportar.guardar_3mf(piezas, ruta, nombre, miniatura=miniatura, notas=nombre,
                         parametros=params)
    with zipfile.ZipFile(ajustes) as z:
        cfg = json.loads(z.read("Metadata/project_settings.config"))
    cfg.update(LAMINADO)
    dif = cfg.get("different_settings_to_system") or [""]
    dif[0] = ";".join(sorted(set(filter(None, dif[0].split(";"))) | set(LAMINADO)))
    cfg["different_settings_to_system"] = dif
    with zipfile.ZipFile(ruta) as z:
        todo = {n: z.read(n) for n in z.namelist()}
    modelo = todo["3D/3dmodel.model"].decode("utf-8").replace(
        '<metadata name="Title">',
        '<metadata name="Application">BambuStudio-02.09.02.62</metadata>\n'
        '<metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        '<metadata name="Title">', 1)
    todo["3D/3dmodel.model"] = modelo.encode("utf-8")
    todo["Metadata/model_settings.config"] = ajustes_por_objeto(modelo)
    todo["Metadata/project_settings.config"] = json.dumps(cfg, indent=4).encode("utf-8")
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in todo.items():
            z.writestr(n, b)


def en_plato(mallas, hueco=8.0):
    """Las piezas en columna (y), centradas en el plato."""
    cajas = [m.caja() for _, m in mallas]
    fondos = [c[1][1] - c[0][1] for c in cajas]
    total = sum(fondos) + hueco * (len(mallas) - 1)
    assert total <= PLATO - 10, "no caben en el plato: %.0f mm" % total
    y = PLATO / 2 - total / 2
    salida = []
    for (nom, m), ((x0, y0, _), (x1, y1, _)), f in zip(mallas, cajas, fondos):
        salida.append((nom, m, PLATO / 2 - (x0 + x1) / 2, y + f / 2 - (y0 + y1) / 2))
        y += f + hueco
    return salida


def colores(m, franja, abajo, arriba):
    return [abajo if (m.v[a][2] + m.v[b][2] + m.v[c][2]) / 3 < franja else arriba
            for a, b, c in m.t]


def mosaico_color(m, cols, ruta, tam=420):
    cuadros = [render.render(m.v, m.t, tam=tam, suavizado=1, colores=cols,
                             direccion=render.vector_vista(g, e), crudo=True)
               for _, g, e in precheck.VISTAS]
    an, al, px = precheck.mosaico(cuadros, 3, tam)
    render.escribir_png(ruta, an, al, px)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=str(SALIDA))
    ap.add_argument("--nombre", default=NOMBRE)
    ap.add_argument("--piel", default="oleaje", choices=sorted(PIELES))
    ap.add_argument("--ancho", type=float, default=ANCHO, help="planta sin el relieve")
    ap.add_argument("--bajo", type=float, default=BAJO,
                    help="alto del lóbulo chico (= %.0f: boca pareja)" % ALTO)
    ap.add_argument("--fusion", type=float, default=FUSION, help="más = cintura más suave")
    ap.add_argument("--bandeja", action="store_true", help="con bandejita lisa abajo")
    ap.add_argument("--bases", action="store_true",
                    help="las 4 bases ceñidas (copa, ola, pétalos, estriada) lado a lado")
    ap.add_argument("--base", choices=["copa", "ola", "petalos", "estriada", "diagonal"],
                    help="cuerpo con drenaje + esa base ceñida con costillas (STL para precheck)")
    ap.add_argument("--3mf", dest="tresmf", action="store_true",
                    help="con --base: el .3mf del plato (base + cuerpo), .png y .stl")
    ap.add_argument("--dos-colores", action="store_true",
                    help="las tres combinaciones de gris y negro")
    a = ap.parse_args()

    pieza, pz = armar(a.piel, a.ancho, a.bajo, a.fusion, a.bandeja, drenaje=bool(a.base))
    (x0, y0, z0), (x1, y1, z1) = pieza.caja()
    carpeta = Path(a.salida).expanduser()
    carpeta.mkdir(parents=True, exist_ok=True)
    base = carpeta / a.nombre
    print("  %.1f × %.1f × %.1f mm; malla maciza %.0f cm³; cinturas en x = %s"
          % (x1 - x0, y1 - y0, z1 - z0, pieza.volumen() / 1000,
             ", ".join("%.1f" % c for c in pz.cinturas)))

    if a.base:
        alza = BASE_PISO + COSTILLA
        env = asiento_de(cuerpo_liso(pz), pieza, zmax=DIAG_ATRAS + 6 if a.base == "diagonal" else 40.0)
        b = base_cenida(pz, env, a.base, alza=alza, piso=BASE_PISO, costillas=costillas_x(pz))
        arriba = M.Malla().unir(pieza)
        arriba.v = [(x, y, z + alza) for x, y, z in arriba.v]
        juego = M.Malla().unir(b).unir(arriba)
        (bx0, by0, _), (bx1, by1, bz1) = b.caja()
        (jx0, jy0, _), (jx1, jy1, jz1) = juego.caja()
        print("  base %s %.1f × %.1f × %.1f mm; juego %.1f × %.1f × %.1f mm"
              % (a.base, bx1 - bx0, by1 - by0, bz1, jx1 - jx0, jy1 - jy0, jz1))
        if not a.tresmf:
            for suf, mm in (("juego", juego), ("cuerpo", pieza), ("base", b)):
                exportar.guardar_stl([(suf, mm, 0, 0)], Path("%s_%s.stl" % (base, suf)), a.nombre)
                print("%s_%s.stl" % (base, suf))
            return
        ruta = base.with_suffix(".3mf")
        png = render.render(juego.v, juego.t, tam=512, suavizado=2,
                            direccion=render.vector_vista(30, 26), ruta=ruta.with_suffix(".png"))
        piezas = en_plato([("base", b), ("cuerpo", pieza)])
        params = {"diseno": "organizador_bano_ola", "piel": a.piel, "ancho": a.ancho,
                  "bajo": a.bajo, "fusion": a.fusion, "base": a.base, "holgura": HOLGURA,
                  "drenaje": DRENAJE, "costilla": COSTILLA,
                  "diag_atras": DIAG_ATRAS, "diag_frente": DIAG_FRENTE}
        guardar_3mf(ruta, a.nombre, piezas, png, params)
        exportar.guardar_stl([("juego", juego, 0, 0)], ruta.with_suffix(".stl"), a.nombre)
        print(ruta)
        return
    if a.bases:
        estilos = ["copa", "ola", "petalos", "estriada"]
        cuadros = []
        env = asiento_de(cuerpo_liso(pz), pieza)
        for e in estilos:
            b = base_cenida(pz, env, e)
            junto = M.Malla().unir(b)
            arriba = M.Malla().unir(pieza)
            arriba.v = [(x, y, z + BASE_PISO) for x, y, z in arriba.v]
            junto.unir(arriba)
            (bx0, by0, _), (bx1, by1, bz1) = b.caja()
            print("  %-9s base %.1f × %.1f × %.1f mm; juego alto %.1f"
                  % (e, bx1 - bx0, by1 - by0, bz1, z1 + BASE_PISO))
            exportar.guardar_stl([("base", b, 0, 0), ("cuerpo", arriba, 0, 0)],
                                 Path(str(base) + "_" + e + ".stl"), a.nombre)
            cuadros.append(render.render(junto.v, junto.t, tam=560, suavizado=2,
                                         colores=[GRIS] * len(junto.t),
                                         direccion=render.vector_vista(25, 22), crudo=True))
        an, al, px = precheck.mosaico(cuadros, 2, 560)
        render.escribir_png(str(base) + ".bases.png", an, al, px)
        print(str(base) + ".bases.png")
        return
    if a.dos_colores:
        opciones = [colores(pieza, FRANJA, NEGRO, GRIS),    # gris con charola negra
                    colores(pieza, FRANJA, GRIS, NEGRO),    # negro con charola gris
                    colores(pieza, 52.0, NEGRO, GRIS)]      # mitad: panza negra
    else:
        opciones = [[GRIS] * len(pieza.t)]
    cuadros = [render.render(pieza.v, pieza.t, tam=520, suavizado=2, colores=c,
                             direccion=render.vector_vista(30, 24), crudo=True)
               for c in opciones]
    an, al, px = precheck.mosaico(cuadros, len(cuadros), 520)
    render.escribir_png(str(base) + ".png", an, al, px)
    mosaico_color(pieza, opciones[0], str(base) + ".precheck.png")
    exportar.guardar_stl([("pieza", pieza, 0, 0)], base.with_suffix(".stl"), a.nombre)
    print(str(base) + ".png")
    print(str(base) + ".precheck.png")


if __name__ == "__main__":
    main()
