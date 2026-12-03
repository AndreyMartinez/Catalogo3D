#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Soporte de celular plegable con el logo de Stratboost (regalo empresarial).

    python3 soporte_celular_empresarial.py --salida ~/Documents/Stratboost/Empresarial/soporte
    python3 soporte_celular_empresarial.py --salida ... --3mf --copias 8

La pieza es un modelo descargado («Foldable Small Smartphone Stand», 14 mm):
no se regenera. Se le agrega una parte gris con «Stratboost» en relieve sobre
la cara lisa de arriba (la del perno, que es la que queda de frente cuando
el soporte está abierto), entre el perno y la punta del llavero.

La malla original se copia tal cual al 3MF, con su soporte pintado a mano
(`paint_supports`): el logo va como otro objeto en el mismo archivo de
mallas y otra parte del mismo objeto. Como el texto está arriba de todo, el
cambio a gris pasa una sola vez por placa.

Solo biblioteca estándar.
"""

import argparse
import json
import re
import sys
import uuid
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nucleo import exportar, malla as M, render   # noqa: E402
import portacelular_llavero as PL                  # noqa: E402
import esfera_navidena as EN                       # noqa: E402

NEGRO, GRIS = EN.NEGRO, EN.GRIS
COLORES = EN.COLORES
ORIGEN = Path.home() / "Downloads" / "Stand_-_14mm.3mf"

P = {
    # En coordenadas de impresión (el soporte de canto, 28 mm de alto):
    # la cara lisa de arriba va de x −11.5 a 0.3 y queda libre de y −4
    # (borde del perno) a 36.4 (donde empieza la punta redonda).
    "texto_ancho": 36.0,     # de punta a punta, a lo largo de la barra
    "texto_centro_y": 16.0,
    "texto_alto": 0.6,       # relieve sobre la cara (5 capas de 0.12)
    "texto_hundido": 0.2,    # lo que se mete en la pieza para que pegue
    "copias": 8,
    "separacion": 6.0,
}

# Lo que el perfil original cambia contra el de sistema (0.12 Fine, soporte
# de árbol pintado a mano), puesto sobre el perfil de la P2S.
PROCESO = {
    "layer_height": "0.12",
    "sparse_infill_pattern": "crosshatch",
    "bottom_shell_layers": "5",
    "enable_support": "1",
    "support_type": "tree(manual)",
    "support_threshold_angle": "20",
    "support_top_z_distance": "0.12",
    "support_bottom_z_distance": "0.12",
}

RE_VERTICE = re.compile(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"')
RE_TRIANGULO = re.compile(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"')


# ─── Origen ────────────────────────────────────────────────────────────────

def _matriz(texto):
    """Transform de 3MF («m00 m01 m02 m10 … tx ty tz», vector fila)."""
    n = [float(x) for x in texto.split()]
    return [n[0:3], n[3:6], n[6:9]], n[9:12]


def leer_origen(ruta=ORIGEN):
    """Malla del soporte en coordenadas de impresión (sobre z=0, sin el
    corrimiento del plato), el texto crudo del archivo de mallas y lo
    necesario para escribirlo de vuelta."""
    with zipfile.ZipFile(ruta) as z:
        modelo = z.read("3D/3dmodel.model").decode("utf-8")
        comp = re.search(r'<component p:path="([^"]+)" objectid="(\d+)"', modelo)
        ruta_mallas, obj = comp.group(1).lstrip("/"), comp.group(2)
        item = re.search(r'<item objectid="\d+"[^>]*transform="([^"]+)"', modelo)
        mallas = z.read(ruta_mallas).decode("utf-8")
        ajustes = json.loads(z.read("Metadata/project_settings.config"))
    rot, tras = _matriz(item.group(1))
    vs = [tuple(map(float, q)) for q in RE_VERTICE.findall(mallas)]
    ts = [tuple(map(int, q)) for q in RE_TRIANGULO.findall(mallas)]

    def a_impresion(x, y, z):
        return tuple(x * rot[0][k] + y * rot[1][k] + z * rot[2][k] for k in range(3))

    pts = [a_impresion(*q) for q in vs]
    z0 = min(q[2] for q in pts)
    pieza = M.Malla()
    pieza.v = [(x, y, z - z0) for x, y, z in pts]
    pieza.t = ts
    return {"pieza": pieza, "rot": rot, "z0": z0, "mallas": mallas,
            "ruta_mallas": ruta_mallas, "obj": int(obj), "ajustes": ajustes,
            "tras": tras}


def a_local(origen, x, y, z):
    """De coordenadas de impresión a las del objeto (la rotación es
    ortonormal: su inversa es la transpuesta)."""
    rot, z = origen["rot"], z + origen["z0"]
    return tuple(rot[k][0] * x + rot[k][1] * y + rot[k][2] * z for k in range(3))


# ─── Logo ──────────────────────────────────────────────────────────────────

def cara_de_arriba(pieza, p=P):
    """Ancho de la cara lisa de arriba (x mín., x máx.) y su altura, en la
    barra: del centro del texto hacia la punta, lejos de la pata (que
    también llega arriba)."""
    alto = max(q[2] for q in pieza.v)
    arriba = [q for q in pieza.v if q[2] > alto - 1e-3 and q[1] > p["texto_centro_y"]]
    return min(q[0] for q in arriba), max(q[0] for q in arriba), alto


def logo(pieza, p=P):
    """«Stratboost» en relieve sobre la cara de arriba. Se lee con el
    soporte abierto y acostado (la pata hacia arriba): la parte de arriba de
    las letras apunta a +x y el texto corre hacia −y."""
    x0, x1, alto = cara_de_arriba(pieza, p)
    xc, yc = (x0 + x1) / 2, p["texto_centro_y"]
    letras = PL.logo({"logo_ancho": p["texto_ancho"], "logo_espaciado": 0.0})

    def plano(c):
        return [(xc + v, yc - u) for u, v in c]

    texto = M.Malla()
    for piezas in letras.values():
        for ext, huecos in piezas:
            texto.unir(PL.prisma(plano(ext), [plano(h) for h in huecos],
                                    alto - p["texto_hundido"], alto + p["texto_alto"]))
    return texto.normalizar()


def construir(p=P, ruta=ORIGEN):
    origen = leer_origen(ruta)
    texto = logo(origen["pieza"], p)
    return origen, {"Soporte": (origen["pieza"], NEGRO), "Logo": (texto, GRIS)}


# ─── Plato y 3MF ───────────────────────────────────────────────────────────

def plato(pieza, copias, sep):
    """Columnas a lo largo de x, de a dos filas; la torre a la derecha."""
    mn, mx = pieza.caja()
    ancho, fondo = mx[0] - mn[0] + sep, mx[1] - mn[1] + sep + 4
    filas = 1 if copias <= 4 else 2
    cols = -(-copias // filas)
    x_ini = 128 - (cols * ancho + 45) / 2 + ancho / 2
    y_ini = 128 - (filas - 1) * fondo / 2
    lugares = [(x_ini + c * ancho, y_ini + f * fondo)
               for f in range(filas) for c in range(cols)][:copias]
    torre_x = max(x for x, _ in lugares) + ancho / 2 + 6
    return lugares, torre_x


def _uuid():
    return str(uuid.uuid4())


def guardar_3mf(origen, partes, ruta, nombre, copias, sep, miniatura=None):
    pieza = origen["pieza"]
    mn, mx = pieza.caja()
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    lugares, torre_x = plato(pieza, copias, sep)

    # El logo, en coordenadas del objeto, dentro del mismo archivo de mallas.
    texto = partes["Logo"][0]
    id_soporte, id_logo, id_obj = origen["obj"], origen["obj"] + 1, origen["obj"] + 2
    vs = [a_local(origen, *q) for q in texto.v]
    malla_logo = ['  <object id="%d" p:UUID="%s" type="model">' % (id_logo, _uuid()),
                  '   <mesh>', '    <vertices>']
    malla_logo += ['     <vertex x="%.5f" y="%.5f" z="%.5f"/>' % q for q in vs]
    malla_logo += ['    </vertices>', '    <triangles>']
    malla_logo += ['     <triangle v1="%d" v2="%d" v3="%d"/>' % t for t in texto.t]
    malla_logo += ['    </triangles>', '   </mesh>', '  </object>']
    mallas = origen["mallas"].replace(" </resources>", "\n".join(malla_logo) + "\n </resources>", 1)
    if mallas == origen["mallas"]:
        sys.exit("No encontré dónde meter el logo en el archivo de mallas")

    rot, z0 = origen["rot"], origen["z0"]
    giro = " ".join("%.9g" % rot[i][j] for i in range(3) for j in range(3))
    ruta_m = "/" + origen["ruta_mallas"]
    modelo = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<model unit="millimeter" xml:lang="es-MX" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
              'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
              'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" '
              'requiredextensions="p">',
              ' <metadata name="Application">BambuStudio-02.09.02.00</metadata>',
              ' <metadata name="BambuStudio:3mfVersion">1</metadata>',
              ' <metadata name="Title">%s</metadata>' % exportar._escapar(nombre),
              # El soporte es de «yekta» (MakerWorld); se respeta el crédito.
              ' <metadata name="Designer">yekta (logo: Catálogo 3D)</metadata>',
              ' <metadata name="%s">%s</metadata>' % (
                  exportar.CLAVE_PARAMETROS, exportar._escapar(json.dumps(P, sort_keys=True))),
              ' <resources>',
              '  <object id="%d" p:UUID="%s" type="model">' % (id_obj, _uuid()),
              '   <components>',
              '    <component p:path="%s" objectid="%d" p:UUID="%s" '
              'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' % (ruta_m, id_soporte, _uuid()),
              '    <component p:path="%s" objectid="%d" p:UUID="%s" '
              'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' % (ruta_m, id_logo, _uuid()),
              '   </components>',
              '  </object>',
              ' </resources>',
              ' <build p:UUID="%s">' % _uuid()]
    for x, y in lugares:
        modelo.append('  <item objectid="%d" p:UUID="%s" transform="%s %.4f %.4f %.4f" printable="1"/>'
                      % (id_obj, _uuid(), giro, x - cx, y - cy, -z0))
    modelo += [' </build>', '</model>']

    ajustes = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>',
               '  <object id="%d">' % id_obj,
               '    <metadata key="name" value="%s"/>' % exportar._escapar(nombre),
               '    <metadata key="extruder" value="%d"/>' % NEGRO]
    for pid, (n, (_, ext)) in zip((id_soporte, id_logo), partes.items()):
        ajustes += ['    <part id="%d" subtype="normal_part">' % pid,
                    '      <metadata key="name" value="%s"/>' % n,
                    '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>',
                    '      <metadata key="extruder" value="%d"/>' % ext,
                    '    </part>']
    ajustes += ['  </object>', '  <plate>', '    <metadata key="plater_id" value="1"/>',
                '    <metadata key="plater_name" value="Soporte Stratboost"/>']
    for inst in range(len(lugares)):
        ajustes += ['    <model_instance>',
                    '      <metadata key="object_id" value="%d"/>' % id_obj,
                    '      <metadata key="instance_id" value="%d"/>' % inst,
                    '    </model_instance>']
    ajustes += ['  </plate>', '</config>']

    with zipfile.ZipFile(EN.AJUSTES) as z:
        cfg = json.loads(z.read("Metadata/project_settings.config"))
    cfg.update(EN.LAMINADO)
    cfg.update(PROCESO)
    cfg["wipe_tower_x"] = ["%.1f" % torre_x]
    cfg["wipe_tower_y"] = ["%.1f" % (128 - 30)]
    dif = cfg.get("different_settings_to_system") or [""]
    dif[0] = ";".join(sorted(set(filter(None, dif[0].split(";")))
                             | {k for k in list(EN.LAMINADO) + list(PROCESO)
                                if not k.startswith("filament")}))
    cfg["different_settings_to_system"] = dif

    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            ' <Relationship Target="%s" Id="rel-1" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
            '</Relationships>\n' % ruta_m)
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", exportar.TIPOS)
        z.writestr("_rels/.rels", exportar.RELS)
        z.writestr("3D/3dmodel.model", "\n".join(modelo))
        z.writestr("3D/_rels/3dmodel.model.rels", rels)
        z.writestr(origen["ruta_mallas"], mallas)
        z.writestr("Metadata/model_settings.config", "\n".join(ajustes))
        z.writestr("Metadata/project_settings.config", json.dumps(cfg, indent=4))
        if miniatura:
            z.writestr("Metadata/plate_1.png", miniatura)


# ─── Vistas ────────────────────────────────────────────────────────────────

def vista_logo(partes, ruta, tam=900):
    """La cara del logo de frente, como se ve con el soporte abierto."""
    v, t, col = PL.juntar(partes, COLORES)
    # Solo la franja de arriba (rinde más rápido), girada para que la cara
    # del logo quede de frente: +x de impresión hacia arriba, −y a la derecha.
    alto = max(q[2] for q in v)
    tri = [(tr, c) for tr, c in zip(t, col) if min(v[i][2] for i in tr) > alto - 6]
    v = [(-y, -z, x) for x, y, z in v]
    px = render.render(v, [a for a, _ in tri], tam=tam, suavizado=2,
                       colores=[c for _, c in tri], direccion=render.vector_vista(0, 4),
                       crudo=True)
    render.escribir_png(ruta, tam, tam, px)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", required=True)
    ap.add_argument("--nombre", default="Soporte celular Stratboost")
    ap.add_argument("--origen", default=str(ORIGEN))
    ap.add_argument("--3mf", dest="tres_mf", action="store_true")
    ap.add_argument("--copias", type=int, default=P["copias"])
    ap.add_argument("--ancho", type=float, help="largo del logo en mm")
    a = ap.parse_args()
    p = dict(P)
    if a.ancho:
        p["texto_ancho"] = a.ancho

    salida = Path(a.salida).expanduser()
    salida.mkdir(parents=True, exist_ok=True)
    base = salida / a.nombre
    origen, partes = construir(p, Path(a.origen).expanduser())
    x0, x1, alto = cara_de_arriba(origen["pieza"], p)
    print("Cara de arriba: x %.2f a %.2f (%.1f mm) a z=%.2f" % (x0, x1, x1 - x0, alto))
    mn, mx = partes["Logo"][0].caja()
    print("Logo: %.1f × %.1f mm, y %.1f a %.1f" % (mx[1] - mn[1], mx[0] - mn[0], mn[1], mx[1]))

    if a.tres_mf:
        ruta = str(base) + ".3mf"
        # La vista del logo de frente, si ya se sacó, sirve de miniatura.
        png = Path(str(base) + ".logo.png")
        guardar_3mf(origen, partes, ruta, a.nombre, a.copias, P["separacion"],
                    png.read_bytes() if png.exists() else None)
        print("3MF:", ruta)
        return
    vista_logo(partes, str(base) + ".logo.png")
    PL.mosaico_color(partes, COLORES, str(base) + ".precheck.png")
    print("Vistas:", str(base) + ".logo.png", str(base) + ".precheck.png")


if __name__ == "__main__":
    main()
