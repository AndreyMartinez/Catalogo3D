#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bandeja recibidor con mini florero: guijarro de borde grueso y redondo,
divisor en «S» que reparte un espacio grande (llaves, lentes, cartera) y uno
chico (anillos, monedas), y el divisor termina en un florero delgado de
estría fina torcida que sale del borde, para una rosa o unas florecitas.

Tres cuerpos cerrados que se enciman (bandeja, divisor, florero); el
laminador los junta en una sola pieza. Nada pasa de 45°: sin soportes.

    python3 generadores/bandeja_florero.py --salida /ruta          # STL + render
    python3 generadores/bandeja_florero.py --salida /ruta --vista 30,28
"""

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nucleo import exportar, malla as M, render       # noqa: E402

TAU = 2 * math.pi

P = dict(
    largo=200.0, ancho=125.0, alto=22.0,   # bandeja, mm (largo = frente, x)
    forma=2.6,            # exponente del guijarro: 2 = óvalo, más = más cuadrado
    pared=6.0,            # grueso del borde; arriba es medio círculo
    piso=2.4, curva=7.0,  # curva entre piso y pared por dentro
    # divisor en S: del frente (fracción de x) al florero
    div_x=0.30, div_grueso=4.5, div_baja=3.0, div_pie=2.0,
    # florero: dónde sale del borde (ángulo en el contorno) y cuál (ESTILOS)
    flor_ang=38.0, florero="columna",
    flor_alto=0.0,        # alto del florero en mm; 0 = el del estilo
    estria_paso=2.6,
    puntos=900,
)


# ── Contorno ───────────────────────────────────────────────────────────────

def contorno(p):
    """Puntos del guijarro repartidos por largo de arco, con su normal hacia
    fuera, antihorario."""
    a, b, k = p["largo"] / 2, p["ancho"] / 2, p["forma"]

    def f(t):
        c, s = math.cos(t), math.sin(t)
        return (a * math.copysign(abs(c) ** (2 / k), c),
                b * math.copysign(abs(s) ** (2 / k), s))
    fino = [f(TAU * i / 8000) for i in range(8000)]
    acum = [0.0]
    for i in range(1, len(fino) + 1):
        acum.append(acum[-1] + math.dist(fino[i - 1], fino[i % len(fino)]))
    total, n = acum[-1], p["puntos"]
    pts, j = [], 0
    for i in range(n):
        s = total * i / n
        while acum[j + 1] < s:
            j += 1
        u = (s - acum[j]) / (acum[j + 1] - acum[j])
        x0, y0 = fino[j]
        x1, y1 = fino[(j + 1) % len(fino)]
        pts.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
    g = []
    for i in range(n):
        (xa, ya), (xb, yb) = pts[i - 1], pts[(i + 1) % n]
        tx, ty = xb - xa, yb - ya
        L = math.hypot(tx, ty)
        g.append((pts[i][0], pts[i][1], ty / L, -tx / L))
    return g


def punto_borde(p, g, ang, d):
    """Punto del contorno más cercano al ángulo `ang` (grados), metido `d`."""
    t = math.radians(ang)
    mejor = min(g, key=lambda q: abs(math.atan2(q[1], q[0]) - t))
    x, y, nx, ny = mejor
    return x - d * nx, y - d * ny, nx, ny


# ── Bandeja ────────────────────────────────────────────────────────────────

def _arco(cx, cz, r, a0, a1, n=10):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n),
             cz + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def perfil_bandeja(p):
    """(d hacia dentro, z) de fuera-abajo a piso-dentro."""
    H, t, fp, c = p["alto"], p["pared"], p["piso"], p["curva"]
    r = t / 2
    pts = [(0.6, 0.0), (0.0, 0.6)]
    pts += _arco(r, H - r, r, math.pi, 0.0, 14)[:]          # canto redondo
    pts += _arco(t + c, fp + c, c, math.pi, 1.5 * math.pi, 10)   # curva al piso
    pts.append((t + c + 1.0, fp))
    return pts


def barrer(g, perfil):
    m = M.Malla()
    anillos = [[m.punto(x - d * nx, y - d * ny, z) for x, y, nx, ny in g]
               for d, z in perfil]
    n = len(g)
    for k in range(len(anillos) - 1):
        r0, r1 = anillos[k], anillos[k + 1]
        for i in range(n):
            j = (i + 1) % n
            m.quad(r0[i], r0[j], r1[j], r1[i])
    for anillo, z, abajo in ((anillos[0], perfil[0][1], True),
                             (anillos[-1], perfil[-1][1], False)):
        c = m.punto(0.0, 0.0, z)
        for i in range(n):
            j = (i + 1) % n
            m.cara(c, anillo[j], anillo[i]) if abajo else m.cara(c, anillo[i], anillo[j])
    return _cerrada(m, "bandeja")


def _cerrada(m, nombre):
    if m.aristas_sueltas():
        raise RuntimeError("%s: malla abierta (%d aristas)" % (nombre, m.aristas_sueltas()))
    return m.normalizar()


# ── Divisor en S ───────────────────────────────────────────────────────────

def bezier(P0, P1, P2, P3, n):
    out = []
    for i in range(n + 1):
        u = i / n
        a, b, c, d = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3
        out.append((a * P0[0] + b * P1[0] + c * P2[0] + d * P3[0],
                    a * P0[1] + b * P1[1] + c * P2[1] + d * P3[1]))
    return out


def seccion_divisor(p):
    """(lado, z): pie ensanchado con curva cóncava, muro y lomo redondo."""
    w, fp, pie = p["div_grueso"] / 2, p["piso"], p["div_pie"]
    h = p["alto"] - p["div_baja"]
    der = [(w + pie, fp - 1.0), (w + pie, fp)]
    der += [(w + pie - pie * math.sin(a), fp + pie - pie * math.cos(a))
            for a in [math.pi / 2 * i / 6 for i in range(1, 7)]]
    der += _arco(0.0, h - w, w, 0.0, math.pi / 2, 7)[:-1]
    izq = [(-x, z) for x, z in reversed(der)]
    return der + [(0.0, h)] + izq


def divisor(p, g, flor_c):
    """Del borde del frente al florero, en S."""
    t = p["pared"]
    xf = p["div_x"] * p["largo"] / 2
    # punto del borde de enfrente con x ≈ xf (y negativa)
    frente = min((q for q in g if q[1] < 0), key=lambda q: abs(q[0] - xf))
    x0, y0, nx, ny = frente
    P0 = (x0 - (t * 0.4) * nx, y0 - (t * 0.4) * ny)       # metido en el muro
    P3 = flor_c
    dy = P3[1] - P0[1]
    P1 = (P0[0] - 0.10 * p["largo"], P0[1] + 0.45 * dy)
    P2 = (P3[0] - 0.05 * p["largo"], P3[1] - 0.55 * dy)
    camino = bezier(P0, P1, P2, P3, 90)
    sec = seccion_divisor(p)
    m = M.Malla()
    anillos = []
    for i, (x, y) in enumerate(camino):
        xa, ya = camino[max(0, i - 1)]
        xb, yb = camino[min(len(camino) - 1, i + 1)]
        tx, ty = xb - xa, yb - ya
        L = math.hypot(tx, ty)
        sx, sy = ty / L, -tx / L          # lado derecho
        anillos.append([m.punto(x + l * sx, y + l * sy, z) for l, z in sec])
    n = len(sec)
    for k in range(len(anillos) - 1):
        r0, r1 = anillos[k], anillos[k + 1]
        for i in range(n):
            j = (i + 1) % n
            m.quad(r0[i], r1[i], r1[j], r0[j])
    for anillo, ini in ((anillos[0], True), (anillos[-1], False)):
        cx = sum(m.v[i][0] for i in anillo) / n
        cy = sum(m.v[i][1] for i in anillo) / n
        cz = sum(m.v[i][2] for i in anillo) / n
        c = m.punto(cx, cy, cz)
        for i in range(n):
            j = (i + 1) % n
            m.cara(c, anillo[i], anillo[j]) if ini else m.cara(c, anillo[j], anillo[i])
    return _cerrada(m, "divisor"), camino


# ── Florero ────────────────────────────────────────────────────────────────
#
# El florero es una superficie polar r(ángulo, z) con agujeros verticales que
# bajan desde arriba hasta un poco más arriba del borde de la bandeja. Cada
# estilo es una sola idea de forma.

ESTILOS = {
    # cilindro apenas abombado, estría fina torcida (v1)
    "columna": dict(alto=115.0, r=(15.0, 16.2, 15.4, 13.2), seccion="redonda",
                    estria=0.7, giro=150.0, hueco=16.5),
    # soliflor: panza abajo y cuello delgado para un solo tallo
    "gota": dict(alto=120.0, r=lambda u: (9.8 + 10.7 * math.exp(-((u - 0.2) / 0.28) ** 2)
                                          + 0.8 * max(0.0, (u - 0.88) / 0.12) ** 2),
                 seccion="redonda",
                 estria=0.6, giro=120.0, hueco=9.0),
    # octágono que gira un cuarto de vuelta, caras lisas
    "facetado": dict(alto=115.0, r=(17.5, 18.2, 17.4, 15.6), seccion="octagono",
                     estria=0.0, giro=90.0, hueco=16.5),
    # óvalo plano que gira media vuelta: una cinta torcida
    "cinta": dict(alto=115.0, r=(21.0, 22.0, 21.0, 19.0), seccion="ovalo",
                  estria=0.6, giro=180.0, hueco=13.0),
    # boca abierta (para varias flores): la pared de dentro sigue a la de fuera
    "gota_abierta": dict(alto=120.0,
                         r=lambda u: (12.6 + 7.9 * math.exp(-((u - 0.22) / 0.27) ** 2)
                                      + 4.2 * max(0.0, (u - 0.62) / 0.38) ** 2),
                         seccion="redonda", estria=0.6, giro=120.0, boca="abierta", pared=2.2),
    "cinta_abierta": dict(alto=115.0, r=(21.0, 22.0, 20.5, 23.0), seccion="ovalo",
                          estria=0.6, giro=180.0, boca="abierta", pared=2.2),
    # bajo y ancho, arriba macizo con cinco agujeros (tipo kenzan) para florecitas
    "kenzan": dict(alto=62.0, r=(19.0, 20.5, 20.0, 18.5), seccion="redonda",
                   estria=0.7, giro=90.0, hueco=5.5, agujeros=5, anillo=10.0),
}


def _interp(rs, u):
    """Radio a la altura relativa u: función, o Catmull-Rom entre los puntos
    (sin las mesetas que deja la interpolación coseno)."""
    u = max(0.0, min(1.0, u))
    if callable(rs):
        return rs(u)
    x = u * (len(rs) - 1)
    i = min(int(x), len(rs) - 2)
    t = x - i
    p0, p1, p2 = rs[max(i - 1, 0)], rs[i], rs[i + 1]
    p3 = rs[min(i + 2, len(rs) - 1)]
    return 0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                  + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)


def _seccion(e, a, giro_z):
    """Factor (≤ 1) de la sección en el ángulo a, ya girada."""
    t = a - giro_z
    if e["seccion"] == "octagono":
        n = 8
        lado = TAU / n
        return math.cos(math.pi / n) / math.cos((t % lado) - lado / 2)
    if e["seccion"] == "ovalo":
        q = 0.58                                    # ancho/largo
        return q / math.sqrt((q * math.cos(t)) ** 2 + math.sin(t) ** 2)
    return 1.0


def florero(p, cx, cy, estilo):
    e = ESTILOS[estilo]
    H, rs, hondo = p.get("flor_alto") or e["alto"], e["r"], e["estria"]
    giro = math.radians(e["giro"])
    zf = p["alto"] + 2.0                           # fondo de los agujeros
    r_med = (sum(_interp(rs, k / 20) for k in range(21)) / 21)
    N = max(12, int(round(TAU * r_med / p["estria_paso"]))) if hondo else 0
    na = max(N * 6, 192)
    if e["seccion"] == "octagono":
        na = 8 * 30
    nz = int(H / 0.8)
    m = M.Malla()

    def r_liso(a, z):
        return _interp(rs, z / H) * _seccion(e, a, giro * z / H)

    def r_ext(a, z):
        g = giro * z / H
        r = r_liso(a, z)
        if N:
            r -= hondo * (0.5 - 0.5 * math.cos(N * (a - g)))
        return r

    fuera = []
    for k in range(nz + 1):
        z = H * k / nz
        fuera.append([m.punto(cx + r_ext(TAU * i / na, z) * math.cos(TAU * i / na),
                              cy + r_ext(TAU * i / na, z) * math.sin(TAU * i / na), z)
                      for i in range(na)])
    for k in range(nz):                            # pared de fuera, mira afuera
        r0, r1 = fuera[k], fuera[k + 1]
        for i in range(na):
            j = (i + 1) % na
            m.quad(r0[i], r0[j], r1[j], r1[i])
    c = m.punto(cx, cy, 0.0)                       # base, mira abajo
    for i in range(na):
        m.cara(c, fuera[0][(i + 1) % na], fuera[0][i])

    if e.get("boca") == "abierta":
        _boca_abierta(m, e, fuera, na, H, zf, cx, cy, r_liso)
    else:
        _agujeros(m, e, fuera, H, zf, cx, cy)
    return _cerrada(m, "florero " + estilo), N


def _boca_abierta(m, e, fuera, na, H, zf, cx, cy, r_liso):
    """Hueco liso que sigue la forma de fuera (sin la estría) a `pared` del
    fondo de la estría, del canto de arriba al fondo; el canto es un aro plano."""
    quita = e["pared"] + e["estria"]

    def anillo(z):
        return [m.punto(cx + (r_liso(TAU * i / na, z) - quita) * math.cos(TAU * i / na),
                        cy + (r_liso(TAU * i / na, z) - quita) * math.sin(TAU * i / na), z)
                for i in range(na)]
    nzi = max(2, int((H - zf) / 0.8))
    dentro = [anillo(H - (H - zf) * k / nzi) for k in range(nzi + 1)]
    capas = [fuera[-1]] + dentro                   # canto y luego baja por dentro
    for k in range(len(capas) - 1):
        r0, r1 = capas[k], capas[k + 1]
        for i in range(na):
            j = (i + 1) % na
            m.quad(r0[i], r0[j], r1[j], r1[i])
    c = m.punto(cx, cy, zf)                        # fondo, mira arriba
    for i in range(na):
        m.cara(c, dentro[-1][i], dentro[-1][(i + 1) % na])


def _agujeros(m, e, fuera, H, zf, cx, cy):
    """Uno o varios agujeros cilíndricos en una tapa maciza."""
    rh, nh = e["hueco"] / 2, 32
    n_ag = e.get("agujeros", 1)
    centros = [(cx, cy)]
    if n_ag > 1:
        centros += [(cx + e["anillo"] * math.cos(TAU * k / (n_ag - 1) + 0.4),
                     cy + e["anillo"] * math.sin(TAU * k / (n_ag - 1) + 0.4))
                    for k in range(n_ag - 1)]
    huecos = [[(hx + rh * math.cos(TAU * i / nh), hy + rh * math.sin(TAU * i / nh))
               for i in range(nh)] for hx, hy in centros]

    # tapa de arriba con los agujeros, mira arriba
    clave = {}
    for idx in fuera[-1]:
        clave[(round(m.v[idx][0], 6), round(m.v[idx][1], 6))] = idx
    aros = []
    for h in huecos:
        aro = [m.punto(x, y, H) for x, y in h]
        aros.append(aro)
        for idx in aro:
            clave[(round(m.v[idx][0], 6), round(m.v[idx][1], 6))] = idx
    exterior = [(m.v[i][0], m.v[i][1]) for i in fuera[-1]]
    pts, tris, ok = M.triangular(exterior, huecos)
    if not ok:
        raise RuntimeError("florero: no salió la tapa")
    ids = [clave[(round(x, 6), round(y, 6))] for x, y in pts]
    for i, j, k in tris:
        m.cara(ids[i], ids[j], ids[k])

    nzi = max(2, int((H - zf) / 2.0))
    for aro, (hx, hy), h in zip(aros, centros, huecos):
        capas = [aro] + [[m.punto(x, y, H - (H - zf) * k / nzi) for x, y in h]
                         for k in range(1, nzi + 1)]
        for k in range(nzi):                       # pared del agujero, mira al eje
            r0, r1 = capas[k], capas[k + 1]
            for i in range(nh):
                j = (i + 1) % nh
                m.quad(r0[i], r0[j], r1[j], r1[i])
        c = m.punto(hx, hy, zf)                    # fondo, mira arriba
        for i in range(nh):
            m.cara(c, capas[-1][i], capas[-1][(i + 1) % nh])


# ── Armado ─────────────────────────────────────────────────────────────────

def construir(p):
    g = contorno(p)
    bandeja = barrer(g, perfil_bandeja(p))
    fx, fy, _, _ = punto_borde(p, g, p["flor_ang"], p["pared"] / 2)
    flor, n_estrias = florero(p, fx, fy, p["florero"])
    div, camino = divisor(p, g, (fx, fy))
    return bandeja, div, flor, n_estrias


# ── .3mf de Bambu ─────────────────────────────────────────────────────────

PLATO = 256.0
# Perfil de la Bandeja Zen (P2S, 0.20, PLA Basic, 2 paredes Arachne, 10 %).
AJUSTES = (Path.home() / "Desktop" / "own design 3d" / "Pruebas de productos"
           / "BandejaZen.3mf")
# Costura atrás: con «aligned» los saltos entre paredes dejan pelitos
# (portacubiertos Torsión / trenzado, 11-25).
LAMINADO = {"seam_position": "back"}


def _malla_xml(oid, m):
    partes = ['  <object id="%d" type="model"><mesh><vertices>' % oid]
    partes += ['<vertex x="%.4f" y="%.4f" z="%.4f"/>' % q for q in m.v]
    partes.append('</vertices><triangles>')
    partes += ['<triangle v1="%d" v2="%d" v3="%d"/>' % t for t in m.t]
    partes.append('</triangles></mesh></object>')
    return "\n".join(partes)


def guardar_bambu(ruta, nombre, cuerpos, ajustes, miniatura, params):
    """Un solo objeto con un cuerpo por parte (bandeja, divisor, florero):
    Bambu une las partes del mismo objeto, así sale una pieza. Lleva el
    perfil de `ajustes` con LAMINADO encima; sin el metadato Application,
    Bambu ignora los ajustes y usa los genéricos."""
    import json
    import zipfile
    todo = M.Malla()
    for _, m in cuerpos:
        todo.unir(m)
    (x0, y0, z0), (x1, y1, _) = todo.caja()
    dx, dy = PLATO / 2 - (x0 + x1) / 2, PLATO / 2 - (y0 + y1) / 2
    ns = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
          'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
          'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06"')
    ruta_obj = "/3D/Objects/object_1.model"
    oid = len(cuerpos) + 1
    objetos = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" %s>\n'
               '<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n%s\n'
               '</resources>\n<build/>\n</model>\n'
               % (ns, "\n".join(_malla_xml(i, m.trasladada(dz=-z0))
                                for i, (_, m) in enumerate(cuerpos, 1))))
    comps = "\n".join('   <component p:path="%s" objectid="%d" '
                      'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' % (ruta_obj, i)
                      for i in range(1, len(cuerpos) + 1))
    modelo = ('<?xml version="1.0" encoding="UTF-8"?>\n'
              '<model unit="millimeter" xml:lang="es-MX" %s requiredextensions="p">\n'
              '<metadata name="Application">BambuStudio-02.09.02.00</metadata>\n'
              '<metadata name="BambuStudio:3mfVersion">1</metadata>\n'
              '<metadata name="Title">%s</metadata>\n'
              '<metadata name="Designer">Catálogo 3D</metadata>\n'
              '<metadata name="%s">%s</metadata>\n'
              '<resources>\n <object id="%d" type="model">\n  <components>\n%s\n'
              '  </components>\n </object>\n</resources>\n'
              '<build>\n <item objectid="%d" transform="1 0 0 0 1 0 0 0 1 %.4f %.4f 0" '
              'printable="1"/>\n</build>\n</model>\n'
              % (ns, exportar._escapar(nombre), exportar.CLAVE_PARAMETROS,
                 exportar._escapar(json.dumps(params, sort_keys=True)),
                 oid, comps, oid, dx, dy))
    rels_modelo = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns='
                   '"http://schemas.openxmlformats.org/package/2006/relationships">\n'
                   ' <Relationship Target="%s" Id="rel-1" Type="http://schemas.microsoft.com/'
                   '3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n' % ruta_obj)
    partes = "".join('    <part id="%d" subtype="normal_part">\n'
                     '      <metadata key="name" value="%s"/>\n'
                     '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                     '    </part>\n' % (i, n) for i, (n, _) in enumerate(cuerpos, 1))
    ajustes_obj = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n'
                   '  <object id="%d">\n'
                   '    <metadata key="name" value="%s"/>\n'
                   '    <metadata key="extruder" value="1"/>\n%s  </object>\n'
                   '  <plate>\n    <metadata key="plater_id" value="1"/>\n'
                   '    <model_instance>\n      <metadata key="object_id" value="%d"/>\n'
                   '      <metadata key="instance_id" value="0"/>\n    </model_instance>\n'
                   '  </plate>\n</config>\n'
                   % (oid, exportar._escapar(nombre), partes, oid))
    with zipfile.ZipFile(ajustes) as z:
        cfg = json.loads(z.read("Metadata/project_settings.config"))
    cfg.update(LAMINADO)
    dif = cfg.get("different_settings_to_system") or [""]
    dif[0] = ";".join(sorted(set(filter(None, dif[0].split(";"))) | set(LAMINADO)))
    cfg["different_settings_to_system"] = dif
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", exportar.TIPOS)
        z.writestr("_rels/.rels", exportar.RELS)
        z.writestr("3D/3dmodel.model", modelo)
        z.writestr("3D/_rels/3dmodel.model.rels", rels_modelo)
        z.writestr("3D/Objects/object_1.model", objetos)
        z.writestr("Metadata/model_settings.config", ajustes_obj)
        z.writestr("Metadata/project_settings.config", json.dumps(cfg, indent=4))
        if miniatura:
            z.writestr("Metadata/plate_1.png", miniatura)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=".")
    ap.add_argument("--nombre", default="BandejaFlorero")
    ap.add_argument("--vista", default="-30,30", help="giro,elevación del render")
    ap.add_argument("--3mf", dest="tres_mf", action="store_true",
                    help="además, el .3mf de Bambu con el perfil de AJUSTES")
    ap.add_argument("--ajustes", default=str(AJUSTES))
    for k, v in P.items():
        if isinstance(v, tuple):
            ap.add_argument("--" + k.replace("_", "-"), dest=k, default=",".join(map(str, v)))
        else:
            ap.add_argument("--" + k.replace("_", "-"), dest=k, type=type(v), default=v)
    args = ap.parse_args()
    p = {k: getattr(args, k) for k in P}

    bandeja, div, flor, n_estrias = construir(p)
    todo = M.Malla().unir(bandeja).unir(div).unir(flor)
    sal = Path(args.salida).expanduser()
    sal.mkdir(parents=True, exist_ok=True)
    stl = sal / (args.nombre + ".stl")
    exportar.guardar_stl([("pieza", todo, 0, 0)], stl, args.nombre)
    giro, elev = (float(x) for x in args.vista.split(","))
    png = render.render(todo.v, todo.t, tam=720, suavizado=2,
                        direccion=render.vector_vista(giro, elev),
                        ruta=sal / (args.nombre + ".png"))
    if args.tres_mf:
        if not Path(args.ajustes).exists():
            raise SystemExit("no está %s (perfil de laminado); pasa otro con --ajustes"
                             % args.ajustes)
        params = dict(p, diseno="bandeja_florero")
        tres = sal / (args.nombre + ".3mf")
        guardar_bambu(tres, args.nombre, [("bandeja", bandeja), ("divisor", div),
                                          ("florero", flor)], args.ajustes, png, params)
        print(tres)
    (x0, y0, z0), (x1, y1, z1) = todo.caja()
    vol = sum(m.volumen() for m in (bandeja, div, flor)) / 1000
    print(stl)
    print("  caja %.0f × %.0f × %.0f mm · %d estrías · sólido (con encimes) %.0f cm³ · %d triángulos"
          % (x1 - x0, y1 - y0, z1 - z0, n_estrias, vol, len(todo.t)))


if __name__ == "__main__":
    main()
