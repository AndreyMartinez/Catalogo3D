#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Portacontroles japandi: caja de esquinas muy redondas con estría de cañas
verticales arriba, una banda lisa abajo al ras de las crestas y cuatro
patitas cónicas.

Sale de una foto de referencia (11-29, un portacepillos blanco moteado con
patas de madera). Por dentro, compartimentos en fila del ancho de los del
Portacontroles Tejido (v1: tres en 150 mm; v2, «más largo»: cuatro en 200),
con el piso subido para que los controles chicos no se pierdan al fondo.

    python3 portacontroles_japandi.py --salida /ruta --nombre MiPieza
    python3 portacontroles_japandi.py --alto 110 --sin-patas --3mf

Por defecto escribe el STL armado (caja + patas puestas) y la miniatura,
que es lo que pide el precheck. El .3mf solo con --3mf, ya con el visto
bueno: ahí van la caja y las patas por separado, las patas de pie con el
perno hacia arriba, del mismo negro que la caja (11-29: el usuario las
quiere negras; el proyecto lleva el filamento en negro para verlo así).

Pared: mide `valle` parejo; la caña sale `relieve` y la cara de adentro la sigue (v3).
En la banda lisa la cara de adentro sigue a la de afuera, así la pared mide
lo mismo (`valle`) y no se llena de relleno de hueco. Justo bajo el
arranque de la estría la cara de adentro se mete en rampa (menos de 45°).
Las patas entran en agujeros ciegos del fondo, que es macizo de 6 mm.
"""

import argparse
import json
import math
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nucleo import exportar, malla as M, render        # noqa: E402
import portacontroles_tejido as T                       # noqa: E402

DENSIDAD = 1.24          # g/cm³, PLA

P = {
    "ancho": 161.0,          # v6: 163.8 con las cañas; los controles van de
                             # lado (canto al frente), huecos de 37 como el
                             # Loop. v5: 194, huecos de 45.3 (control de
                             # frente); v2-v4: 200 (no cabía en la caja); v1: 150
    "fondo": 76.0,           # v4: adentro 72, control de panza o dos de
                             # ladito; 3 por plato (v2-v3: 90, 2 por plato)
    "huecos": 4,             # compartimentos en fila, todos del mismo ancho
    "redondeo": 22.0,        # radio de las esquinas en planta (foto: muy
                             # redondas, casi media caña en los costados)
    "alto": 100.0,           # de la caja, sin patas (v4; v1-v3: 120)
    "banda": 0.34,           # alto de la banda lisa, en fracción del alto
    "paso": 4.65,            # entre cañas (estría japandi aprobada 10-25)
    "relieve": 1.4,          # lo que sale la caña sobre el valle
    "valle": 2.0,            # pared en el valle: 2 vueltas, 4 hilos macizos
    "vueltas": 2,            # wall_loops por lado (2 = 4 hilos en la pared)
    "canto": 5.0,            # radio del canto de abajo de la banda
    "piso": 6.0,             # fondo macizo donde entran las patas
    "divisor": 3.0,
    "filete": 3.0,
    "baja_divisor": 12.0,    # los divisores quedan bajo el borde
    "alza": 10.0,            # piso de los compartimentos sobre el fondo
                             # (v4: 84 de hondo; v1-v3: 16)
    "pata_alto": 12.0,
    "pata_arriba": 7.5,      # radio donde toca la caja
    "pata_abajo": 5.5,       # radio en la mesa
    "perno": 3.0,            # radio del perno (agujero +0.2 de holgura)
    "perno_largo": 4.5,
    "pata_x": 22.0,          # centro de la pata, desde la orilla de la caja
    "pata_y": 18.0,
    "puntos_cana": 8,
}


# ── Caja ──────────────────────────────────────────────────────────────────

def cana(p, s):
    """Lo que sale la pared en el arco s, en mm: cañas redondas con el surco
    angosto entre ellas (medio óvalo)."""
    u = (s / p["paso"]) % 1.0 - 0.5
    q = 1 - (2 * u / 0.94) ** 2
    return p["relieve"] * math.sqrt(q) if q > 0 else 0.0


def canto(p, z):
    """Lo que se mete el canto de abajo: cuarto de círculo, y bajo la
    tangente de 45° un chaflán recto para que no cuelgue."""
    r = p["canto"]
    if z >= r:
        return 0.0
    zt = r * (1 - 1 / math.sqrt(2))
    if z < zt:
        return 2 * r * (1 - 1 / math.sqrt(2)) - z
    return r - math.sqrt(r * r - (r - z) ** 2)


def agujeros(p, holgura=0.2, lados=24):
    """Los 4 agujeros de las patas, en planta."""
    ax = p["ancho"] / 2 - p["pata_x"]
    ay = p["fondo"] / 2 - p["pata_y"]
    return [(sx * ax, sy * ay, p["perno"] + holgura)
            for sx in (-1, 1) for sy in (-1, 1)]


def caja(p, con_agujeros=True):
    c = T.Contorno(p["ancho"], p["fondo"], p["redondeo"])
    canas = max(8, round(c.perimetro / p["paso"]))
    p = dict(p, paso=c.perimetro / canas)
    n = canas * int(p["puntos_cana"])
    cols = [(k * c.perimetro / n,) + c.punto(k * c.perimetro / n) for k in range(n)]
    perfil = [cana(p, s) for s, _, _, _, _ in cols]

    zb = p["alto"] * p["banda"]
    # Afuera: el canto en pasos finos, la banda al ras de las crestas, una
    # repisita de 0.6 donde arranca el surco y la estría recta hasta arriba.
    zs = [p["canto"] * k / 10 for k in range(10)] + [p["canto"], zb, zb + 0.6, p["alto"]]
    m = M.Malla()
    ext = []
    for z in zs:
        aro = []
        for i, (s, x, y, nx, ny) in enumerate(cols):
            d = p["relieve"] if z <= zb else perfil[i]
            d -= canto(p, z)
            aro.append(m.punto(x + nx * d, y + ny * d, z))
        ext.append(aro)

    # Adentro: la cara sigue a la de afuera en todos lados, pared = valle
    # pareja (v3). Con la cara de adentro lisa (v2) cada caña era una isla
    # de relleno sólido: 7 h 15 y ~335 g por caja. En la banda va lisa al
    # ras; la ondulación entra en rampa (35°) que arranca antes que la de
    # afuera, así la pared nunca adelgaza.
    zi = [p["piso"], zb - 1.4, zb + 0.6, p["alto"]]
    mezcla = [0.0, 0.0, 1.0, 1.0]
    inte = []
    for z, t in zip(zi, mezcla):
        aro = []
        for i, (_, x, y, nx, ny) in enumerate(cols):
            e = p["valle"] - (p["relieve"] + (perfil[i] - p["relieve"]) * t)
            aro.append(m.punto(x - nx * e, y - ny * e, z))
        inte.append(aro)

    for k in range(len(ext) - 1):
        for i in range(n):
            j = (i + 1) % n
            m.quad(ext[k][i], ext[k][j], ext[k + 1][j], ext[k + 1][i])
    for k in range(len(inte) - 1):
        for i in range(n):
            j = (i + 1) % n
            m.quad(inte[k][i], inte[k + 1][i], inte[k + 1][j], inte[k][j])
    for i in range(n):
        j = (i + 1) % n
        m.quad(ext[-1][i], ext[-1][j], inte[-1][j], inte[-1][i])
    c_piso = m.punto(0.0, 0.0, p["piso"])
    for i in range(n):
        j = (i + 1) % n
        m.cara(c_piso, inte[0][i], inte[0][j])

    # Fondo con los agujeros ciegos de las patas.
    if not con_agujeros:
        c_abajo = m.punto(0.0, 0.0, 0.0)
        for i in range(n):
            j = (i + 1) % n
            m.cara(c_abajo, ext[0][j], ext[0][i])
        return m, canas
    lados = 24
    huecos = [M.circulo_puntos(hx, hy, r, lados) for hx, hy, r in agujeros(p)]
    borde = [m.v[i][:2] for i in ext[0]]
    puntos, tris, ok = M.triangular(borde, huecos)
    assert ok, "no se pudo triangular el fondo"
    indice = {}
    for i in ext[0]:
        indice[_clave(m.v[i])] = i
    fondos = []
    for h in huecos:
        abajo = [m.punto(x, y, 0.0) for x, y in h]
        for q, i in zip(h, abajo):
            indice[_clave(q)] = i
        fondos.append(abajo)
    for a, b, cc in tris:
        ia, ib, ic = (indice[_clave(puntos[k])] for k in (a, b, cc))
        m.cara(ia, ic, ib)                       # mira a −Z
    hondo = p["perno_largo"] + 0.5
    for (hx, hy, _), abajo in zip(agujeros(p), fondos):
        arriba = [m.punto(m.v[i][0], m.v[i][1], hondo) for i in abajo]
        for k in range(lados):
            k2 = (k + 1) % lados
            m.quad(abajo[k], arriba[k], arriba[k2], abajo[k2])
        techo = m.punto(hx, hy, hondo)
        for k in range(lados):
            k2 = (k + 1) % lados
            m.cara(techo, arriba[k2], arriba[k])
    return m, canas


def _clave(q):
    return (round(q[0], 5), round(q[1], 5))


# ── Patas ─────────────────────────────────────────────────────────────────

def pata(p, lados=40):
    """Cono truncado con el perno arriba, de pie como se imprime y como va
    puesta: angosta en la mesa, ancha donde toca la caja."""
    h, pl = p["pata_alto"], p["perno_largo"]
    r0, r1, rp = p["pata_abajo"], p["pata_arriba"], p["perno"]
    perfil = [(r0 - 0.6, 0.0), (r0, 0.6), (r1, h - 0.6), (r1 - 0.6, h),
              (rp, h), (rp, h + pl - 0.5), (rp - 0.5, h + pl)]
    m = M.Malla()
    aros = [[m.punto(r * math.cos(2 * math.pi * k / lados),
                     r * math.sin(2 * math.pi * k / lados), z)
             for k in range(lados)] for r, z in perfil]
    for a, b in zip(aros, aros[1:]):
        for k in range(lados):
            k2 = (k + 1) % lados
            m.quad(a[k], a[k2], b[k2], b[k])
    abajo, arriba = m.punto(0, 0, 0), m.punto(0, 0, h + pl)
    for k in range(lados):
        k2 = (k + 1) % lados
        m.cara(abajo, aros[0][k2], aros[0][k])
        m.cara(arriba, aros[-1][k], aros[-1][k2])
    return m


# ── Salida ────────────────────────────────────────────────────────────────

def divisores(p):
    """Tabiques a lo ancho para `huecos` compartimentos iguales, con chaflán
    cóncavo contra la pared (como el Tejido), y el piso subido `alza` en una
    sola losa que se mete media pared."""
    g, v, n = p["divisor"], p["valle"], int(p["huecos"])
    z0 = p["piso"] - 0.2
    cima = p["alto"] - p["baja_divisor"]
    x_int = -p["ancho"] / 2 + v
    hueco = (p["ancho"] - 2 * v - (n - 1) * g) / n
    xs = [x_int + k * (hueco + g) - g / 2 for k in range(1, n)]
    medio_y = p["fondo"] / 2 - v / 2
    cara = p["fondo"] / 2 - v
    f = p["filete"]
    ys = sorted({-medio_y, medio_y}
                | {s * (cara - f * (1 - math.cos(math.pi / 2 * k / 6)))
                   for k in range(7) for s in (-1, 1)})

    def grueso(y):
        d = max(cara - abs(y), 0.0)
        if d >= f:
            return g
        return g + 2 * (f - math.sqrt(max(0.0, f * f - (f - d) ** 2)))

    piezas = [T._barrido([T._seccion(xc, grueso(y), z0, cima,
                                     lambda u, z, y=y: (u, y, z)) for y in ys])
              for xc in xs]
    c = T.Contorno(p["ancho"], p["fondo"], p["redondeo"])
    medio = []
    for k in range(240):
        x, y, nx, ny = c.punto(k * c.perimetro / 240)
        medio.append((x - nx * v / 2, y - ny * v / 2))
    if p["alza"] > 0:
        losa = M.placa(M.orientar(T._recortar(medio, -p["ancho"], p["ancho"])),
                       [], z0, p["piso"] + p["alza"])
        assert losa is not None, "no se pudo triangular el piso"
        piezas.append(losa)
    hondo = p["alto"] - p["piso"] - p["alza"]
    return piezas, [(hueco, p["fondo"] - 2 * v, hondo)] * n


def armar(p):
    cuerpo, canas = caja(p, con_agujeros=not p["sin_patas"])
    tabiques, huecos = divisores(p)
    pieza = M.Malla()
    pieza.unir(cuerpo)
    for t in tabiques:
        pieza.unir(t)
    return pieza, cuerpo, tabiques, huecos, canas


PLATO = 256.0
SEPARA = 7.0
SALIDA = Path.home() / "Desktop" / "own design 3d" / "Pruebas de productos"
# Perfil del Tejido v4 (2 vueltas Arachne 0.62, capa 0.24, rayo 10 %) más lo
# que quitó los pelitos en el Trenzado y el Torsión (11-25): costura atrás y
# terminar cada capa en pared interior antes de saltar a la otra pieza.
LAMINADO = dict(T.LAMINADO, seam_position="back",
                wall_sequence="inner-outer-inner wall")


NEGRO = "#161616FF"      # caja y patas del mismo negro (11-29: patas negras)


def color_filamento(ruta, color):
    """El color del filamento en el proyecto, para que Bambu lo enseñe así
    (el perfil que se copia trae blanco)."""
    with zipfile.ZipFile(ruta) as z:
        todo = {n: z.read(n) for n in z.namelist()}
    cfg = json.loads(todo["Metadata/project_settings.config"])
    cfg["filament_colour"] = [color] * len(cfg.get("filament_colour") or [1])
    todo["Metadata/project_settings.config"] = json.dumps(cfg, indent=4).encode()
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in todo.items():
            z.writestr(n, b)


def acomodo(pieza, pata_m):
    """Cajas en fila a lo hondo, tantas como quepan. Las patas van en una
    fila abajo si cabe (v2: 2 cajas de 93); si no, en columnas en el margen
    del costado (v4: 3 cajas de ~79 llenan el plato a lo hondo)."""
    (x0, y0, _), (x1, y1, _) = pieza.caja()
    largo, fondo = x1 - x0, y1 - y0
    util = PLATO - 4
    assert largo <= util, "la caja no cabe en el plato"
    dp = 0.0
    if pata_m is not None:
        (px0, py0, _), (px1, py1, _) = pata_m.caja()
        dp = max(px1 - px0, py1 - py0)
    paso = dp + 6.0
    copias = int((util + SEPARA) // (fondo + SEPARA))
    n = 4 * copias if pata_m is not None else 0
    filas = int((util + 6.0) // paso) if n else 1
    cols = -(-n // filas) if n else 0
    al_costado = n and (copias * (fondo + SEPARA) + dp > util)
    if al_costado and largo + SEPARA + cols * paso - 6.0 > util:
        copias -= 1                      # ni abajo ni al lado: una caja menos
        n = 4 * copias
        al_costado = False
    ancho_total = largo + (SEPARA + cols * paso - 6.0 if al_costado else 0)
    alto_total = copias * fondo + (copias - 1) * SEPARA \
        + (SEPARA + dp if n and not al_costado else 0)
    xc = (PLATO - ancho_total) / 2 + largo / 2 - (x0 + x1) / 2
    y = (PLATO - alto_total) / 2
    sale = []
    for i in range(copias):
        sale.append(("caja %d" % (i + 1), pieza, xc, y + fondo / 2 - (y0 + y1) / 2))
        y += fondo + SEPARA
    if not n:
        return sale, copias
    if al_costado:
        xp = (PLATO - ancho_total) / 2 + largo + SEPARA + dp / 2
        por_col = -(-n // cols)
        for k in range(n):
            c, r = divmod(k, por_col)
            yp = PLATO / 2 + (r - (por_col - 1) / 2) * paso
            sale.append(("pata %d" % (k + 1), pata_m, xp + c * paso, yp))
    else:
        x = PLATO / 2 - (n - 1) * paso / 2
        for k in range(n):
            sale.append(("pata %d" % (k + 1), pata_m, x + k * paso, y + dp / 2))
    return sale, copias


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=".")
    ap.add_argument("--nombre", default="Portacontroles_Japandi")
    ap.add_argument("--sin-patas", dest="sin_patas", action="store_true")
    ap.add_argument("--3mf", dest="tres_mf", action="store_true",
                    help="también el .3mf (después del precheck)")
    for k, val in P.items():
        ap.add_argument("--" + k.replace("_", "-"), dest=k,
                        type=type(val), default=None)
    a = ap.parse_args()
    p = dict(P, sin_patas=a.sin_patas)
    for k in P:
        if getattr(a, k) is not None:
            p[k] = getattr(a, k)

    pieza, cuerpo, tabiques, huecos, canas = armar(p)
    patas = [] if p["sin_patas"] else [
        pata(p).trasladada(hx, hy, 0.0) for hx, hy, _ in agujeros(p)]
    armada = M.Malla()
    alza = 0.0 if p["sin_patas"] else p["pata_alto"]
    armada.unir(pieza.trasladada(0, 0, alza))
    for q in patas:
        armada.unir(q)

    carpeta = Path(a.salida).expanduser()
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / (a.nombre + ".3mf")
    png = render.render(armada.v, armada.t, tam=512, suavizado=2,
                        direccion=render.vector_vista(25, 22),
                        ruta=ruta.with_suffix(".png"))
    exportar.guardar_stl([("armada", armada, 0.0, 0.0)],
                         ruta.with_suffix(".stl"), a.nombre)
    if a.tres_mf:
        plato, copias = acomodo(pieza, None if p["sin_patas"] else pata(p))
        exportar.guardar_3mf(plato, ruta, a.nombre, miniatura=png,
                             notas="%s · portacontroles · %d por plato"
                             % (a.nombre, copias),
                             parametros=dict(p, diseno="portacontroles_japandi"))
        if T.AJUSTES_P2S.exists():
            T.LAMINADO = dict(LAMINADO, wall_loops=str(p["vueltas"]))
            T.embeber_ajustes(ruta, T.AJUSTES_P2S)
            color_filamento(ruta, NEGRO)
        print(ruta, "·", copias, "por plato")
    (x0, y0, _), (x1, y1, z1) = armada.caja()
    vol = abs(cuerpo.volumen()) + sum(abs(t.volumen()) for t in tabiques)
    print(ruta.with_suffix(".stl"))
    print("  %.1f × %.1f × %.1f mm (caja %.0f + patas %.0f), %d cañas"
          % (x1 - x0, y1 - y0, z1, p["alto"], alza, canas))
    for i, h in enumerate(huecos, 1):
        print("  Compartimento %d: %.1f × %.1f mm, %.0f mm de hondo" % ((i,) + h))
    print("  ≈ %.0f g de malla maciza (caja) · aristas sueltas: caja %d, pata %d"
          % (vol / 1000 * DENSIDAD, cuerpo.aristas_sueltas(),
             pata(p).aristas_sueltas()))


if __name__ == "__main__":
    main()
