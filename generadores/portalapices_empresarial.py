#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Portalápices facetado con «Stratboost» en relieve, para regalo empresarial.

Parte de un portalápices que ya está en el catálogo («portalapices10 2»,
salido del Parametric Model Maker de MakerWorld): un vaso de seis lados con
caras triangulares. Se lee su malla tal cual, con la escala que tiene en su
proyecto, y encima de las caras del frente va la palabra en relieve gris,
como en la esfera navideña (`esfera_navidena.texto_sobre`): cada letra se
parte donde cruza una arista y cada pedazo se apoya en el plano de su cara,
así que el texto sigue los facetados en vez de ir en una placa plana.

El frente es el rombo de dos triángulos que da a una cara plana del
hexágono (no a una esquina); el texto va en el triángulo de arriba, justo
sobre la arista horizontal del medio, para que esa arista no le pase por
en medio a las letras.

    python3 portalapices_empresarial.py --salida /ruta            # STL + PNG
    python3 portalapices_empresarial.py --salida /ruta --3mf      # además el .3mf

El .3mf trae `copias` vasos en una placa de la P2S: el vaso en negro y el
texto en gris (extrusor 2), con torre de purga. Los ajustes salen del mismo
proyecto donante de dos filamentos que la esfera.
"""

import argparse
import json
import math
import re
import sys
import zipfile
from pathlib import Path

GEN = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN))

from nucleo import exportar, malla as M, render   # noqa: E402
import portacelular_llavero as PL                  # noqa: E402
import esfera_navidena as EN                       # noqa: E402

NEGRO, GRIS = EN.NEGRO, EN.GRIS
COLORES = EN.COLORES
ORIGEN = Path.home() / "Desktop" / "own design 3d" / "portalapices10 2.3mf"

P = {
    "giro": 90.0,            # grados sobre z: lleva la cara plana de −x al frente (−y)
    "texto_ancho": 54.0,
    "texto_alto": 0.8,       # relieve, hacia afuera
    "texto_sobre_arista": 3.0,   # de la arista del medio al pie de las letras
    "copias": 4,
}


def leer_origen(ruta=ORIGEN):
    """La malla del vaso con la escala de su primer objeto en el plato,
    girada `giro` y apoyada en z = 0, centrada en x, y."""
    with zipfile.ZipFile(ruta) as z:
        # Las copias del plato apuntan todas a la misma malla; los otros
        # .model son cascarones vacíos.
        nombres = [i for i in z.infolist() if i.filename.startswith("3D/Objects/")
                   and i.filename.endswith(".model")]
        malla = z.read(max(nombres, key=lambda i: i.file_size)).decode()
        armado = z.read("3D/3dmodel.model").decode()
    vs = [tuple(map(float, q)) for q in
          re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', malla)]
    ts = [tuple(map(int, q)) for q in
          re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', malla)]
    tr = [float(x) for x in re.search(r'<item [^>]*transform="([^"]+)"', armado).group(1).split()]
    sx, sy, sz = tr[0], tr[4], tr[8]
    return vs, ts, (sx, sy, sz)


def construir(p=P, ruta=ORIGEN):
    vs, ts, (sx, sy, sz) = leer_origen(ruta)
    g = math.radians(p["giro"])
    c, s = math.cos(g), math.sin(g)

    def mover(x, y, z):
        x, y, z = x * sx, y * sy, z * sz
        return (c * x - s * y, s * x + c * y, z)

    pts = [mover(*q) for q in vs]
    xs, ys, zs = zip(*pts)
    cx, cy, z0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
    pts = [(x - cx, y - cy, z - z0) for x, y, z in pts]
    vaso = M.Malla()
    vaso.v, vaso.t = pts, list(ts)
    vaso.normalizar()

    # Caras de afuera: las que solo tocan los vértices de los tres hexágonos
    # (abajo, en medio y arriba). El hoyo y el piso son círculos de 50 lados.
    exteriores = _vertices_hexagonos(pts)
    caras = [[pts[i] for i in t] for t in vaso.t if all(i in exteriores for i in t)]
    caras = EN.orientar(caras)

    # La arista horizontal del medio: la altura del hexágono ancho.
    z_medio = max(pts[i][2] for i in exteriores if pts[i][2] < max(zs) - z0 - 1e-3
                  and pts[i][2] > 1e-3)
    letras = PL.logo({"logo_ancho": p["texto_ancho"], "logo_espaciado": 0.0})
    piezas = [(e, hs) for ps in letras.values() for e, hs in ps]
    alto_letras = max(q[1] for e, _ in piezas for q in e) - min(q[1] for e, _ in piezas for q in e)
    dz = z_medio + p["texto_sobre_arista"] + alto_letras / 2
    piezas = [([(x, z + dz) for x, z in e], [[(x, z + dz) for x, z in h] for h in hs])
              for e, hs in piezas]
    texto = EN.texto_sobre(piezas, caras, p["texto_alto"])
    return {"Vaso": (vaso, NEGRO), "Texto": (texto, GRIS)}, z_medio, alto_letras


def _vertices_hexagonos(pts):
    """Índices de los vértices de afuera: en cada altura, los que están en
    el radio mayor de esa altura, si son 6 (el hexágono)."""
    por_z = {}
    for i, q in enumerate(pts):
        por_z.setdefault(round(q[2], 2), []).append(i)
    salida = set()
    for ids in por_z.values():
        rs = {i: math.hypot(pts[i][0], pts[i][1]) for i in ids}
        rmax = max(rs.values())
        # Con la escala desigual el hexágono no es regular: los de afuera
        # son los 6 más lejos del eje.
        lejos = sorted(ids, key=lambda i: -rs[i])[:6]
        if len(ids) == 6 or min(rs[i] for i in lejos) > 0.8 * rmax and \
                min(rs[i] for i in lejos) > max([rs[i] for i in ids if i not in lejos] or [0]) + 2:
            salida.update(lejos)
    return salida


def plato(impresion, copias):
    """[(dx, dy)] en rejilla de 2 columnas, dejando la franja de atrás para
    la torre de purga."""
    mn, mx = impresion["Vaso"][0].caja()
    ancho, fondo = mx[0] - mn[0], mx[1] - mn[1]
    hx, hy = ancho + 6.0, fondo + 6.0
    lugares = []
    for k in range(copias):
        col, fil = k % 2, k // 2
        lugares.append((128 + (col - 0.5) * hx, 10 + fondo / 2 + fil * hy))
    if lugares and max(y for _, y in lugares) + fondo / 2 > 256 - 40:
        sys.exit("No cabe la torre: baja las copias")
    return lugares


def guardar_3mf(impresion, ruta, nombre, copias, miniatura=None):
    lugares = plato(impresion, copias)
    modelo = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<model unit="millimeter" xml:lang="es-MX" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
              '<metadata name="Application">BambuStudio-02.07.01.62</metadata>',
              '<metadata name="BambuStudio:3mfVersion">1</metadata>',
              '<metadata name="Title">%s</metadata>' % exportar._escapar(nombre),
              '<metadata name="Designer">Catálogo 3D</metadata>',
              '<metadata name="%s">%s</metadata>' % (
                  exportar.CLAVE_PARAMETROS, exportar._escapar(json.dumps(P, sort_keys=True))),
              '<resources>']
    ids = {}
    for k, (nom, (m, _)) in enumerate(impresion.items(), start=1):
        ids[nom] = k
        modelo.append('<object id="%d" type="model"><mesh><vertices>' % k)
        modelo += ['<vertex x="%.4f" y="%.4f" z="%.4f"/>' % q for q in m.v]
        modelo.append('</vertices><triangles>')
        modelo += ['<triangle v1="%d" v2="%d" v3="%d"/>' % tr for tr in m.t]
        modelo.append('</triangles></mesh></object>')
    ens = len(impresion) + 1
    modelo.append('<object id="%d" type="model"><components>' % ens)
    modelo += ['<component objectid="%d"/>' % ids[n] for n in impresion]
    modelo.append('</components></object></resources><build>')
    for dx, dy in lugares:
        modelo.append('<item objectid="%d" transform="1 0 0 0 1 0 0 0 1 %.4f %.4f 0" printable="1"/>'
                      % (ens, dx, dy))
    modelo.append('</build></model>')

    ajustes = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>',
               '  <object id="%d">' % ens,
               '    <metadata key="name" value="%s"/>' % exportar._escapar(nombre),
               '    <metadata key="extruder" value="%d"/>' % NEGRO]
    for k, (n, (_, ext)) in enumerate(impresion.items(), start=1):
        ajustes += ['    <part id="%d" subtype="normal_part">' % k,
                    '      <metadata key="name" value="%s"/>' % n,
                    '      <metadata key="extruder" value="%d"/>' % ext,
                    '    </part>']
    ajustes += ['  </object>', '  <plate>', '    <metadata key="plater_id" value="1"/>',
                '    <metadata key="plater_name" value="Portalápices"/>']
    for inst in range(len(lugares)):
        ajustes += ['    <model_instance>',
                    '      <metadata key="object_id" value="%d"/>' % ens,
                    '      <metadata key="instance_id" value="%d"/>' % inst,
                    '    </model_instance>']
    ajustes += ['  </plate>', '</config>']

    with zipfile.ZipFile(EN.AJUSTES) as z:
        cfg = json.loads(z.read("Metadata/project_settings.config"))
    cfg.update(EN.LAMINADO)
    # La torre, en la franja libre de atrás, centrada.
    mn, mx = impresion["Vaso"][0].caja()
    fondo = mx[1] - mn[1]
    y_libre = max(y for _, y in lugares) + fondo / 2 + 4
    ancho = float(cfg.get("prime_tower_width", 35))
    cfg["wipe_tower_x"] = ["%.1f" % (128 - ancho / 2)]
    cfg["wipe_tower_y"] = ["%.1f" % y_libre]
    dif = cfg.get("different_settings_to_system") or [""]
    dif[0] = ";".join(sorted(set(filter(None, dif[0].split(";")))
                             | {k for k in EN.LAMINADO if not k.startswith("filament")}))
    cfg["different_settings_to_system"] = dif

    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", exportar.TIPOS)
        z.writestr("_rels/.rels", exportar.RELS)
        z.writestr("3D/3dmodel.model", "\n".join(modelo))
        z.writestr("Metadata/model_settings.config", "\n".join(ajustes))
        z.writestr("Metadata/project_settings.config", json.dumps(cfg, indent=4))
        if miniatura:
            z.writestr("Metadata/plate_1.png", miniatura)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", required=True)
    ap.add_argument("--nombre", default="Portalapices Stratboost")
    ap.add_argument("--origen", default=str(ORIGEN), help=".3mf del vaso de partida")
    ap.add_argument("--3mf", dest="tmf", action="store_true", help="además el .3mf")
    ap.add_argument("--copias", type=int, default=P["copias"])
    ap.add_argument("--ancho", type=float, default=P["texto_ancho"], help="ancho del texto (mm)")
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    P["texto_ancho"], P["copias"] = a.ancho, a.copias

    impresion, z_medio, alto = construir(P, a.origen)
    mn, mx = impresion["Texto"][0].caja()
    print("Arista del medio a z %.1f; letras de %.1f mm, de z %.1f a %.1f (%.0f capas con gris)"
          % (z_medio, alto, mn[2], mx[2], (mx[2] - mn[2]) / 0.2))
    for nom, (m, ext) in impresion.items():
        mn, mx = m.caja()
        print("  %-6s extrusor %d  %5d triángulos  %5.1f × %5.1f × %5.1f mm  %.1f cm³"
              % (nom, ext, len(m.t), mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2],
                 abs(m.volumen()) / 1000))

    base = out / a.nombre
    PL.mosaico_color(impresion, COLORES, str(base) + ".precheck.png")
    v, t, col = PL.juntar(impresion, COLORES)
    render.render(v, t, tam=640, suavizado=2, colores=col,
                  direccion=render.vector_vista(0, 12), ruta=str(base) + ".frente.png")
    exportar.guardar_stl([(n, m, 0.0, 0.0) for n, (m, _) in impresion.items()],
                         str(base) + ".stl", a.nombre)
    print("Mosaico →", str(base) + ".precheck.png")
    if a.tmf:
        mini = render.render(v, t, tam=256, suavizado=2, colores=col)
        guardar_3mf(impresion, str(base) + ".3mf", a.nombre, a.copias, miniatura=mini)
        print("3MF →", str(base) + ".3mf")


if __name__ == "__main__":
    main()
