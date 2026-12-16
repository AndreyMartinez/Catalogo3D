#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Torre de tocador en dos alturas: un tubo alto para cepillos fundido con un
cuenco bajo para algodón, en una sola pieza con estría vertical fina.

Concepto de Gemini v1 (`.claude/productos/conceptos/bano-torre-dos-alturas/`).
Sale del motor del Organizador de baño Ola (dos lóbulos fundidos, piel
«japandi» de cañas cada 4.65 mm, una sola pared). Lo nuevo:

- el labio se queda alto en todo el tubo y baja en «S» hacia el cuenco
  (el chaflán del concepto donde el tubo se encuentra con el cuenco);
- una pared curva, continuación del tubo, lo cierra por el lado del cuenco
  para que el algodón no se meta con los cepillos;
- fondo plano: en el concepto el cuenco es redondo por abajo (voladizo).

Solo biblioteca estándar. Uso:
    python3 generadores/torre_tocador.py [--ancho 190] [--alto 140] [--bajo 72]
"""

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import disenos                                                    # noqa: E402
import organizador_fregadero_ola as FO                            # noqa: E402
import organizador_bano_ola as BOLA                               # noqa: E402
from nucleo import cuerpo, malla as M, render, exportar           # noqa: E402
from nucleo import borde as BO, contornos as C                    # noqa: E402

NOMBRE = "Torre_Tocador"
SALIDA = BOLA.SALIDA

# (centro x, centro y, semieje x, semieje y) antes de escalar a ANCHO.
LOBULOS = [(-46, 0, 40, 40),        # tubo de cepillos (redondo)
           (46, 0, 57, 54)]         # cuenco de algodón
FUSION = 14.0                       # más = cuello más suave
ANCHO = 190.0                       # largo de la planta sin las cañas
ALTO = 150.0                        # el tubo
BAJO = 76.0                         # el cuenco
CAIDA = 24.0                        # largo de la «S» del tubo al cuenco (mm)
GRUESO = 1.9                        # pared curva = la del cuerpo
TRASLAPE = 8.0                      # grados que la pared curva entra en la del tubo
CREMA = (226, 218, 200)             # color del render, como el concepto


def S(u):
    u = max(0.0, min(1.0, u))
    return 0.5 - 0.5 * math.cos(math.pi * u)


class Torre:
    def __init__(self, ancho=ANCHO, alto=ALTO, bajo=BAJO, fusion=FUSION, caida=CAIDA):
        self.alto, self.bajo, self.caida = alto, bajo, caida
        self.f = FO.planta(LOBULOS, fusion)
        pts = [self.f(i / 720) for i in range(720)]
        self.x0, self.x1 = min(q[0] for q in pts), max(q[0] for q in pts)
        self.y0, self.y1 = min(q[1] for q in pts), max(q[1] for q in pts)
        self.esc = ancho / (self.x1 - self.x0)
        self.fondo = (self.y1 - self.y0) * self.esc
        cx, cy, a, _ = LOBULOS[0]
        self.tubo = self.fin(cx, cy)
        self.radio = a * self.esc
        # Ángulos (desde el centro del tubo) donde la planta se despega del
        # círculo del tubo: ahí empieza el cuello y ahí va la pared curva.
        fuera = []
        for x, y in (self.fin(*q) for q in pts):
            d = math.hypot(x - self.tubo[0], y - self.tubo[1])
            if d > self.radio + 0.3:
                fuera.append(math.atan2(y - self.tubo[1], x - self.tubo[0]))
        self.th = max(abs(t) for t in fuera if abs(t) < math.pi / 2 + 0.6)
        self.xa = self.tubo[0] + self.radio * math.cos(self.th)
        C.CONTORNOS["torre_tocador"] = ("Torre tocador", lambda p: C._escalar(
            C._encajar(self.f), p["ancho"], p["fondo"]))
        BO.BORDES["torre_tocador"] = (
            "Torre tocador", lambda p, anillo, alto_: [self.labio(x, y) for x, y, *_ in anillo])
        self.p = disenos.normalizar(dict(
            disenos.POR_CLAVE["portacubiertos_oleaje_m"]["valores"],
            ancho=ancho, fondo=self.fondo, alto=alto, ranuras=1, filas=1,
            **BOLA.PIELES["japandi"]))

    def fin(self, x, y):
        return ((x - (self.x0 + self.x1) / 2) * self.esc,
                (y - (self.y0 + self.y1) / 2) * self.esc)

    def labio(self, x, y):
        return self.bajo + (self.alto - self.bajo) * (1 - S((x - self.xa) / self.caida))

    def pared_curva(self, ns=96):
        """Arco del tubo del lado del cuenco, del piso al labio del tubo. Entra
        TRASLAPE grados en la pared del cuerpo por cada punta."""
        cx, cy = self.tubo
        r0, r1 = self.radio - GRUESO, self.radio
        t0 = -self.th - math.radians(TRASLAPE)
        t1 = self.th + math.radians(TRASLAPE)
        m = M.Malla()
        anillos = []
        for i in range(ns + 1):
            t = t0 + (t1 - t0) * i / ns
            c, s = math.cos(t), math.sin(t)
            anillos.append([m.punto(cx + r * c, cy + r * s, z)
                            for r, z in ((r0, 0.0), (r1, 0.0), (r1, self.alto), (r0, self.alto))])
        for a, b in zip(anillos, anillos[1:]):
            for k in range(4):
                m.quad(a[k], b[k], b[(k + 1) % 4], a[(k + 1) % 4])
        a, b = anillos[0], anillos[-1]
        m.quad(a[0], a[1], a[2], a[3])
        m.quad(b[3], b[2], b[1], b[0])
        if m.volumen() < 0:
            m.t = [(p, r, q) for p, q, r in m.t]
        return m

    def armar(self):
        p = dict(self.p, contorno="torre_tocador", borde="torre_tocador",
                 borde_hondura=0.3, desvanece_al_labio=True)
        casco, d = cuerpo.construir(p)
        for aviso in d["avisos"]:
            print("  aviso:", aviso)
        return M.Malla().unir(casco).unir(self.pared_curva())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=str(SALIDA))
    ap.add_argument("--nombre", default=NOMBRE)
    ap.add_argument("--ancho", type=float, default=ANCHO)
    ap.add_argument("--alto", type=float, default=ALTO, help="alto del tubo")
    ap.add_argument("--bajo", type=float, default=BAJO, help="alto del cuenco")
    ap.add_argument("--fusion", type=float, default=FUSION)
    ap.add_argument("--caida", type=float, default=CAIDA)
    a = ap.parse_args()

    t = Torre(a.ancho, a.alto, a.bajo, a.fusion, a.caida)
    pieza = t.armar()
    (x0, y0, z0), (x1, y1, z1) = pieza.caja()
    carpeta = Path(a.salida).expanduser()
    carpeta.mkdir(parents=True, exist_ok=True)
    base = carpeta / a.nombre
    print("  %.1f × %.1f × %.1f mm; tubo Ø %.0f por fuera; cuello en %.0f°; malla %.0f cm³"
          % (x1 - x0, y1 - y0, z1 - z0, 2 * t.radio, math.degrees(t.th),
             pieza.volumen() / 1000))
    cols = [CREMA] * len(pieza.t)
    img = render.render(pieza.v, pieza.t, tam=760, suavizado=2, colores=cols,
                        direccion=render.vector_vista(-18, 14), crudo=True)
    render.escribir_png(str(base) + ".png", 760, 760, img)
    exportar.guardar_stl([("pieza", pieza, 0, 0)], base.with_suffix(".stl"), a.nombre)
    print(str(base) + ".png")
    print(base.with_suffix(".stl"))


if __name__ == "__main__":
    main()
