#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Esfera navideña low-poly con «Stratboost», en negro y gris.

Sale de los conceptos de regalo navideño para Stratboost (11-27): una esfera
de caras triangulares planas, como las de Gemini, pero sin el escudo; solo la
palabra. Va en dos colores: la esfera negra, el texto y la tapa grises.

Para que salga sin soportes la esfera se parte en dos mitades por el plano
del frente, y cada una se imprime acostada sobre el corte:

  · al frente el texto va en relieve encima de las caras, siguiéndolas: cada
    letra se parte donde cruza una arista y cada pedazo se levanta sobre el
    plano de su cara, así que la esfera no se aplana (en la v1 había una cara
    plana para el texto y se veía cortada). Al imprimir el frente queda
    arriba y el relieve sube en la dirección de las capas: sin voladizos.
  · atrás va, igual sobre las caras, el logo de otra marca (`--logo-atras`,
    un .json de contornos trazado aparte; el de Ancora vive fuera del repo,
    junto a su PNG). Sin él, atrás es la media esfera tal cual.
  · arriba sale un perno (partido entre las dos mitades) y la tapa gris, con
    su argolla, se encaja en él. La tapa se imprime aparte, de pie.

Las mitades se pegan (pegamento instantáneo); el perno de la tapa las alinea.

Con `--entera` la esfera sale de una pieza (11-29: las dos mitades pegadas
«se ven como sueltas» abajo): de pie sobre un aplanado chico en el polo de
abajo (`pie`), con soporte de árbol solo para la franja de caras que mira al
piso. El texto y el logo quedan en los costados al imprimir.

    python3 esfera_navidena.py --salida /ruta            # STL + PNG
    python3 esfera_navidena.py --salida /ruta --3mf      # además el .3mf
    python3 esfera_navidena.py --salida /ruta --3mf --juegos 4
    python3 esfera_navidena.py --salida /ruta --logo-atras ancora_contornos.json

El .3mf lleva dos placas para la P2S: en la 1 las mitades de `juegos`
esferas (negro, y gris solo en las capas del texto, con torre de purga); en
la 2 sus tapas, todas grises, para no cambiar de color en cada capa por ellas.
Con `--una-placa` las tapas van en la celda de la torre, junto a ella: todo
sale de una vez a cambio de cambiar de color también en sus capas.
Los ajustes salen de un proyecto de Bambu que ya traiga dos filamentos.

El poliedro es convexo, así que todo se arma recortando con planos.
"""

import argparse
import json
import math
import sys
import zipfile
from pathlib import Path

GEN = Path(__file__).resolve().parent
sys.path.insert(0, str(GEN))

from nucleo import exportar, malla as M, render   # noqa: E402
import portacelular_llavero as PL                  # noqa: E402

DENSIDAD = 1.24
NEGRO, GRIS = 1, 2
COLORES = {NEGRO: "#2B2B2B", GRIS: "#A6A6A6"}
# Proyecto de la P2S con 0.20 Standard y dos filamentos, de donde salen los
# ajustes del .3mf.
AJUSTES = Path.home() / "Desktop" / "own design 3d" / "Portalapices en diagonal.3mf"
LAMINADO = {
    "enable_support": "0",
    "filament_colour": ["#000000", "#A6A6A6"],
    # La purga de negro a gris es la cara (claro sobre oscuro); al relleno
    # de la propia esfera, que es negro, va lo que se pueda.
    "flush_volumes_matrix": ["0", "480", "180", "0"],
    "flush_into_infill": "1",
}
PASO_PLACA = 256 * 1.2      # Bambu acomoda las placas a 1.2 veces la cama

P = {
    "radio": 34.0,           # Ø68
    "caras": 16,             # caras alrededor
    "hileras": 8,            # bandas de polo a polo
    "copete": 1.5,           # aplanado arriba, donde asienta la tapa
    "pie": 2.0,              # aplanado abajo para pararla en el plato (--entera)
    # Texto
    "texto_ancho": 46.0,
    "texto_alto": 0.8,       # relieve, medido hacia afuera
    "logo_atras_ancho": 50.0,
    # Perno y tapa
    "perno_r": 2.0,
    "perno_alto": 5.0,
    "perno_hundido": 1.5,
    "tapa_r": 5.5,           # hexágono, de centro a vértice
    "tapa_alto": 6.5,
    "holgura": 0.2,
    "ojo_ancho": 7.0,
    "ojo_grueso": 2.4,
    "ojo_hoyo": 1.6,         # radio
}


# ─── Poliedro convexo ──────────────────────────────────────────────────────

def _resta(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cruz(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _punto(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def esfera(p=P):
    """Caras (triángulos) de la esfera low-poly: anillos a latitudes
    parejas, cada uno girado media cara contra el anterior."""
    R, n, h = p["radio"], p["caras"], p["hileras"]
    anillos = []
    for k in range(1, h):
        lat = -math.pi / 2 + math.pi * k / h
        giro = (k % 2) * math.pi / n
        anillos.append([(R * math.cos(lat) * math.cos(giro + 2 * math.pi * i / n),
                         R * math.cos(lat) * math.sin(giro + 2 * math.pi * i / n),
                         R * math.sin(lat)) for i in range(n)])
    sur, norte = (0.0, 0.0, -R), (0.0, 0.0, R)
    caras = [[sur, anillos[0][(i + 1) % n], anillos[0][i]] for i in range(n)]
    for k, (a, b) in enumerate(zip(anillos[:-1], anillos[1:]), start=1):
        # El vértice de b que cae entre a[i] y a[i+1]: b[i] si b va media
        # cara adelante, b[i+1] si va atrás.
        adelante = (k + 1) % 2 == 1
        for i in range(n):
            m = i if adelante else (i + 1) % n
            caras.append([a[i], a[(i + 1) % n], b[m]])
            caras.append([a[(i + 1) % n], b[(m + 1) % n], b[m]])
    caras += [[norte, anillos[-1][i], anillos[-1][(i + 1) % n]] for i in range(n)]
    return orientar(caras)


def orientar(caras):
    centro = [sum(q[i] for c in caras for q in c) / sum(len(c) for c in caras) for i in range(3)]
    salida = []
    for c in caras:
        nrm = _cruz(_resta(c[1], c[0]), _resta(c[2], c[0]))
        cen = [sum(q[i] for q in c) / len(c) for i in range(3)]
        salida.append(c if _punto(nrm, _resta(cen, centro)) > 0 else list(reversed(c)))
    return salida


def convexa(caras, tol=1e-6):
    """Ningún vértice por fuera del plano de ninguna cara."""
    puntos = {q for c in caras for q in c}
    for c in caras:
        nrm = _cruz(_resta(c[1], c[0]), _resta(c[2], c[0]))
        largo = math.sqrt(_punto(nrm, nrm))
        if any(_punto(nrm, _resta(q, c[0])) / largo > tol for q in puntos):
            return False
    return True


def recortar(caras, n, c):
    """Deja la parte con n·x <= c y la tapa con una cara nueva (convexa)."""
    salida, en_plano = [], []
    for cara in caras:
        nueva = []
        for i, a in enumerate(cara):
            b = cara[(i + 1) % len(cara)]
            da, db = _punto(n, a) - c, _punto(n, b) - c
            if da <= 0:
                nueva.append(a)
            if (da < 0 < db) or (db < 0 < da):
                t = da / (da - db)
                q = tuple(a[k] + t * (b[k] - a[k]) for k in range(3))
                nueva.append(q)
                en_plano.append(q)
            elif abs(da) < 1e-9:
                en_plano.append(a)
        if len(nueva) >= 3:
            salida.append(nueva)
    tapa = _ordenar_en_plano(en_plano, n)
    if len(tapa) >= 3:
        salida.append(tapa)
    return orientar(salida)


def _ordenar_en_plano(puntos, n):
    unicos = []
    for q in puntos:
        if all(math.dist(q, u) > 1e-6 for u in unicos):
            unicos.append(q)
    if len(unicos) < 3:
        return []
    cen = [sum(q[i] for q in unicos) / len(unicos) for i in range(3)]
    e1 = _resta(unicos[0], cen)
    l1 = math.sqrt(_punto(e1, e1))
    e1 = tuple(x / l1 for x in e1)
    e2 = _cruz(n, e1)
    return sorted(unicos, key=lambda q: math.atan2(_punto(_resta(q, cen), e2),
                                                   _punto(_resta(q, cen), e1)))


def a_malla(caras, fn=None):
    """Polígonos convexos → malla con vértices compartidos (abanico)."""
    m, indice = M.Malla(), {}

    def idx(q):
        if fn:
            q = fn(*q)
        clave = tuple(round(x, 5) for x in q)
        if clave not in indice:
            indice[clave] = m.punto(*q)
        return indice[clave]

    for c in caras:
        ids = [idx(q) for q in c]
        for i in range(1, len(ids) - 1):
            m.cara(ids[0], ids[i], ids[i + 1])
    return m.normalizar()


# ─── Texto sobre las caras ─────────────────────────────────────────────────

def caras_al_frente(caras, lado=-1):
    """Las caras que miran a −y (lado −1) o a +y (lado +1), proyectadas al
    plano xz, cada una con su plano escrito como y = a·x + b·z + d."""
    salida = []
    for c in caras:
        nrm = _cruz(_resta(c[1], c[0]), _resta(c[2], c[0]))
        if nrm[1] * lado > 1e-9:
            k = _punto(nrm, c[0])
            plano = (-nrm[0] / nrm[1], -nrm[2] / nrm[1], k / nrm[1])
            salida.append((M.orientar([(q[0], q[2]) for q in c]), plano))
    return salida


def _cruce2d(a, b, p, q):
    """Punto donde el segmento p–q corta la recta a–b."""
    d1 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    d2 = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])
    t = d1 / (d1 - d2)
    return (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))


def recortar2d(sujeto, recorte):
    """Sutherland–Hodgman: `sujeto` dentro del polígono convexo `recorte`
    (los dos antihorarios)."""
    salida = list(sujeto)
    for i in range(len(recorte)):
        a, b = recorte[i], recorte[(i + 1) % len(recorte)]
        entrada, salida = salida, []
        if not entrada:
            break
        lado = lambda q: (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]) >= -1e-12
        for j, q in enumerate(entrada):
            r = entrada[(j + 1) % len(entrada)]
            if lado(q):
                salida.append(q)
            if lado(q) != lado(r):
                salida.append(_cruce2d(a, b, q, r))
    return salida


def texto_sobre(letras, frente, alto, lado=-1):
    """Letras en relieve que siguen las caras del frente (lado −1, hacia −y)
    o de atrás (lado +1). Cada triángulo de la letra se recorta con cada
    cara; el pedazo se apoya en el plano de esa cara y sube `alto` hacia
    afuera. Atrás se lee viendo desde +y, así que ahí x va en espejo.
    Devuelve la malla en el marco de la esfera."""
    if lado > 0:
        letras = [([(-x, z) for x, z in e], [[(-x, z) for x, z in h] for h in hs])
                  for e, hs in letras]
    facetas = [(poly, plano, (min(q[0] for q in poly), max(q[0] for q in poly),
                              min(q[1] for q in poly), max(q[1] for q in poly)))
               for poly, plano in caras_al_frente(frente, lado)]
    piezas = []
    for ext, huecos in letras:
        pts, tris, ok = M.triangular(ext, huecos)
        if not ok:
            sys.exit("No salió la triangulación de una letra")
        for tri in tris:
            t = M.orientar([pts[i] for i in tri])
            x0, x1 = min(q[0] for q in t), max(q[0] for q in t)
            z0, z1 = min(q[1] for q in t), max(q[1] for q in t)
            for poly, plano, (a0, a1, b0, b1) in facetas:
                if x1 < a0 or x0 > a1 or z1 < b0 or z0 > b1:
                    continue
                pz = recortar2d(t, poly)
                if len(pz) >= 3 and abs(M.area_con_signo(pz)) > 1e-9:
                    piezas.append((pz, plano))

    m, indice = M.Malla(), {}

    def vert(q, plano, arriba):
        clave = (round(q[0], 5), round(q[1], 5), arriba)
        if clave not in indice:
            y = plano[0] * q[0] + plano[1] * q[1] + plano[2]
            indice[clave] = m.punto(q[0], y + (lado * alto if arriba else 0.0), q[1])
        return indice[clave]

    aristas = {}
    for pz, plano in piezas:
        top = [vert(q, plano, True) for q in pz]
        bot = [vert(q, plano, False) for q in pz]
        for i in range(1, len(pz) - 1):
            m.cara(top[0], top[i], top[i + 1])
            m.cara(bot[0], bot[i + 1], bot[i])
        for i in range(len(pz)):
            j = (i + 1) % len(pz)
            if top[i] != top[j]:
                aristas[(top[i], top[j])] = (bot[i], bot[j])
    # Las paredes van solo en la orilla de la letra: las aristas entre dos
    # pedazos aparecen dos veces, una en cada sentido.
    for (ta, tb), (ba, bb) in aristas.items():
        if (tb, ta) not in aristas:
            m.quad(ta, ba, bb, tb)
    return m.normalizar()


# ─── Piezas ────────────────────────────────────────────────────────────────

def _cilindro(r, z0, z1, lados=32, medio=None):
    """Cilindro vertical; con `medio` = +1/−1 solo la mitad y ≥ 0 / ≤ 0."""
    if medio is None:
        poly = M.circulo_puntos(0, 0, r, lados)
    else:
        poly = [(r * math.cos(a), medio * r * math.sin(a))
                for a in (math.pi * i / lados for i in range(lados + 1))]
    return M.placa(M.orientar(poly), [], z0, z1)


def tapa(p=P):
    """Tapa gris de pie: hexágono con el hoyo del perno abajo y la argolla
    arriba. En su propio marco, base en z = 0."""
    rt, alto = p["tapa_r"], p["tapa_alto"]
    hoyo = p["perno_r"] + p["holgura"]
    fondo = p["perno_alto"] + 0.4
    hexa = [(rt * math.cos(math.pi / 3 * i), rt * math.sin(math.pi / 3 * i)) for i in range(6)]
    m = M.placa(hexa, [M.circulo_puntos(0, 0, hoyo, 32)], 0.0, fondo)
    m.unir(M.placa(hexa, [], fondo, alto))
    w, g, r_ojo = p["ojo_ancho"] / 2, p["ojo_grueso"] / 2, p["ojo_hoyo"]
    zc = alto + w
    ojo = [(-w, alto - 0.5), (w, alto - 0.5)] + PL._arco(0, zc, w, 0, 180, 24)
    placa = M.placa(M.orientar(ojo), [M.orientar(M.circulo_puntos(0, zc, r_ojo, 24), False)], -g, g)
    return m, PL.transformar(placa, lambda x, y, z: (x, z, y))


def logo_contornos(ruta, ancho):
    """[(exterior, huecos)] de un .json de contornos (en px, y hacia
    arriba), escalado a `ancho` mm y centrado en (0, 0)."""
    piezas = json.loads(Path(ruta).read_text())["piezas"]
    xs = [q[0] for e, _ in piezas for q in e]
    ys = [q[1] for e, _ in piezas for q in e]
    k = ancho / (max(xs) - min(xs))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    # Un trazo de píxeles deja muchos puntos alineados y a la misma x, y eso
    # atora el recorte por orejas al puentear huecos: un empujón de una
    # diezmilésima de mm, distinto en cada punto, deshace los empates.
    empuje = lambda i: 1e-4 * math.sin(i * 12.9898)
    a_mm = lambda c: [((x - cx) * k + empuje(i), (y - cy) * k + empuje(i + 7))
                      for i, (x, y) in enumerate(c)]
    return [(M.orientar(a_mm(e)), [M.orientar(a_mm(h), False) for h in hs]) for e, hs in piezas]


def construir(p=P, logo_atras=None, entera=False):
    """Piezas en su marco de impresión: {nombre: (malla, extrusor)}, y el
    armado (para el mosaico) en el marco de la esfera."""
    R = p["radio"]
    z_top = R - p["copete"]
    bola = esfera(p)
    if not convexa(bola):
        sys.exit("La esfera no salió convexa")
    bola = recortar(bola, (0, 0, 1), z_top)
    if entera:
        return _construir_entera(bola, p, logo_atras)

    frente = recortar(bola, (0, 1, 0), 0.0)
    atras = recortar(bola, (0, -1, 0), 0.0)

    # Texto: «Stratboost» sin apretar las letras (a este tamaño se juntan).
    letras = PL.logo({"logo_ancho": p["texto_ancho"], "logo_espaciado": 0.0})
    piezas_texto = [(e, hs) for ps in letras.values() for e, hs in ps]
    texto_esfera = texto_sobre(piezas_texto, frente, p["texto_alto"])

    # Perno: medio cilindro en cada mitad, hundido en la esfera.
    zb0, zb1 = z_top - p["perno_hundido"], z_top + p["perno_alto"]
    perno_f = _cilindro(p["perno_r"], zb0, zb1, medio=-1)
    perno_a = _cilindro(p["perno_r"], zb0, zb1, medio=+1)

    # Marcos de impresión. Frente: el corte al plato y el texto arriba.
    al_frente = lambda x, y, z: (x, z, -y)
    al_atras = lambda x, y, z: (x, -z, y)
    m_frente = a_malla(frente, al_frente)
    texto = PL.transformar(texto_esfera, al_frente)
    logo_esfera = None
    if logo_atras:
        logo_esfera = texto_sobre(logo_contornos(logo_atras, p["logo_atras_ancho"]),
                                  atras, p["texto_alto"], lado=+1)
    m_atras = a_malla(atras, al_atras)
    m_tapa, m_ojo = tapa(p)

    # Cada sólido es una parte aparte: donde dos se enciman (el perno dentro
    # de la esfera, la argolla dentro de la tapa) los junta Bambu.
    impresion = {
        "Frente": (m_frente, NEGRO),
        "Frente perno": (PL.transformar(perno_f, al_frente), NEGRO),
        "Texto": (texto, GRIS),
        "Atras": (m_atras, NEGRO),
        "Atras perno": (PL.transformar(perno_a, al_atras), NEGRO),
        "Tapa": (m_tapa, GRIS),
        "Tapa argolla": (m_ojo, GRIS),
    }
    if logo_esfera:
        impresion["Logo atras"] = (PL.transformar(logo_esfera, al_atras), GRIS)
    # Armado: de vuelta al marco de la esfera.
    de_frente = lambda x, y, z: (x, -z, y)
    de_atras = lambda x, y, z: (x, z, -y)
    armado = {
        "Frente": (PL.transformar(m_frente, de_frente), NEGRO),
        "Frente perno": (perno_f, NEGRO),
        "Texto": (PL.transformar(texto, de_frente), GRIS),
        "Atras": (PL.transformar(m_atras, de_atras), NEGRO),
        "Atras perno": (perno_a, NEGRO),
        "Tapa": (m_tapa.trasladada(0, 0, z_top), GRIS),
        "Tapa argolla": (m_ojo.trasladada(0, 0, z_top), GRIS),
    }
    if logo_esfera:
        armado["Logo atras"] = (logo_esfera, GRIS)
    return impresion, armado


def _construir_entera(bola, p, logo_atras):
    """La esfera de una pieza, de pie sobre el aplanado de abajo."""
    R, z_top = p["radio"], p["radio"] - p["copete"]
    z_pie = -(R - p["pie"])
    bola = recortar(bola, (0, 0, -1), -z_pie)
    letras = PL.logo({"logo_ancho": p["texto_ancho"], "logo_espaciado": 0.0})
    texto = texto_sobre([(e, hs) for ps in letras.values() for e, hs in ps],
                        bola, p["texto_alto"])
    perno = _cilindro(p["perno_r"], z_top - p["perno_hundido"], z_top + p["perno_alto"])
    m_tapa, m_ojo = tapa(p)
    armado = {
        "Esfera": (a_malla(bola), NEGRO),
        "Esfera perno": (perno, NEGRO),
        "Texto": (texto, GRIS),
        "Tapa": (m_tapa.trasladada(0, 0, z_top), GRIS),
        "Tapa argolla": (m_ojo.trasladada(0, 0, z_top), GRIS),
    }
    if logo_atras:
        armado["Logo atras"] = (texto_sobre(logo_contornos(logo_atras, p["logo_atras_ancho"]),
                                            bola, p["texto_alto"], lado=+1), GRIS)
    impresion = {n: (m.trasladada(0, 0, -z_pie), ext) for n, (m, ext) in armado.items()
                 if not n.startswith("Tapa")}
    impresion["Tapa"] = (m_tapa, GRIS)
    impresion["Tapa argolla"] = (m_ojo, GRIS)
    return impresion, armado


# Qué partes forman cada objeto del plato. Un objeto existe si su primera
# parte se armó (las mitades o la esfera entera); el logo de atrás es
# opcional.
OBJETOS = {
    "Frente": ("Frente", "Frente perno", "Texto"),
    "Atras": ("Atras", "Atras perno", "Logo atras"),
    "Esfera": ("Esfera", "Esfera perno", "Texto", "Logo atras"),
    "Tapa": ("Tapa", "Tapa argolla"),
}


def _partes(impresion, obj):
    """Las partes del objeto que de verdad se armaron; ninguna si el objeto
    no va en este modo."""
    if OBJETOS[obj][0] not in impresion:
        return []
    return [n for n in OBJETOS[obj] if n in impresion]


def _base(impresion):
    """El objeto que define la rejilla: la esfera entera o el frente."""
    return "Esfera" if "Esfera" in impresion else "Frente"


def _caja(impresion, obj):
    cajas = [impresion[n][0].caja() for n in _partes(impresion, obj)]
    return ([min(c[0][i] for c in cajas) for i in range(3)],
            [max(c[1][i] for c in cajas) for i in range(3)])


def acomodar(impresion, hueco=8.0):
    """Un juego en fila, para la vista del plato."""
    salida, x = {}, 0.0
    for obj in OBJETOS:
        partes = _partes(impresion, obj)
        if not partes:
            continue
        mn, mx = _caja(impresion, obj)
        for nom in partes:
            m, ext = impresion[nom]
            salida[nom] = (m.trasladada(x - mn[0], -(mn[1] + mx[1]) / 2, 0), ext)
        x += mx[0] - mn[0] + hueco
    return salida


def _celda_torre(impresion):
    """Centro de la celda libre (atrás a la derecha) de la rejilla."""
    mn, mx = _caja(impresion, _base(impresion))
    return 128 + mx[0] - mn[0] + 8.0, 128 + mx[1] - mn[1] + 6.0


def placas(impresion, juegos, una_placa=False):
    """[(placa, objeto, dx, dy)]: en la placa 1 las mitades en rejilla de 3
    columnas dejando libre la esquina de la torre de purga; las tapas en la
    placa 2, o con `una_placa` en esa misma celda, a la izquierda y abajo de
    la torre (que va arriba a la derecha). dx, dy llevan el centro del objeto
    a su lugar en la cama."""
    salida = []
    mn, mx = _caja(impresion, _base(impresion))
    paso_x, paso_y = mx[0] - mn[0] + 8.0, mx[1] - mn[1] + 6.0
    if _base(impresion) == "Esfera":
        mitades = ["Esfera"] * juegos
    else:
        mitades = [o for _ in range(juegos) for o in ("Frente", "Atras")]
    celdas = [(c, f) for f in range(3) for c in range(3) if (c, f) != (2, 2)]
    if len(mitades) > len(celdas):
        sys.exit("En la placa caben %d piezas" % len(celdas))
    for obj, (c, f) in zip(mitades, celdas):
        mn, mx = _caja(impresion, obj)
        salida.append((1, obj, 128 + (c - 1) * paso_x - (mn[0] + mx[0]) / 2,
                       128 + (f - 1) * paso_y - (mn[1] + mx[1]) / 2))
    mn, mx = _caja(impresion, "Tapa")
    cx, cy = _celda_torre(impresion)
    for k in range(juegos):
        c, f = k % 2, k // 2
        if una_placa:
            x, y = cx - 27 + 14 * c, cy - 26 + 14 * f
        else:
            x, y = PASO_PLACA + 128 + (c - 0.5) * 20, 128 + (f - 0.5) * 20
        salida.append((1 if una_placa else 2, "Tapa",
                       x - (mn[0] + mx[0]) / 2, y - (mn[1] + mx[1]) / 2))
    return salida


def guardar_3mf(impresion, juegos, ruta, nombre, miniatura=None, una_placa=False):
    """Objetos con sus partes (cada una con su extrusor) en una o dos
    placas, y los ajustes del proyecto donante con LAMINADO encima."""
    lugares = placas(impresion, juegos, una_placa)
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
    ids, siguiente = {}, 1
    for nom, (m, _) in impresion.items():
        ids[nom] = siguiente
        modelo.append('<object id="%d" type="model"><mesh><vertices>' % siguiente)
        modelo += ['<vertex x="%.4f" y="%.4f" z="%.4f"/>' % q for q in m.v]
        modelo.append('</vertices><triangles>')
        modelo += ['<triangle v1="%d" v2="%d" v3="%d"/>' % tr for tr in m.t]
        modelo.append('</triangles></mesh></object>')
        siguiente += 1
    ensambles = {}
    for obj in OBJETOS:
        partes = _partes(impresion, obj)
        if not partes:
            continue
        ensambles[obj] = siguiente
        modelo.append('<object id="%d" type="model"><components>' % siguiente)
        modelo += ['<component objectid="%d"/>' % ids[n] for n in partes]
        modelo.append('</components></object>')
        siguiente += 1
    modelo.append('</resources><build>')

    # En model_settings cada copia del plato es un objeto propio (Bambu
    # numera las instancias por objeto); aquí van como items distintos del
    # mismo ensamble, y cada item se declara en su placa.
    ajustes = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>']
    for obj in OBJETOS:
        partes = _partes(impresion, obj)
        if obj not in ensambles:
            continue
        ajustes += ['  <object id="%d">' % ensambles[obj],
                    '    <metadata key="name" value="%s"/>' % obj,
                    '    <metadata key="extruder" value="%d"/>' % impresion[partes[0]][1]]
        for k, n in enumerate(partes, start=1):
            ajustes += ['    <part id="%d" subtype="normal_part">' % k,
                        '      <metadata key="name" value="%s"/>' % n,
                        '      <metadata key="extruder" value="%d"/>' % impresion[n][1],
                        '    </part>']
        ajustes.append('  </object>')
    instancias = {o: 0 for o in OBJETOS}
    por_placa = {}
    for placa, obj, dx, dy in lugares:
        modelo.append('<item objectid="%d" transform="1 0 0 0 1 0 0 0 1 %.4f %.4f 0" printable="1"/>'
                      % (ensambles[obj], dx, dy))
        por_placa.setdefault(placa, []).append((ensambles[obj], instancias[obj]))
        instancias[obj] += 1
    modelo.append('</build></model>')
    for placa, lista in sorted(por_placa.items()):
        ajustes += ['  <plate>', '    <metadata key="plater_id" value="%d"/>' % placa,
                    '    <metadata key="plater_name" value="%s"/>'
                    % ("Tapas" if placa == 2 else "Esferas" if una_placa or _base(impresion) == "Esfera"
                       else "Mitades")]
        for oid, inst in lista:
            ajustes += ['    <model_instance>',
                        '      <metadata key="object_id" value="%d"/>' % oid,
                        '      <metadata key="instance_id" value="%d"/>' % inst,
                        '    </model_instance>']
        ajustes.append('  </plate>')
    ajustes.append('</config>')

    with zipfile.ZipFile(AJUSTES) as z:
        cfg = json.loads(z.read("Metadata/project_settings.config"))
    cfg.update(LAMINADO)
    if _base(impresion) == "Esfera":
        # De pie, la franja de caras que mira al piso necesita soporte.
        cfg.update({"enable_support": "1", "support_type": "tree(auto)"})
    # La torre va en la celda libre de la rejilla (esquina de atrás a la
    # derecha); su posición es la esquina de abajo a la izquierda. Con las
    # tapas en la misma celda se corre arriba a la derecha.
    cx, cy = _celda_torre(impresion)
    ancho = float(cfg.get("prime_tower_width", 35))
    tx, ty = (cx + 1, cy) if una_placa else (cx - ancho / 2, cy - ancho / 2)
    n = len(por_placa)
    cfg["wipe_tower_x"] = ["%.1f" % tx] * n
    cfg["wipe_tower_y"] = ["%.1f" % ty] * n
    dif = cfg.get("different_settings_to_system") or [""]
    dif[0] = ";".join(sorted(set(filter(None, dif[0].split(";")))
                             | {k for k in LAMINADO if not k.startswith("filament")}))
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
    ap.add_argument("--nombre", default="Esfera Stratboost")
    ap.add_argument("--3mf", dest="tmf", action="store_true", help="además el .3mf")
    ap.add_argument("--juegos", type=int, default=4, help="esferas por placa (máx. 4)")
    ap.add_argument("--una-placa", action="store_true", help="las tapas en la placa de las mitades")
    ap.add_argument("--entera", action="store_true", help="la esfera de una pieza, de pie con soporte")
    ap.add_argument("--logo-atras", help=".json de contornos del logo que va atrás")
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)

    impresion, armado = construir(logo_atras=a.logo_atras, entera=a.entera)
    mn, mx = impresion["Texto"][0].caja()
    print("Texto: de z %.1f a %.1f al imprimir (%.0f capas de 0.2 con gris)"
          % (mn[2], mx[2], (mx[2] - mn[2]) / 0.2))
    for nom, (m, ext) in impresion.items():
        mn, mx = m.caja()
        print("  %-6s extrusor %d  %5d triángulos  %5.1f × %5.1f × %5.1f mm  %.1f cm³"
              % (nom, ext, len(m.t), mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2],
                 abs(m.volumen()) / 1000))
    v, t, _ = PL.juntar(armado, COLORES)
    xs, ys, zs = zip(*v)
    print("Armada: %.1f × %.1f × %.1f mm" % (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)))

    base = out / a.nombre
    PL.mosaico_color(armado, COLORES, str(base) + ".precheck.png")
    plato = acomodar(impresion)
    vp, tp, cp = PL.juntar(plato, COLORES)
    render.render(vp, tp, tam=640, suavizado=2, colores=cp,
                  direccion=render.vector_vista(20, 40), ruta=str(base) + ".plato.png")
    exportar.guardar_stl([(n, m, 0.0, 0.0) for n, (m, _) in plato.items()],
                         str(base) + ".stl", a.nombre)
    print("Mosaico →", str(base) + ".precheck.png")
    if a.tmf:
        va, ta, ca = PL.juntar(armado, COLORES)
        mini = render.render(va, ta, tam=256, suavizado=2, colores=ca)
        guardar_3mf(impresion, a.juegos, str(base) + ".3mf", a.nombre, miniatura=mini,
                    una_placa=a.una_placa)
        print("3MF →", str(base) + ".3mf")


if __name__ == "__main__":
    main()
