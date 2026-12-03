#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Porta esponja con toallero «resistente»: charola que escurre + marco en U.

Sale de la investigación del 2026-12-03 (porta esponja con toallero): lo que
vende es el organizador compacto junto a la tarja, y las quejas del más
vendido (+500, 3.7★) son que el toallero se suelta, que se siente frágil y
que se vuelca. Respuesta:

  * Dos piezas. El marco en U se imprime ACOSTADO: las capas corren a lo
    largo de los postes y el jalón del trapo flexiona dentro de cada capa,
    no entre capas.
  * El marco entra con dos espigas de 10 × 10 × 21 mm a un lomo macizo al
    fondo de la base (holgura 0.15 por lado); el hombro del poste asienta en
    el lomo y es el que aguanta la palanca. Esquinas de arriba con cartela.
  * Base ancha (180 × 130) y baja: no se vuelca.
  * Piso inclinado hacia un pico al centro del frente; la esponja va sobre
    costillas, con un canal libre al frente para que el agua llegue al pico.

Vista de costado (y = fondo, z = alto):

              ┌┐   ← barra del toallero
              ││
              ││   ← poste (14 × 14)
    ┌─────────┤├┐  ← lomo con los zócalos
    │ ▁▁▁▁▁▁▁ │ │  ← costillas (esponja encima)
   ═╧═════════╧═┘  ← piso inclinado, pico al frente

Cabe desarmada en la caja de 20 × 16 × 11: base 180 × 130 × 28 y marco
166 × 149 × 14 apilados.

    python3 generadores/porta_esponja_toallero.py --salida <carpeta> [--3mf]
"""

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nucleo import exportar, malla as M, render     # noqa: E402
import estante_tazas                                          # noqa: E402
from estante_tazas import Lamina, extruir_yz, prisma, _cerrar  # noqa: E402

P = {
    "largo": 180.0,         # x: frente de la base       (caja 200)
    "fondo": 130.0,         # y: de frente a atrás       (caja 160)
    "alto": 28.0,           # z: paredes y lomo
    "redondeo": 10.0,       # esquinas de la base vistas desde arriba
    "pared": 3.0,
    "lomo": 26.0,           # fondo del lomo macizo de atrás
    "piso_frente": 2.4,     # grueso del piso en el frente…
    "piso_atras": 5.6,      # …y atrás (pendiente hacia el pico)
    "costilla_ancho": 2.4,
    "costilla_paso": 13.0,
    "costilla_sobre": 4.0,  # la cara de arriba de las costillas, sobre el piso de atrás
    "canal": 9.0,           # franja libre al frente, de costilla a pared
    "pico_ancho": 30.0,
    "pico_sale": 8.0,
    "barra": 14.0,          # perfil cuadrado del marco
    "marco_alto": 128.0,    # del lomo a lo de arriba de la barra
    "poste_margen": 4.0,    # de la pared de afuera al poste
    "cartela": 10.0,        # refuerzo a 45° en las esquinas de arriba
    "espiga": 10.0,
    "espiga_largo": 21.0,
    "holgura": 0.15,
    "esponja": "110x75x30",  # solo para el render
}

E = 0.3                     # traslape entre partes que se funden


def rr(x0, y0, x1, y1, r, n=10):
    """Rectángulo redondeado antihorario; empieza en el arco de abajo a la
    derecha y termina donde acaba el arco de abajo a la izquierda."""
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                       (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def recortar_y(poly, y_min):
    """Sutherland–Hodgman contra el semiplano y ≥ y_min."""
    sal = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        ina, inb = a[1] >= y_min, b[1] >= y_min
        if ina:
            sal.append(a)
        if ina != inb:
            t = (y_min - a[1]) / (b[1] - a[1])
            sal.append((a[0] + t * (b[0] - a[0]), y_min))
    return sal


def caja(x0, x1, y0, y1, z0, z1):
    return _cerrar(M.placa(M.orientar([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]),
                           [], z0, z1))


def perfil_yz(puntos):
    lam = Lamina()
    lam.poligono(M.orientar(puntos))
    return lam.tupla()


def postes(p):
    """Centros x de los postes, y del centro del poste, y de la cara de atrás
    (la que va en la cama al imprimir el marco acostado)."""
    L, D, w, b = p["largo"], p["fondo"], p["pared"], p["barra"]
    xa = w + p["poste_margen"] + b / 2
    yc = D - w - (p["lomo"] - w) / 2
    return (xa, L - xa), yc, yc + b / 2


def base(p):
    L, D, H, r, w = p["largo"], p["fondo"], p["alto"], p["redondeo"], p["pared"]
    g, lomo = p["pico_ancho"], p["lomo"]
    y_lomo = D - lomo
    partes = []

    # Paredes: una «C» con el hueco del pico al centro del frente.
    afuera = rr(0, 0, L, D, r)
    adentro = rr(w, w, L - w, D - w, r - w)
    contorno = ([(L / 2 + g / 2, 0.0)] + afuera + [(L / 2 - g / 2, 0.0)]
                + [(L / 2 - g / 2, w)] + adentro[::-1] + [(L / 2 + g / 2, w)])
    partes.append(_cerrar(M.placa(contorno, [], 0.0, H)))

    # Piso: losa pareja + cuña que sube hacia atrás.
    pf, pa = p["piso_frente"], p["piso_atras"]
    partes.append(_cerrar(M.placa(rr(w - E, w - E, L - w + E, D - w + E, r - w + E),
                                  [], 0.0, pf)))
    partes.append(extruir_yz(perfil_yz([(w, pf - E), (y_lomo + E, pf - E),
                                        (y_lomo + E, pa), (w, pf)]),
                             w - E, L - w + E))

    def piso(y):
        return pf + (pa - pf) * (y - w) / (y_lomo - w)

    # Pico: lengüeta que sigue bajando hacia la tarja.
    partes.append(extruir_yz(perfil_yz([(-p["pico_sale"], 0.0), (w + E, 0.0),
                                        (w + E, pf), (-p["pico_sale"], pf - 1.0)]),
                             L / 2 - g / 2, L / 2 + g / 2))

    # Costillas: cara de arriba plana (la esponja asienta parejo).
    z_cost = pa + p["costilla_sobre"]
    y0, y1 = w + p["canal"], y_lomo + E
    ca, paso = p["costilla_ancho"], p["costilla_paso"]
    util = L - 2 * w - 2 * 7.0
    n = int(util // paso) + 1
    x_ini = L / 2 - (n - 1) * paso / 2
    for i in range(n):
        xc = x_ini + i * paso
        partes.append(extruir_yz(perfil_yz([(y0, piso(y0) - E), (y1, piso(y1) - E),
                                            (y1, z_cost), (y0, z_cost)]),
                                 xc - ca / 2, xc + ca / 2))

    # Lomo macizo con los zócalos del marco (ciegos, abren hacia arriba).
    (xa, xb), yc, yb = postes(p)
    h, s = p["holgura"], p["espiga"]
    planta = recortar_y(rr(w - E, w - E, L - w + E, D - w + E, r - w + E), y_lomo)
    z_fondo = H - p["espiga_largo"] - 1.0
    huecos = [M.orientar([(x - s / 2 - h, yb - s - h), (x + s / 2 + h, yb - s - h),
                          (x + s / 2 + h, yb + h), (x - s / 2 - h, yb + h)], False)
              for x in (xa, xb)]
    partes.append(_cerrar(M.placa(M.orientar(planta), [], 0.0, z_fondo + E)))
    partes.append(_cerrar(M.placa(M.orientar(planta), huecos, z_fondo, H)))

    pieza = M.Malla()
    for m in partes:
        if m.aristas_sueltas():
            raise RuntimeError("una parte de la base salió abierta")
        pieza.unir(m)
    info = {"zona de la esponja (x × y)": "%.0f × %.0f" % (L - 2 * w, y_lomo - w),
            "costillas": n, "arriba de costillas z": z_cost,
            "pendiente del piso °": math.degrees(math.atan((pa - pf) / (y_lomo - w))),
            "fondo de zócalo z": z_fondo}
    return pieza, info


def marco(p):
    """El marco tal como se usa (asentado sobre el lomo)."""
    H, b, t, c = p["alto"], p["barra"], p["marco_alto"], p["cartela"]
    (xa, xb), yc, yb = postes(p)
    s, el = p["espiga"], p["espiga_largo"]
    y0, y1 = yc - b / 2, yc + b / 2
    top = H + t
    partes = [caja(x - b / 2, x + b / 2, y0, y1, H, top) for x in (xa, xb)]
    partes.append(caja(xa - b / 2, xb + b / 2, y0, y1, top - b, top))
    for x, sg in ((xa + b / 2, 1), (xb - b / 2, -1)):
        z = top - b
        partes.append(prisma([[(x - sg * E, y, z + E), (x + sg * c, y, z + E),
                               (x - sg * E, y, z - c)] for y in (y0, y1)]))
    for x in (xa, xb):
        partes.append(caja(x - s / 2, x + s / 2, yb - s, yb, H - el, H + E))
    pieza = M.Malla()
    for m in partes:
        if m.aristas_sueltas():
            raise RuntimeError("una parte del marco salió abierta")
        pieza.unir(m)
    return pieza


def acostar_marco(m, p):
    """Cara de atrás del marco a la cama: espigas al ras de la cama."""
    _, _, yb = postes(p)
    out = M.Malla()
    out.v = [(x, z, yb - y) for x, y, z in m.v]
    out.t = list(m.t)
    return out.normalizar()


def esponja(p):
    a, b, c = (float(v) for v in p["esponja"].split("x"))
    L, w = p["largo"], p["pared"]
    z0 = p["piso_atras"] + p["costilla_sobre"]
    y0 = w + p["canal"] - 2
    return caja(L / 2 - a / 2, L / 2 + a / 2, y0, y0 + b, z0, z0 + c)


# Perfil de la casa para la P2S (PLA Basic, 0.20 Standard). El del estante de
# tazas apunta a un florero que ya no existe; este sí está.
AJUSTES = (Path.home() / "Desktop" / "own design 3d" / "Pruebas de productos"
           / "EstanteTazas_japandi.3mf")
LAMINADO = {"wall_loops": "4", "sparse_infill_density": "15%",
            "sparse_infill_pattern": "gyroid", "enable_support": "0",
            "top_shell_layers": "4", "bottom_shell_layers": "3",
            "seam_position": "back"}


def aplicar_perfil(ruta, laminado):
    if not AJUSTES.exists():
        raise SystemExit("falta el perfil de la casa: %s" % AJUSTES)
    estante_tazas.AJUSTES = AJUSTES
    estante_tazas.aplicar_perfil(ruta, laminado)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=".")
    ap.add_argument("--nombre", default="PortaEsponja_Toallero")
    ap.add_argument("--3mf", dest="tres_mf", action="store_true",
                    help="arma el 3MF de impresión: base + marco acostado")
    for k, v in P.items():
        ap.add_argument("--" + k.replace("_", "-"), dest=k, type=type(v), default=v)
    a = ap.parse_args()
    p = {k: getattr(a, k) for k in P}
    sal = Path(a.salida).expanduser()
    sal.mkdir(parents=True, exist_ok=True)

    b, info = base(p)
    m = marco(p)
    armado = M.Malla().unir(b).unir(m)
    exportar.guardar_stl([("armado", armado, 0, 0)], sal / (a.nombre + ".stl"), a.nombre)
    vista = render.vector_vista(-32, 26)
    png = render.render(armado.v, armado.t, tam=640, suavizado=2, direccion=vista,
                        ruta=sal / (a.nombre + ".png"))
    con = M.Malla().unir(armado).unir(esponja(p))
    render.render(con.v, con.t, tam=640, suavizado=2, direccion=vista,
                  ruta=sal / (a.nombre + "_con_esponja.png"))

    if a.tres_mf:
        # Juntas no caben en la placa de 256 (180 + 166 mm): un 3MF por pieza.
        for parte, malla, nota in (
                ("Base", b, "base: charola, lomo y zócalos"),
                ("Marco", acostar_marco(m, p), "marco acostado, espigas en la cama")):
            ruta = sal / ("%s_%s.3mf" % (a.nombre, parte))
            exportar.guardar_3mf(exportar.acomodar([(parte.lower(), malla)], 128.0),
                                 ruta, a.nombre + " " + parte, miniatura=png,
                                 notas=nota, parametros=p)
            aplicar_perfil(ruta, LAMINADO)
            print(ruta)

    (x0, y0, z0), (x1, y1, z1) = armado.caja()
    (_, _, _), (_, _, zb) = b.caja()
    mf = acostar_marco(m, p).caja()
    print(sal / (a.nombre + ".stl"))
    print("  Armado        %.0f × %.0f × %.0f mm (con pico)" % (x1 - x0, y1 - y0, z1 - z0))
    print("  Base          %.0f × %.0f × %.0f mm" % (x1 - x0, p["fondo"], zb))
    print("  Marco acostado %.0f × %.0f × %.0f mm" % tuple(mf[1][i] - mf[0][i] for i in range(3)))
    for k, v in info.items():
        print("  %-26s %s" % (k, round(v, 1) if isinstance(v, float) else v))
    print("  Volumen sólido base %.0f cm³ · marco %.0f cm³"
          % (b.volumen() / 1000, m.volumen() / 1000))


if __name__ == "__main__":
    main()
