#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sujetalibros Arco facetado: un par en espejo. Cada pieza es una «D» de
perfil: una base delgada, una placa vertical donde se apoyan los libros y un
cuarto de arco low-poly que va del extremo de la base a lo alto de la placa.
La base sigue más allá de la placa como pie en L que entra bajo los libros:
el peso de los libros es lo que la sostiene, no el peso del PLA.

Se imprime acostada sobre la espalda (cara de atrás plana). Así el perfil
entero queda en el plano de la placa, las capas corren a lo largo del arco
y nada pasa de 45°: las facetas solo miran hacia arriba o de lado, sin
soportes.

Coordenadas de uso: X hacia los libros, Z arriba, -Y es el frente.
La cara de los libros de la placa está en x = 0.

    python3 sujetalibros_arco.py --salida /ruta            # STL de una pieza + render con libros
    python3 sujetalibros_arco.py --3mf      # 3MF del par acostado en «own design 3d/Pruebas de productos»
"""

import argparse
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nucleo import exportar, malla as M, render       # noqa: E402
import estante_tazas                                  # noqa: E402

# Perfil de la casa: P2S 0.4, 0.20 Standard, Bambu PLA Basic, 2 paredes, 10 %.
AJUSTES = Path.home() / "Desktop" / "own design 3d" / "Portacontroles_Japandi.3mf"
SALIDA = Path.home() / "Desktop" / "own design 3d" / "Pruebas de productos"
LAMINADO = dict(estante_tazas.LAMINADO, seam_position="back")

P = dict(
    alto=140.0,         # de la base a lo alto del arco y de la placa
    ancho=100.0,        # del borde exterior del arco a la cara de los libros
    pie=75.0,           # lo que entra bajo los libros
    fondo=50.0,         # profundidad (de atrás al frente)
    placa=8.0,          # grueso de la placa donde se apoyan los libros
    radio=7.0,          # esquina de arriba de la placa, del lado de los libros
    base=3.0,           # grueso de la base y del pie
    arco=30.0,          # grueso del arco (radial)
    tramos=7,           # tramos del arco: menos tramos, facetas más grandes
    variacion=0.16,     # cuánto cambia cada sección (0 = arco regular)
    hundido=6.0,        # lo más que el frente del arco baja respecto al fondo
    semilla=7,
    hueco=5.0,          # separación entre piezas en la placa de impresión
)


# ── Arco facetado ──────────────────────────────────────────────────────────

def secciones(p):
    """Centro, normal y polígono (u, s) de cada sección del arco.

    u va de dentro (-) a fuera (+) del arco; s de atrás (0) al frente."""
    rnd = random.Random(p["semilla"])
    cx = -p["placa"] / 2.0
    a = p["ancho"] - p["arco"] / 2.0 - p["placa"] / 2.0
    b = p["alto"] - p["arco"] / 2.0
    n = int(p["tramos"])
    paso = (math.pi / 2.0) / n
    salida = []
    for i in range(n + 1):
        t = math.pi - i * paso
        if 0 < i < n:
            t += rnd.uniform(-0.18, 0.18) * paso
        c = (cx + a * math.cos(t), b * math.sin(t))
        nx, nz = b * math.cos(t), a * math.sin(t)       # normal de la elipse
        ln = math.hypot(nx, nz)
        nrm = (nx / ln, nz / ln)
        v = p["variacion"] if 0 < i < n else 0.0
        w = p["arco"] * (1 + rnd.uniform(-v, v))
        d = p["fondo"] - (rnd.uniform(0, p["hundido"]) if 0 < i < n else p["hundido"] / 3)
        cin = w * rnd.uniform(0.22, 0.34)
        cout = w * rnd.uniform(0.22, 0.34)
        lado_in = max(4.0, d * rnd.uniform(0.45, 0.62))
        lado_out = max(4.0, d * rnd.uniform(0.45, 0.62))
        medio_in = d - rnd.uniform(0.12, 0.22) * d       # altura del quiebre entre lado y arista
        medio_out = d - rnd.uniform(0.12, 0.22) * d
        cresta = w * rnd.uniform(-0.18, 0.18)            # arista del frente, corrida de sección a sección
        poli = [(-w / 2, 0.0), (w / 2, 0.0), (w / 2, lado_out),
                (w / 2 - cout, medio_out), (cresta, d),
                (-w / 2 + cin, medio_in), (-w / 2, lado_in)]
        salida.append((c, nrm, poli))
    return salida


def arco(p):
    m = M.Malla()
    anillos = []
    for (cx, cz), (nx, nz), poli in secciones(p):
        anillos.append([m.punto(cx + u * nx, -s, cz + u * nz) for u, s in poli])
    k = len(anillos[0])
    for r0, r1 in zip(anillos, anillos[1:]):
        for j in range(k):
            jj = (j + 1) % k
            m.quad(r0[j], r0[jj], r1[jj], r1[j])
    for j in range(1, k - 1):
        m.cara(anillos[0][0], anillos[0][j + 1], anillos[0][j])
        m.cara(anillos[-1][0], anillos[-1][j], anillos[-1][j + 1])
    return m.normalizar()


def perfil_l(p):
    """Base + pie + placa: un perfil en L extruido a lo largo del fondo."""
    t, T, h = p["placa"], p["base"], p["alto"]
    ch = min(4.0, p["pie"] / 6)       # chaflán en la esquina placa-pie (refuerzo)
    r = min(p["radio"], t)
    esquina = [(-r + r * math.cos(math.radians(g)), h - r + r * math.sin(math.radians(g)))
               for g in range(0, 91, 15)]
    contorno = ([(-p["ancho"], 0.0), (p["pie"], 0.0), (p["pie"], T * 0.5),
                 (p["pie"] - T, T), (ch, T), (0.0, T + ch)] + esquina
                + [(-t, h), (-t, T), (-p["ancho"], T)])
    plano = M.placa(M.orientar(contorno), [], 0.0, p["fondo"])
    m = M.Malla()
    m.v = [(x, -s, z) for x, z, s in plano.v]     # (x, z, s) → (x, -s, z), giro propio
    m.t = list(plano.t)
    return m.normalizar()


def pieza(p):
    return M.Malla().unir(perfil_l(p)).unir(arco(p))


def espejo(m):
    otra = M.Malla()
    otra.v = [(-x, y, z) for x, y, z in m.v]
    otra.t = [(i, k, j) for i, j, k in m.t]
    return otra


def acostada(m):
    """Espalda (y = 0) sobre la cama: (x, y, z) → (x, z, -y)."""
    otra = M.Malla()
    otra.v = [(x, z, -y) for x, y, z in m.v]
    otra.t = list(m.t)
    return otra


def bordes_ok(m):
    """Cada arista dirigida una vez y su inversa una vez: malla cerrada."""
    vistos = {}
    for i, j, k in m.t:
        for a, b in ((i, j), (j, k), (k, i)):
            vistos[(a, b)] = vistos.get((a, b), 0) + 1
    return all(n == 1 and vistos.get((b, a)) == 1 for (a, b), n in vistos.items())


# ── Placa de impresión ─────────────────────────────────────────────────────

def huella(m, celda=1.0):
    """Celdas (x, y) que la pieza tapa vista desde arriba."""
    celdas = set()
    for i, j, k in m.t:
        (ax, ay, _), (bx, by, _), (cx, cy, _) = m.v[i], m.v[j], m.v[k]
        x0, x1 = int(math.floor(min(ax, bx, cx) / celda)), int(math.ceil(max(ax, bx, cx) / celda))
        y0, y1 = int(math.floor(min(ay, by, cy) / celda)), int(math.ceil(max(ay, by, cy) / celda))
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-9:
            continue
        for gx in range(x0, x1 + 1):
            for gy in range(y0, y1 + 1):
                px, py = (gx + 0.5) * celda, (gy + 0.5) * celda
                l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
                l2 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
                if l1 >= -0.05 and l2 >= -0.05 and l1 + l2 <= 1.05:
                    celdas.add((gx, gy))
    return celdas


def girar(m, cuartos):
    otra = M.Malla()
    otra.t = list(m.t)
    v = m.v
    for _ in range(cuartos % 4):
        v = [(-y, x, z) for x, y, z in v]
    otra.v = v
    return otra


def acomodar_par(izq, der, hueco, lado=250.0):
    """Busca dónde poner la pieza derecha junto a la izquierda (acostadas)
    para que el par entre en una placa de `lado`. Devuelve las dos mallas ya
    colocadas, o None si no entran juntas."""
    (x0, y0, _), _ = izq.caja()
    a = izq.trasladada(-x0, -y0, 0)
    ha = huella(a)
    r = int(math.ceil(hueco))
    ha_g = {(x + dx, y + dy) for x, y in ha for dx in range(-r, r + 1)
            for dy in range(-r, r + 1) if dx * dx + dy * dy <= r * r}
    (_, _, _), (ax1, ay1, _) = a.caja()
    mejor = None
    for q in range(4):
        b = girar(der, q)
        (bx0, by0, _), _ = b.caja()
        b = b.trasladada(-bx0, -by0, 0)
        (_, _, _), (bw, bh, _) = b.caja()
        hb = huella(b)
        for ox in range(0, int(lado - bw) + 1, 2):
            for oy in range(0, int(lado - bh) + 1, 2):
                ancho = max(ax1, ox + bw)
                alto = max(ay1, oy + bh)
                if ancho > lado or alto > lado:
                    continue
                if mejor and ancho * alto >= mejor[0]:
                    continue
                if any((x + ox, y + oy) in ha_g for x, y in hb):
                    continue
                mejor = (ancho * alto, b.trasladada(ox, oy, 0))
    if not mejor:
        return None
    return a, mejor[1]


# ── Render con libros ──────────────────────────────────────────────────────

def libro(x0, x1, y0, y1, alto):
    m = M.placa([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [], 0.0, alto)
    return m


def escena(p, izq, der):
    """El par con cinco libros entre medio, para comparar con el concepto."""
    gruesos = [24, 18, 30, 16, 22]
    altos = [128, 118, 132, 122, 112]
    total = sum(gruesos) + 2
    m = M.Malla().unir(izq.trasladada(-total / 2.0, 0, 0))
    m.unir(der.trasladada(total / 2.0, 0, 0))
    x = -total / 2.0 + 1
    for g, h in zip(gruesos, altos):
        m.unir(libro(x, x + g - 0.6, -p["fondo"] - 30, -5, h).trasladada(0, 0, p["base"]))
        x += g
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(SALIDA))
    ap.add_argument("--nombre", default="SujetalibrosArco")
    ap.add_argument("--3mf", dest="tres_mf", action="store_true")
    for k, v in P.items():
        ap.add_argument("--" + k.replace("_", "-"), dest=k, type=type(v), default=v)
    args = ap.parse_args()
    p = {k: getattr(args, k) for k in P}

    izq = pieza(p)
    der = espejo(izq)
    for nombre, m in (("placa en L", perfil_l(p)), ("arco", arco(p))):
        if not bordes_ok(m):
            sys.exit("malla abierta: " + nombre)

    sal = Path(args.salida).expanduser()
    sal.mkdir(parents=True, exist_ok=True)
    exportar.guardar_stl([("izquierda", izq, 0, 0)], sal / (args.nombre + "_izquierda.stl"), args.nombre)
    render.render(*(lambda e: (e.v, e.t))(escena(p, izq, der)), tam=760, suavizado=2,
                  direccion=render.vector_vista(-28, 16), ruta=sal / (args.nombre + "_con_libros.png"))

    vol = (perfil_l(p).volumen() + arco(p).volumen()) / 1000.0     # cm³, con traslape en las uniones
    (x0, y0, z0), (x1, y1, z1) = izq.caja()
    print("  pieza   %.0f × %.0f × %.0f mm (ancho con pie × fondo × alto)  ≈%.0f cm³ macizo  %d triángulos"
          % (x1 - x0, y1 - y0, z1 - z0, vol, len(izq.t)))

    if args.tres_mf:
        par = acomodar_par(acostada(izq), acostada(der), p["hueco"])
        if not par:
            sys.exit("el par no entra en una placa de 250 mm")
        a, b = par
        (ax0, ay0, _), (ax1, ay1, _) = M.Malla().unir(a).unir(b).caja()
        dx, dy = 128.0 - (ax0 + ax1) / 2, 128.0 - (ay0 + ay1) / 2
        ruta = sal / (args.nombre + ".3mf")
        png = render.render(izq.v, izq.t, tam=320, suavizado=1, direccion=render.vector_vista(-28, 16))
        exportar.guardar_3mf([("izquierda", a, dx, dy), ("derecha", b, dx, dy)], ruta, args.nombre,
                             miniatura=png, parametros=p,
                             notas="Sujetalibros Arco facetado: par en espejo, acostado sobre la espalda")
        if not AJUSTES.exists():
            sys.exit("falta el perfil de la casa: %s" % AJUSTES)
        estante_tazas.AJUSTES = AJUSTES
        estante_tazas.aplicar_perfil(ruta, LAMINADO)
        print("  placa   %.0f × %.0f mm con el par" % (ax1 - ax0, ay1 - ay0))
        print(ruta)


if __name__ == "__main__":
    main()
