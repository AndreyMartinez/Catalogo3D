#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Organizador de fregadero «Ola»: Oleaje M + esponja + jabón en una sola pared.

Tres lóbulos fundidos (cubiertos atrás-izq, redondo para el jabón atrás-der,
esponja al frente) con la piel del Oleaje M. El labio baja en «S» de atrás
(92 mm, el redondo 105) a la esponja (40 mm) y en el centro del frente llega
al piso: ahí sale el pico que escurre a la tarja.

Drenaje (lo que pidió el panel del 11-29, 200/200): piso inclinado 2.5° hacia
el pico; las paredes de adentro llevan huecos al pie (7 × 3.5 mm cada 12 mm)
y las costillas de la esponja corren hacia el pico y paran antes del frente.
La pared entre cubiertos y jabón ondula 1.5 veces y la onda gira con la altura.

Solo biblioteca estándar. Uso:
    python3 generadores/organizador_fregadero_ola.py [--salida carpeta]
"""

import argparse
import json
import math

import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import disenos                                                    # noqa: E402
from nucleo import cuerpo, malla as M, render, exportar           # noqa: E402
from nucleo import borde as BO, contornos as C                    # noqa: E402

NOMBRE = "Organizador_Fregadero_Ola"
SALIDA = Path.home() / "Desktop" / "own design 3d" / "Pruebas de productos"
# Perfil rápido del Oleaje M v5 (1 perímetro, Arachne, 0.62): 2 h 20 por pieza.
AJUSTES = SALIDA / "Portacubiertos_Oleaje_M.3mf"
PLATO = 256.0

# Encima del perfil del Oleaje M (relleno 0 %: con relleno, las crestas de la
# estría se vuelven islas de relleno y la pieza pasa de 4 h 21 a 6 h 42).
# Costura atrás: con «aligned» los saltos entre paredes dejan pelitos
# (portacubiertos Torsión / trenzado, 11-25).
LAMINADO = {"top_shell_layers": "4", "seam_position": "back"}
# El piso inclinado sí necesita relleno: sin él su piel queda al aire. Va en un
# modificador que solo cubre esos milímetros. (Un rango de capas con
# sparse_infill_density tumba al CLI de Bambu 02.08: segfault al abrir.)
MODIFICADOR = {"sparse_infill_density": "15%"}

ANCHO, FONDO, ALTO = 178.0, 132.0, 105.0
LOBULOS = [(-24, 30, 64, 42),      # cubiertos (cx, cy, a, b) en la planta sin escalar
           (58, 34, 38, 38),       # redondo del jabón
           (0, -36, 68, 40)]       # esponja
FUSION = 8.0                       # unión suave: menos = cintura más marcada
PENDIENTE = 0.044                  # 2.5° de atrás al pico
Y_CRUCE = -6.0                     # divisor entre la zona alta y la esponja
PICO = 12.0                        # cuánto sale el pico por delante
GRUESO = 2.0                       # divisores, como el Oleaje M
LABIO = 0.4                        # el labio en el pico, sobre el piso

BASE = dict(disenos.POR_CLAVE["portacubiertos_oleaje_m"]["valores"],
            redondeo=30, ancho=ANCHO, fondo=FONDO, alto=ALTO,
            perfil_intensidad=0.040, ranuras=1, filas=1)


def S(u):
    u = max(0.0, min(1.0, u))
    return 0.5 - 0.5 * math.cos(math.pi * u)


def planta(lobulos, k):
    """Contorno de elipses fundidas; cada punto por bisección sobre un rayo."""
    def campo(x, y):
        d = None
        for cx, cy, a, b in lobulos:
            di = (math.hypot((x - cx) / a, (y - cy) / b) - 1.0) * min(a, b)
            if d is None:
                d = di
                continue
            h = max(0.0, min(1.0, 0.5 + 0.5 * (di - d) / k))
            d = di * (1 - h) + d * h - k * h * (1 - h)
        return d

    def f(t):
        a = 2 * math.pi * t
        c, s = math.cos(a), math.sin(a)
        lo, hi = 0.0, 300.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if campo(mid * c, mid * s) < 0:
                lo = mid
            else:
                hi = mid
        return (lo * c, lo * s)
    return f


class Pieza:
    def __init__(self):
        self.f = planta(LOBULOS, FUSION)
        C.CONTORNOS["fregadero_ola"] = ("Fregadero ola", lambda p: self.f)
        BO.BORDES["fregadero_ola"] = (
            "Fregadero ola", lambda p, anillo, alto: [self.labio(x, y) for x, y, *_ in anillo])
        pts = [self.f(i / 720) for i in range(720)]
        self.x0, self.x1 = min(q[0] for q in pts), max(q[0] for q in pts)
        self.y0, self.y1 = min(q[1] for q in pts), max(q[1] for q in pts)
        self.redondo = self.fin(LOBULOS[1][0], LOBULOS[1][1])
        atras = [self.fin(*q) for q in pts if q[1] > 20 and 0 < q[0] < 60]
        self.cintura = min(atras, key=lambda q: q[1])[0]
        self.izq = self.fin(self.x0, 0)[0]
        self.xs, self.yf = self.fin(*min(pts, key=lambda q: q[1]))   # punta del frente
        self.y_esponja = self.fin(0, LOBULOS[2][1])[1]
        self.c0 = self.fin(0, 0)
        self.p = disenos.normalizar(BASE)
        self.piso = float(self.p["piso"])

    def fin(self, x, y):
        """Planta sin escalar → milímetros (el motor la ajusta a ancho×fondo)."""
        return ((x - (self.x0 + self.x1) / 2) * ANCHO / (self.x1 - self.x0),
                (y - (self.y0 + self.y1) / 2) * FONDO / (self.y1 - self.y0))

    def piso_en(self, x, y):
        return self.piso + LABIO + PENDIENTE * (y - self.yf)

    def labio(self, x, y):
        z = 40 + 52 * S((y + 6) / 44 + 0.5)                       # 92 atrás → 40 adelante
        d = math.hypot(x - self.redondo[0], y - self.redondo[1])
        z += 13 * (1 - S((d - 18) / 48))                           # el redondo sube a 105
        if y < self.y_esponja:                                     # pico: 14 mm al piso
            dip = 1 - S((abs(x - self.xs) - 7) / 12)
            z -= (z - (self.piso + LABIO)) * dip
        return z

    def construir(self, extra, mod_p=None):
        p = dict(self.p, contorno="fregadero_ola", **extra)
        if mod_p:
            p.update(mod_p)
        return cuerpo.construir(p)


def capturar_divisores(pz, eje):
    """Divisores del motor (cortados contra el plano medio de la pared) en
    varias posiciones: solo dicen dónde toca la pared a cada altura."""
    tabs, original = [], M.Malla.unir
    for n in range(2, (8 if eje == 0 else 6) + 1):
        cap = []

        def espia(self, otra, cap=cap):
            cap.append(otra)
            return original(self, otra)
        M.Malla.unir = espia
        try:
            q = {"divisor_grosor": GRUESO, "divisor_alto": 120, "drenaje_diametro": 0,
                 "divisor_forma": "recto", "ranuras": 1, "filas": 1, "borde": "recto"}
            q["ranuras" if eje == 0 else "filas"] = n
            pz.construir({}, q)
        finally:
            M.Malla.unir = original
        for t in cap:
            if not t.v:
                continue
            (x0, y0, _), (x1, y1, _) = t.caja()
            if ((x1 - x0) if eje == 0 else (y1 - y0)) < 4.0:
                tabs.append(((x0 + x1) / 2 if eje == 0 else (y0 + y1) / 2, t))
    return sorted(tabs, key=lambda c: c[0])


def extension(tab, eje):
    k = 1 if eje == 0 else 0
    filas = {}
    for q in tab.v:
        z, a = round(q[2], 2), q[k]
        lo, hi = filas.get(z, (a, a))
        filas[z] = (min(lo, a), max(hi, a))
    zs = sorted(filas)

    def ext(z):
        if z <= zs[0]:
            return filas[zs[0]]
        if z >= zs[-1]:
            return filas[zs[-1]]
        for a, b in zip(zs, zs[1:]):
            if a <= z <= b:
                t = (z - a) / (b - a) if b > a else 0.0
                return tuple(filas[a][i] + t * (filas[b][i] - filas[a][i]) for i in (0, 1))
    return ext


def tabique(tabs, eje, objetivo, lo, hi, zbot, ztop, ns=72, nv=10, onda=None, tope=None):
    """Placa vertical de GRUESO mm. El pie sigue `zbot` (huecos), la cima
    `ztop` (el labio) y las puntas la pared; `onda` la desplaza de lado."""
    c, tab = min(tabs, key=lambda q: abs(q[0] - objetivo))
    ext, t = extension(tab, eje), GRUESO / 2

    def largo(z):
        a0, a1 = ext(z)
        a0, a1 = max(a0, lo), min(a1, hi)
        if tope is not None:
            a1 = min(a1, tope(c, z))
        return a0, a1

    m, F, B = M.Malla(), [], []
    for i in range(ns + 1):
        s, cf, cb = i / ns, [], []
        for j in range(nv + 1):
            v, z = j / nv, 30.0
            for _ in range(5):
                a0, a1 = largo(z)
                a = a0 + s * (a1 - a0)
                x, y = (c, a) if eje == 0 else (a, c)
                zb = zbot(x, y)
                zt = max(zb + 0.6, ztop(x, y))
                z = zb + v * (zt - zb)
            a0, a1 = largo(z)                      # el largo, siempre a la altura final
            a = a0 + s * (a1 - a0)
            o = onda(s, z) if onda else 0.0
            if eje == 0:
                cf.append(m.punto(c + o - t, a, z))
                cb.append(m.punto(c + o + t, a, z))
            else:
                cf.append(m.punto(a, c + o - t, z))
                cb.append(m.punto(a, c + o + t, z))
        F.append(cf)
        B.append(cb)
    for i in range(ns):
        for j in range(nv):
            m.quad(F[i][j], F[i + 1][j], F[i + 1][j + 1], F[i][j + 1])
            m.quad(B[i][j], B[i][j + 1], B[i + 1][j + 1], B[i + 1][j])
        m.quad(F[i + 1][0], F[i][0], B[i][0], B[i + 1][0])
        m.quad(F[i][nv], F[i + 1][nv], B[i + 1][nv], B[i][nv])
    for j in range(nv):
        m.quad(F[0][j], F[0][j + 1], B[0][j + 1], B[0][j])
        m.quad(F[ns][j + 1], F[ns][j], B[ns][j], B[ns][j + 1])
    if m.volumen() < 0:
        m.t = [(a, cc, b) for a, b, cc in m.t]
    return m


def cara_interior_atras(casco, c):
    """y de la cara interior de la pared de atrás en el plano x, por rayo
    contra el casco: en la cintura la pared va sesgada y una punta recta del
    divisor se saldría por un valle de la estría."""
    tris = []
    for tri in casco.t:
        P = [casco.v[i] for i in tri]
        if (max(q[1] for q in P) > 30 and min(q[0] for q in P) < c + 4
                and max(q[0] for q in P) > c - 4):
            tris.append(P)
    cache = {}

    def y_int(x, z):
        k = (round(x, 2), round(z * 2) / 2)
        if k not in cache:
            best = None
            for (ax, ay, az), (bx, by, bz), (cx, cy, cz) in tris:
                d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
                if abs(d) < 1e-12:
                    continue
                l1 = ((bz - cz) * (x - cx) + (cx - bx) * (k[1] - cz)) / d
                l2 = ((cz - az) * (x - cx) + (ax - cx) * (k[1] - cz)) / d
                l3 = 1 - l1 - l2
                if min(l1, l2, l3) < -1e-9:
                    continue
                y = l1 * ay + l2 * by + l3 * cy
                if y > 30 and (best is None or y < best):
                    best = y
            cache[k] = best
        return cache[k]

    def tope(cc, z):
        ys = [y_int(cc + d, z) for d in (-GRUESO / 2, 0.0, GRUESO / 2)]
        ys = [y for y in ys if y is not None]
        return min(ys) + 0.9 if ys else 1e9          # 0.9 mm dentro de la pared
    return tope


def corte(malla, zc):
    pts = []
    for tri in malla.t:
        P = [malla.v[i] for i in tri]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            (xa, ya, za), (xb, yb, zb) = P[a], P[b]
            if (za - zc) * (zb - zc) < 0:
                t = (zc - za) / (zb - za)
                pts.append((xa + t * (xb - xa), ya + t * (yb - ya)))
    return pts


def bloque(xa, xb, ya, yb, arriba):
    b = M.placa(M.orientar([(xa, ya), (xb, ya), (xb, yb), (xa, yb)]), [], 0.0, 1.0)
    b.v = [(x, y, max(0.8, arriba(x, y)) if z > 0.5 else 0.0) for x, y, z in b.v]
    return b


def armar():
    pz = Pieza()
    casco, d = pz.construir({"borde": "fregadero_ola", "borde_hondura": 0.3,
                             "labio_minimo": LABIO, "desvanece_al_labio": True})
    for a in d["avisos"]:
        print("  aviso:", a)
    pieza = M.Malla().unir(casco)

    # Piso inclinado: cuña dentro del casco, 0.6 mm metida en la pared.
    rmin, nb = {}, 360
    for x, y in corte(casco, pz.piso + 0.25):
        ang = math.atan2(y - pz.c0[1], x - pz.c0[0])
        r = math.hypot(x - pz.c0[0], y - pz.c0[1])
        b = int((ang + math.pi) / (2 * math.pi) * nb) % nb
        rmin[b] = min(r, rmin.get(b, r))
    poli = []
    for b in sorted(rmin):
        ang = (b + 0.5) / nb * 2 * math.pi - math.pi
        poli.append((pz.c0[0] + (rmin[b] + 0.6) * math.cos(ang),
                     pz.c0[1] + (rmin[b] + 0.6) * math.sin(ang)))
    cuna = M.placa(M.orientar(poli), [], 0.0, 1.0)
    if cuna is None:
        raise SystemExit("el piso inclinado no se pudo triangular")
    cuna.v = [(x, y, pz.piso_en(x, y) if z > 0.5 else 0.0) for x, y, z in cuna.v]
    pieza.unir(cuna)

    tx, ty = capturar_divisores(pz, 0), capturar_divisores(pz, 1)
    techo = lambda x, y: pz.labio(x, y) - 4.0

    def huecos(eje):
        def zb(x, y):
            a = x if eje == 1 else y
            return pz.piso_en(x, y) + 3.5 if ((a + 600) % 12) < 7 else 0.0
        return zb

    def ola(s, z):
        return 4.0 * math.sin(math.pi * s) ** 2 * math.sin(2 * math.pi * 1.5 * s + math.pi * z / ALTO)

    c_cintura = min(tx, key=lambda q: abs(q[0] - pz.cintura))[0]
    pieza.unir(tabique(ty, 1, Y_CRUCE, -300, 300, huecos(1), techo))
    pieza.unir(tabique(tx, 0, (pz.izq + pz.cintura) / 2, Y_CRUCE, 300, huecos(0), techo))
    pieza.unir(tabique(tx, 0, pz.cintura, Y_CRUCE, 300, huecos(0), techo, nv=24,
                       onda=ola, tope=cara_interior_atras(casco, c_cintura)))
    for x in range(-48, 49, 12):            # costillas de la esponja, canal al frente
        pieza.unir(tabique(tx, 0, x, pz.yf + 16, Y_CRUCE - 6, lambda x, y: 0.0,
                           lambda x, y: pz.piso_en(x, y) + 3.0, ns=12, nv=2))

    # Pico: sigue la pendiente hacia afuera, con dos labios de 3 mm.
    pieza.unir(bloque(pz.xs - 9, pz.xs + 9, pz.yf - PICO, pz.yf + 8, pz.piso_en))
    for xa in (pz.xs - 9, pz.xs + 7.6):
        pieza.unir(bloque(xa, xa + 1.4, pz.yf - PICO, pz.yf + 2,
                          lambda x, y: pz.piso_en(x, y) + 3.0))
    return pieza, cuna


def _malla_xml(oid, m):
    partes = ['  <object id="%d" type="model"><mesh><vertices>' % oid]
    partes += ['<vertex x="%.4f" y="%.4f" z="%.4f"/>' % q for q in m.v]
    partes.append('</vertices><triangles>')
    partes += ['<triangle v1="%d" v2="%d" v3="%d"/>' % t for t in m.t]
    partes.append('</triangles></mesh></object>')
    return "\n".join(partes)


def guardar_bambu(ruta, nombre, pieza, modificador, dx, dy, ajustes, miniatura, params):
    """.3mf de Bambu Studio: un objeto con dos partes (la pieza y un
    modificador con MODIFICADOR), como lo guarda el propio Bambu, con el
    perfil de `ajustes` y LAMINADO encima. Sin el metadato Application,
    Bambu ignora los ajustes y usa los genéricos."""
    ns = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
          'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
          'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06"')
    objetos = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" %s>\n'
               '<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n%s\n%s\n'
               '</resources>\n<build/>\n</model>\n'
               % (ns, _malla_xml(1, pieza), _malla_xml(2, modificador)))
    ruta_obj = "/3D/Objects/object_1.model"
    modelo = ('<?xml version="1.0" encoding="UTF-8"?>\n'
              '<model unit="millimeter" xml:lang="es-MX" %s requiredextensions="p">\n'
              '<metadata name="Application">BambuStudio-02.07.01.62</metadata>\n'
              '<metadata name="BambuStudio:3mfVersion">1</metadata>\n'
              '<metadata name="Title">%s</metadata>\n'
              '<metadata name="Designer">Catálogo 3D</metadata>\n'
              '<metadata name="%s">%s</metadata>\n'
              '<resources>\n <object id="3" type="model">\n  <components>\n'
              '   <component p:path="%s" objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n'
              '   <component p:path="%s" objectid="2" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n'
              '  </components>\n </object>\n</resources>\n'
              '<build>\n <item objectid="3" transform="1 0 0 0 1 0 0 0 1 %.4f %.4f 0" printable="1"/>\n'
              '</build>\n</model>\n'
              % (ns, exportar._escapar(nombre), exportar.CLAVE_PARAMETROS,
                 exportar._escapar(json.dumps(params, sort_keys=True)), ruta_obj, ruta_obj, dx, dy))
    rels_modelo = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns='
                   '"http://schemas.openxmlformats.org/package/2006/relationships">\n'
                   ' <Relationship Target="%s" Id="rel-1" Type="http://schemas.microsoft.com/'
                   '3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n' % ruta_obj)
    mod_cfg = "\n".join('      <metadata key="%s" value="%s"/>' % kv
                        for kv in sorted(MODIFICADOR.items()))
    ajustes_obj = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n'
                   '  <object id="3">\n'
                   '    <metadata key="name" value="%s"/>\n'
                   '    <metadata key="extruder" value="1"/>\n'
                   '    <part id="1" subtype="normal_part">\n'
                   '      <metadata key="name" value="%s"/>\n'
                   '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                   '    </part>\n'
                   '    <part id="2" subtype="modifier_part">\n'
                   '      <metadata key="name" value="relleno del piso"/>\n'
                   '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                   '%s\n    </part>\n  </object>\n'
                   '  <plate>\n    <metadata key="plater_id" value="1"/>\n'
                   '    <model_instance>\n      <metadata key="object_id" value="3"/>\n'
                   '      <metadata key="instance_id" value="0"/>\n    </model_instance>\n'
                   '  </plate>\n</config>\n' % (nombre, nombre, mod_cfg))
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
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=str(SALIDA))
    ap.add_argument("--nombre", default=NOMBRE)
    ap.add_argument("--ajustes", default=str(AJUSTES),
                    help="otro .3mf del que copiar el perfil ('' = ninguno)")
    a = ap.parse_args()

    pieza, cuna = armar()
    (x0, y0, z0), (x1, y1, z1) = pieza.caja()
    carpeta = Path(a.salida).expanduser()
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / (a.nombre + ".3mf")
    png = render.render(pieza.v, pieza.t, tam=512, suavizado=2,
                        direccion=render.vector_vista(30, 28), ruta=ruta.with_suffix(".png"))
    dx, dy = PLATO / 2 - (x0 + x1) / 2, PLATO / 2 - (y0 + y1) / 2
    params = {"ancho": ANCHO, "fondo": FONDO, "alto": ALTO, "lobulos": LOBULOS,
              "fusion": FUSION, "pendiente": PENDIENTE, "pico": PICO,
              "diseno": "organizador_fregadero_ola"}
    if not Path(a.ajustes).exists():
        raise SystemExit("no está %s (perfil de laminado); pasa otro con --ajustes" % a.ajustes)
    z_mod = max(q[2] for q in cuna.v) + 0.6          # el piso inclinado y nada más
    caja = M.placa(M.orientar([(x0 - 2, y0 - 2), (x1 + 2, y0 - 2), (x1 + 2, y1 + 2),
                               (x0 - 2, y1 + 2)]), [], 0.0, z_mod)
    guardar_bambu(ruta, a.nombre, pieza, caja, dx, dy, a.ajustes, png, params)
    exportar.guardar_stl([("pieza", pieza, dx, dy)], ruta.with_suffix(".stl"), a.nombre)
    print(ruta)
    print("  %.1f × %.1f × %.1f mm; malla maciza %.0f cm³ (piso inclinado %.0f cm³)"
          % (x1 - x0, y1 - y0, z1 - z0, pieza.volumen() / 1000, cuna.volumen() / 1000))


if __name__ == "__main__":
    main()
