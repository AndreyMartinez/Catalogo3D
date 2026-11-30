#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Portacepillos flor: dos vasos de gajos trenzados con la boca de capullo,
sueltos sobre la bandeja del portacubiertos trenzado.

Sale de la ronda de propuestas del 11-29: la base es el Florero Gajos Trenzado
(4 gajos girando 90°) y la estructura, la del Portacubiertos Trenzado (vasos
que se asientan en una bandeja que los abraza). Los dos vasos son chicos e
iguales; la boca cierra un poco y sube en cada gajo, así se lee como flor.

    python3 portacepillos_flor.py --solo-stl --salida /ruta    # para el precheck
    python3 portacepillos_flor.py --boca 0.76 --ola 6
    python3 portacepillos_flor.py --plato vasos                # 9 vasos por plato

El vaso es `maceta_gajos.cuerpo` con drenaje en el piso. La bandeja es
`portacubiertos_trenzado.bandeja` con un vaso redondo de mismo perfil: abajo
de la panza los dos perfiles son la misma curva (cuarto de seno de la base a
la panza), así el asiento sigue a las crestas de los gajos.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import maceta_gajos as G                                  # noqa: E402
import portacubiertos_trenzado as T                       # noqa: E402
from nucleo import exportar, malla as M, render           # noqa: E402

PRUEBAS = Path.home() / "Desktop" / "own design 3d" / "Pruebas de productos"
AJUSTES = PRUEBAS / "Portacubiertos_Oleaje_M.3mf"         # los de la maceta de gajos
PLATO = 256.0

VASO = dict(G.P, **{
    "diametro": 70.0,
    "alto": 76.0,            # al centro; con el sesgo, 69 adelante y 83 atrás
    "lobulos": 4,
    "pliegue": 8.0,
    "redondeo": 1.5,
    "base": 0.80,
    "panza": 0.40,
    "boca": 0.72,            # B de la ronda 11-29 era 0.60: «más abierta»
    "cierre": 1.0,
    "ola": 6.0,              # los pétalos: la boca sube en cada gajo
    "giro": 90.0,
    "orientacion": 45.0,     # v6: dos pétalos adelante y dos atrás, con la V
                             # del pliegue al frente (v1–v5: un pétalo al frente)
    "sesgo": 14.0,           # boca en diagonal como la pared de la bandeja
    "pared": 1.24,
    "drenaje": 4.0,
})

BANDEJA = dict(T.BANDEJA, vasos=2, largo=0.0, alto=34.0, alto_frente=18.0)


def asiento(v):
    """Vaso redondo con el perfil de las crestas de los gajos, para la bandeja."""
    R = v["diametro"] / 2.0
    return dict(T.VASO, radio_base=v["base"] * R, radio_panza=R,
                altura_panza=v["panza"], radio_boca=v["boca"] * R, alto=v["alto"])


def rejilla(mallas, ancho, alto, hueco=8.0):
    """Acomoda piezas iguales de ancho × alto en filas, centradas en el plato."""
    cols = max(1, int((PLATO - 10 + hueco) // (ancho + hueco)))
    filas = -(-len(mallas) // cols)
    assert filas * alto + (filas - 1) * hueco <= PLATO - 10, \
        "no caben %d en el plato" % len(mallas)
    return [(nombre, m,
             PLATO / 2 + (i % cols - (min(cols, len(mallas)) - 1) / 2) * (ancho + hueco),
             PLATO / 2 + (i // cols - (filas - 1) / 2) * (alto + hueco))
            for i, (nombre, m) in enumerate(mallas)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(PRUEBAS))
    ap.add_argument("--nombre", default="Portacepillos_Flor")
    ap.add_argument("--plato", choices=("juego", "vasos", "bandejas"), default="juego",
                    help="juego = bandeja + 2 vasos; vasos o bandejas = plato lleno de una sola")
    ap.add_argument("--ajustes", default=str(AJUSTES),
                    help="otro .3mf de Bambu Studio del que copiar el laminado")
    ap.add_argument("--solo-stl", action="store_true",
                    help="para el precheck: el juego armado, sin 3MF")
    for k, val in VASO.items():
        ap.add_argument("--" + k.replace("_", "-"), dest=k, type=type(val), default=None)
    ap.add_argument("--alto-bandeja", type=float, default=None)
    ap.add_argument("--alto-frente", type=float, default=None)
    a = ap.parse_args()

    v, b = dict(VASO), dict(BANDEJA)
    for k in v:
        if getattr(a, k) is not None:
            v[k] = getattr(a, k)
    if a.alto_bandeja:
        b["alto"] = a.alto_bandeja
    if a.alto_frente:
        b["alto_frente"] = a.alto_frente

    vaso, _ = G.cuerpo(v)
    ban, centros = T.bandeja(asiento(v), b)
    juego = T.juego_armado(vaso, ban, centros, b["piso"] + b["patas"])

    carpeta = Path(a.salida).expanduser()
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / (a.nombre + ".3mf")
    if a.solo_stl:
        exportar.guardar_stl([("juego", juego, 0, 0)], ruta.with_suffix(".stl"), a.nombre)
        print(ruta.with_suffix(".stl"))
    else:
        (vx0, vy0, _), (vx1, vy1, _) = vaso.caja()
        (bx0, by0, _), (bx1, by1, _) = ban.caja()
        if a.plato == "vasos":
            piezas = rejilla([("vaso %d" % (i + 1), vaso) for i in range(9)],
                             vx1 - vx0, vy1 - vy0)
        elif a.plato == "bandejas":
            piezas = rejilla([("bandeja %d" % (i + 1), ban) for i in range(3)],
                             bx1 - bx0, by1 - by0, hueco=5.0)
        else:
            # La bandeja arriba y los dos vasos abajo, en fila.
            y_ban = 8 + (by1 - by0) / 2
            y_vas = 8 + (by1 - by0) + 8 + (vy1 - vy0) / 2
            piezas = [("bandeja", ban, PLATO / 2, y_ban)]
            for i, x in enumerate(T.centros_de(2, vx1 - vx0 + 8)):
                piezas.append(("vaso %d" % (i + 1), vaso, PLATO / 2 + x, y_vas))
        png = render.render(juego.v, juego.t, tam=512, suavizado=2,
                            direccion=render.vector_vista(-25, 26),
                            ruta=ruta.with_suffix(".png"))
        exportar.guardar_3mf(piezas, ruta, a.nombre, miniatura=png,
                             notas="%s · plato %s" % (a.nombre, a.plato),
                             parametros=dict(v, **{"bandeja_" + k: x for k, x in b.items()},
                                             diseno="portacepillos_flor"))
        exportar.guardar_stl(piezas, ruta.with_suffix(".stl"), a.nombre)
        if a.ajustes and Path(a.ajustes).exists():
            G.copiar_ajustes(ruta, a.ajustes)
        print(ruta)

    r_in = G.escala(v, 1.0) * (v["diametro"] / 2 - v["relieve"] - v["pliegue"]) - v["pared"]
    print("  Juego armado %.0f × %.0f × %.0f mm, boca libre ≈ %.0f mm"
          % tuple([hi - lo for lo, hi in zip(*juego.caja())] + [2 * r_in]))
    print("  Vaso ≈ %s g · bandeja ≈ %s g de malla maciza (suma de sólidos encimados)"
          % (G.gramos(vaso), T.gramos(ban)))
    print("  Aristas sueltas: vaso %d, bandeja %d"
          % (vaso.aristas_sueltas(), ban.aristas_sueltas()))


if __name__ == "__main__":
    main()
