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
    # Logo de un cliente (.json de `trazar_logo.py`) a ras en la cara de la
    # cama: la barra ahí es plana de x −11.5 a 0.3 y de y −4 a 34.
    "logo_abajo": None,
    "abajo_x": (-11.48, 0.32),
    "abajo_centro_y": 16.0,  # frente a «Stratboost»
    "abajo_margen": 0.4,     # 12-07: «más grande»; el pie de elefante come ~0.15
    "abajo_hondo": 0.6,      # 3 capas de 0.2 / 5 de 0.12
    "abajo_letra_min": 0.12, # piezas más bajas que esto (fracción del alto) se quitan
    # O solo un texto, en la misma Helvetica Bold de «Stratboost» (12-08:
    # «solo GMX, que se vea como el de Stratboost»).
    "texto_abajo": None,
    "abajo_alto": None,      # mm de alto de la tinta; None = toda la barra menos margen
    # Cliente en relieve junto a «Stratboost», los dos en la cara de arriba
    # (12-08: «el lado de GMX como el de Stratboost, con volumen»; la cara
    # de la cama no admite relieve).
    "arriba_cliente": None,
    "arriba_modo": "fila",   # «fila»: CLIENTE | Stratboost; «renglones»: uno sobre otro
    "arriba_largo": 38.0,    # mm libres a lo largo de la cara (y −3 a 35)
    "arriba_alto_renglon": 4.4,  # mm de tinta de cada renglón
    "arriba_entre": 1.2,     # mm entre renglones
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
    # Solo la malla del soporte: si el origen es un 3MF ya hecho, el archivo
    # trae también el logo viejo como otro objeto (12-07: lo leía como parte
    # del soporte y el logo nuevo quedaba flotando 0.6 mm arriba).
    propio = re.search(r'<object id="%s"[^>]*>.*?</object>' % obj, mallas, re.S).group(0)
    vs = [tuple(map(float, q)) for q in RE_VERTICE.findall(propio)]
    ts = [tuple(map(int, q)) for q in RE_TRIANGULO.findall(propio)]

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

    def plano(c):
        return [(xc + v, yc - u) for u, v in c]

    texto = M.Malla()
    for ext, huecos in piezas_arriba(p):
        texto.unir(PL.prisma(plano(ext), [plano(h) for h in huecos],
                                alto - p["texto_hundido"], alto + p["texto_alto"]))
    return texto.normalizar()


def _caja(piezas):
    q = [pt for e, _ in piezas for pt in e]
    return (min(a for a, _ in q), min(b for _, b in q),
            max(a for a, _ in q), max(b for _, b in q))


def _mover(piezas, du=0.0, dv=0.0, k=1.0):
    f = lambda c: [((u + du) * k, (v + dv) * k) for u, v in c]
    return [(f(e), [f(h) for h in hs]) for e, hs in piezas]


def piezas_arriba(p=P):
    """Lo que va en relieve arriba, en mm (u a lo largo de la lectura, v
    hacia arriba de la letra) y con la tinta centrada en (0, 0). Sin
    cliente, solo «Stratboost» de `texto_ancho`. Con cliente, los dos en la
    misma Helvetica Bold y al mismo cuerpo, para que se lean parejos."""
    if not p.get("arriba_cliente"):
        letras = PL.logo({"logo_ancho": p["texto_ancho"], "logo_espaciado": 0.0})
        return [pz for ps in letras.values() for pz in ps]
    cli = _texto_contornos(p["arriba_cliente"])
    sb = _texto_contornos("Stratboost")
    cu0, cv0, cu1, cv1 = _caja(cli)
    su0, sv0, su1, sv1 = _caja(sb)
    if p["arriba_modo"] == "fila":
        # CLIENTE | Stratboost sobre la misma línea base, con una raya fina.
        hueco, raya = 0.38, 0.11  # em
        piezas = _mover(cli, -cu0)
        u = (cu1 - cu0) + hueco
        piezas += [([(u, cv0), (u + raya, cv0), (u + raya, cv1), (u, cv1)], [])]
        u += raya + hueco
        piezas += _mover(sb, u - su0)
        u0, v0, u1, v1 = _caja(piezas)
        k = p["arriba_largo"] / (u1 - u0)
    else:
        # Cliente arriba, «Stratboost» abajo, cada renglón centrado.
        k = p["arriba_alto_renglon"] / (sv1 - sv0)
        entre = p["arriba_entre"] / k
        piezas = _mover(sb, -(su0 + su1) / 2)
        piezas += _mover(cli, -(cu0 + cu1) / 2, sv1 - cv0 + entre)
        u0, v0, u1, v1 = _caja(piezas)
    return _mover(piezas, -(u0 + u1) / 2, -(v0 + v1) / 2, k)


def _texto_contornos(texto):
    """[(exterior, huecos)] del texto en Helvetica Bold, en em, y hacia arriba."""
    f = PL.Fuente(PL.FUENTE, PL.ESTILO)
    x, piezas = 0.0, []
    for car in texto:
        g = f.glifo(car)
        for ext, hs in PL.agrupar(f.contornos(g)):
            mover = lambda c, dx=x: [(px + dx, py) for px, py in c]
            piezas.append((mover(ext), [mover(h) for h in hs]))
        x += f.avance(g) / f.em
    return piezas


def logo_abajo(p=P):
    """El logo del cliente (o solo su nombre, `texto_abajo`) a ras en la cara
    de la cama, de z=0 a `abajo_hondo`. Se lee al voltear el soporte sobre
    su largo: arriba del logo hacia −x y de izquierda a derecha hacia −y
    (espejo del de arriba visto desde +z). Las letras demasiado chicas para
    la boquilla (el «SEGUROS» de GMX saldría de 0.7 mm) se quitan, como el
    lema de Ancora.

    Va como parte aparte que se traslapa con el soporte: en Bambu el
    traslape se lo queda la parte que va **después** en la lista (12-07,
    probado en el CLI: con el logo primero salía todo negro), así que va
    después del soporte."""
    x0, x1 = p["abajo_x"]
    alto = p.get("abajo_alto") or (x1 - x0) - 2 * p["abajo_margen"]
    if p.get("texto_abajo"):
        piezas = _texto_contornos(p["texto_abajo"])
    else:
        piezas = EN.logo_contornos(p["logo_abajo"], 1000.0)
    ys = [q[1] for e, _ in piezas for q in e]
    xs = [q[0] for e, _ in piezas for q in e]
    k = alto / (max(ys) - min(ys))
    tope = p["abajo_letra_min"] * (max(ys) - min(ys))
    quedan = [(e, hs) for e, hs in piezas if max(q[1] for q in e) - min(q[1] for q in e) >= tope]
    xc, yc = (x0 + x1) / 2, p["abajo_centro_y"]
    cy = (max(ys) + min(ys)) / 2
    cx = (max(xs) + min(xs)) / 2

    def plano(c):
        return [(xc - (v - cy) * k, yc - (u - cx) * k) for u, v in c]
    m = M.Malla()
    for e, hs in quedan:
        m.unir(PL.prisma(M.orientar(plano(e)), [M.orientar(plano(h), False) for h in hs],
                         0.0, p["abajo_hondo"]))
    info = {"ancho": (max(xs) - min(xs)) * k, "alto": alto,
            "quitadas": len(piezas) - len(quedan)}
    return m.normalizar(), info


def construir(p=P, ruta=ORIGEN):
    origen = leer_origen(ruta)
    texto = logo(origen["pieza"], p)
    partes = {"Soporte": (origen["pieza"], NEGRO)}
    if p.get("logo_abajo") or p.get("texto_abajo"):
        abajo, info = logo_abajo(p)
        partes["Logo abajo"] = (abajo, GRIS)
        origen["info_abajo"] = info
    partes["Logo"] = (texto, GRIS)
    return origen, partes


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


def _id_libre(mallas):
    """El primer id de objeto libre en el archivo de mallas (si el origen es
    un 3MF ya hecho, trae el logo viejo como otro objeto)."""
    return max(int(i) for i in re.findall(r'<object id="(\d+)"', mallas)) + 1


def guardar_3mf(origen, partes, ruta, nombre, copias, sep, miniatura=None):
    pieza = origen["pieza"]
    mn, mx = pieza.caja()
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    lugares, torre_x = plato(pieza, copias, sep)

    # Los logos, en coordenadas del objeto, dentro del mismo archivo de
    # mallas. Las partes van en el orden de `partes` (el soporte primero:
    # en Bambu el traslape es de la parte que va después).
    id_soporte = origen["obj"]
    # Si el origen es un 3MF ya hecho, se le quitan las mallas que no son el
    # soporte (el logo viejo) y los ids nuevos siguen sin hueco: con un id
    # salteado el CLI de Bambu deja capas vacías (12-07).
    mallas = re.sub(r'[ \t]*<object id="(\d+)"[^>]*>.*?</object>\n?',
                    lambda mo: mo.group(0) if int(mo.group(1)) == id_soporte else "",
                    origen["mallas"], flags=re.S)
    ids, siguiente = {"Soporte": id_soporte}, _id_libre(mallas)
    malla_logo = []
    for n, (m, _) in partes.items():
        if n == "Soporte":
            continue
        ids[n], siguiente = siguiente, siguiente + 1
        vs = [a_local(origen, *q) for q in m.v]
        malla_logo += ['  <object id="%d" p:UUID="%s" type="model">' % (ids[n], _uuid()),
                       '   <mesh>', '    <vertices>']
        malla_logo += ['     <vertex x="%.5f" y="%.5f" z="%.5f"/>' % q for q in vs]
        malla_logo += ['    </vertices>', '    <triangles>']
        malla_logo += ['     <triangle v1="%d" v2="%d" v3="%d"/>' % t for t in m.t]
        malla_logo += ['    </triangles>', '   </mesh>', '  </object>']
    id_obj = siguiente
    mallas = mallas.replace(" </resources>", "\n".join(malla_logo) + "\n </resources>", 1)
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
              ] + ['    <component p:path="%s" objectid="%d" p:UUID="%s" '
                   'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' % (ruta_m, ids[n], _uuid())
                   for n in partes] + [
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
    for n, (_, ext) in partes.items():
        ajustes += ['    <part id="%d" subtype="normal_part">' % ids[n],
                    '      <metadata key="name" value="%s"/>' % n,
                    '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>',
                    '      <metadata key="extruder" value="%d"/>' % ext,
                    '    </part>']
    ajustes += ['  </object>', '  <plate>', '    <metadata key="plater_id" value="1"/>',
                '    <metadata key="plater_name" value="%s"/>' % exportar._escapar(nombre)]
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


def vista_abajo(partes, ruta, tam=900):
    """La cara de la cama de frente, como se ve al voltear el soporte."""
    gris = PL._hex(COLORES[GRIS])
    v, t, col = PL.juntar(partes, COLORES)
    tri = [(tr, c) for tr, c in zip(t, col) if max(v[i][2] for i in tr) < 6]
    # Desde −z: arriba del logo (−x) hacia arriba y −y a la derecha
    # (permutación sin espejo). El gris se asoma 0.03 hacia la cámara para
    # no pelear en el render con la cara del soporte, que es la misma.
    asoma = {i for tr, c in tri if c == gris for i in tr}
    v = [(-y, z - (0.03 if i in asoma else 0.0), -x) for i, (x, y, z) in enumerate(v)]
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
    ap.add_argument("--logo-abajo", help=".json de contornos (trazar_logo.py) a ras en la cara de la cama")
    ap.add_argument("--texto-abajo", help="solo un texto (Helvetica Bold, como «Stratboost») a ras en la cara de la cama")
    ap.add_argument("--cliente-arriba", help="nombre del cliente en relieve arriba, junto a «Stratboost»")
    ap.add_argument("--modo-arriba", choices=("fila", "renglones"), default=P["arriba_modo"])
    ap.add_argument("--alto-abajo", type=float, help="mm de alto de lo de abajo (por omisión, toda la barra)")
    a = ap.parse_args()
    p = dict(P)
    if a.logo_abajo:
        p["logo_abajo"] = str(Path(a.logo_abajo).expanduser())
    if a.texto_abajo:
        p["texto_abajo"] = a.texto_abajo
    if a.alto_abajo:
        p["abajo_alto"] = a.alto_abajo
    if a.cliente_arriba:
        p["arriba_cliente"] = a.cliente_arriba
        p["arriba_modo"] = a.modo_arriba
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
    if "info_abajo" in origen:
        i = origen["info_abajo"]
        print("Logo abajo: %.1f × %.1f mm a ras (%d piezas chicas quitadas)" % (i["ancho"], i["alto"], i["quitadas"]))

    if a.tres_mf:
        ruta = str(base) + ".3mf"
        # La vista del logo de frente, si ya se sacó, sirve de miniatura.
        png = Path(str(base) + ".logo.png")
        guardar_3mf(origen, partes, ruta, a.nombre, a.copias, P["separacion"],
                    png.read_bytes() if png.exists() else None)
        print("3MF:", ruta)
        return
    vista_logo(partes, str(base) + ".logo.png")
    extra = ()
    if "Logo abajo" in partes:
        vista_abajo(partes, str(base) + ".logo abajo.png")
        # El logo de abajo también de lado, en perspectiva (12-08: «no veo
        # el GMX como se ve de lado»).
        extra = (("desde abajo", 0, -78), ("3/4 abajo der.", 45, -28),
                 ("3/4 abajo atrás der.", 135, -28), ("3/4 abajo atrás izq.", 225, -28),
                 ("3/4 abajo izq.", 315, -28))
    vista = dict(partes)
    if "Logo abajo" in vista:
        # Solo en el render: que el gris no pelee con la cara de la cama.
        m, ext = vista["Logo abajo"]
        vista["Logo abajo"] = (m.trasladada(dz=-0.03), ext)
    PL.mosaico_color(vista, COLORES, str(base) + ".precheck.png", extra=extra)
    print("Vistas:", str(base) + ".logo.png", str(base) + ".precheck.png")


if __name__ == "__main__":
    main()
