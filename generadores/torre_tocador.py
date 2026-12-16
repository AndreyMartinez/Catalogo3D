#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Torre de tocador en dos alturas: un tubo alto para cepillos fundido con una
tacita baja para algodón, en una sola pieza con estría vertical fina.

Concepto de Gemini v1 (`.claude/productos/conceptos/bano-torre-dos-alturas/`).
Dos cascarones que el laminador une:

- **Tubo**: cilindro estriado con la base apenas redondeada y la boca lisa y
  redonda. Sus estrías se ven también desde dentro de la tacita.
- **Tacita**: planta fundida con el tubo (el cuello), panza que se cierra
  abajo como taza (fondo plano, ≤ 35° de voladizo). Su borde sube al tubo en
  una curva cóncava (el codo del concepto); alrededor del tubo su pared queda
  escondida dentro de la del tubo.

Estrías: cosenos limpios de paso fijo, que se desvanecen antes de la boca y
del piso para que los bordes queden lisos.

Solo biblioteca estándar. Uso:
    python3 generadores/torre_tocador.py [--alto 150] [--bajo 72] [--codo 24]
"""

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nucleo import malla as M, render, exportar                   # noqa: E402

NOMBRE = "Torre_Tocador"
SALIDA = Path.home() / "Desktop" / "own design 3d" / "Pruebas de productos"
AJUSTES = Path.home() / "Desktop" / "own design 3d" / "Portacontroles_Japandi.3mf"  # P2S, PLA Basic
# Sobre el perfil de la casa (Arachne, línea 0.62): paredes de 2–2.2 mm salen
# macizas con 2 vueltas por lado; el piso de 2 mm (8 capas de 0.24) macizo.
LAMINADO = {"wall_loops": "2", "sparse_infill_density": "10%", "enable_support": "0",
            "top_shell_layers": "4", "bottom_shell_layers": "9", "seam_position": "back",
            "resolution": "0.05"}

R_TUBO = 43.0          # radio del tubo por fuera (sin estría)
R_TAZA = 52.0          # radio de la tacita arriba
SEP = 74.0             # entre centros
ALTO = 150.0           # tubo
BAJO = 72.0            # tacita
CODO = 26.0            # largo de la curva donde la tacita sube al tubo (sobre la pared)
CODO_ALTO = 0.7        # su alto, como fracción del largo (18 mm)
PANZA = 12.0           # cuánto se cierra la tacita abajo (radio)
PANZA_ALTO = 0.6       # fracción del alto de la tacita donde empieza a cerrarse
PIE_TUBO = (3.0, 14.0) # el tubo también se redondea abajo: (cuánto, en qué alto)
FUSION = 4.0           # suavidad del cuello (más = la tacita abraza el tubo)
PARED_TUBO = 2.0       # 2.2 → 2.0 (16-dic): −23 g y −16 min, se sigue sintiendo maciza
PARED_TAZA = 1.8
ESCONDIDA = (0.6, 0.9) # pared de la tacita dentro del tubo: (hundida, grosor)
PISO = 2.0
DRENAJE = 5.0          # orificios del piso del tubo (diámetro)
DRENAJE_ANILLO = (6, 15.0)  # uno al centro y n en un anillo de ese radio
PASO = 3.6             # estría
ALTURA_ESTRIA = 0.45   # amplitud (cresta a valle = 0.9 mm)
LISO_BOCA = 5.0        # banda lisa bajo la boca
LISO_PIE = 3.0
SUB = 6                # columnas por estría
CREMA = (226, 218, 200)


def S(u):
    u = max(0.0, min(1.0, u))
    return 0.5 - 0.5 * math.cos(math.pi * u)


def cos_filas(n, a, b):
    """n+1 alturas de a a b, apretadas en las dos puntas."""
    return [a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * i / n)) for i in range(n + 1)]


class Torre:
    def __init__(self, alto=ALTO, bajo=BAJO, codo=CODO, r_tubo=R_TUBO, r_taza=R_TAZA,
                 sep=SEP, panza=PANZA):
        self.alto, self.bajo, self.codo = alto, bajo, codo
        self.rt, self.rb, self.panza = r_tubo, r_taza, panza
        self.c1 = (-sep / 2, 0.0)
        self.c2 = (sep / 2, 0.0)

    # --- radios por altura -------------------------------------------------
    def r_tubo(self, z):
        d, h = PIE_TUBO
        u = max(0.0, 1 - z / h)
        return self.rt - d * u * u

    def r_taza(self, z):
        h = self.bajo * PANZA_ALTO
        u = max(0.0, 1 - min(z, self.bajo) / h)
        return self.rb - self.panza * u * u

    # --- campos (negativo = dentro) ----------------------------------------
    def campo_tubo(self, x, y, z):
        return math.hypot(x - self.c1[0], y - self.c1[1]) - self.r_tubo(z)

    def campo_taza(self, x, y, z):
        d1 = math.hypot(x - self.c1[0], y - self.c1[1]) - (self.r_tubo(z) - ESCONDIDA[0])
        d2 = math.hypot(x - self.c2[0], y - self.c2[1]) - self.r_taza(z)
        k = FUSION
        h = max(0.0, min(1.0, 0.5 + 0.5 * (d2 - d1) / k))
        return d2 * (1 - h) + d1 * h - k * h * (1 - h)

    # --- cascarón genérico -------------------------------------------------
    @staticmethod
    def rayo(campo, o, t, z, nivel=0.0, hi=160.0):
        c, s = math.cos(t), math.sin(t)
        lo = 0.0
        for _ in range(34):
            mid = (lo + hi) / 2
            if campo(o[0] + mid * c, o[1] + mid * s, z) < nivel:
                lo = mid
            else:
                hi = mid
        return o[0] + lo * c, o[1] + lo * s

    @staticmethod
    def normal(campo, x, y, z, h=0.05):
        gx = campo(x + h, y, z) - campo(x - h, y, z)
        gy = campo(x, y + h, z) - campo(x, y - h, z)
        n = math.hypot(gx, gy) or 1.0
        return gx / n, gy / n

    def angulos(self, campo, o, zref, n_estrias=None):
        """Ángulos desde `o` repartidos parejo por longitud de contorno a zref."""
        nd = 3600
        pts = [self.rayo(campo, o, 2 * math.pi * i / nd, zref) for i in range(nd)]
        acum = [0.0]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            acum.append(acum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        largo = acum[-1]
        n = n_estrias or max(12, round(largo / PASO))
        total, out, j = n * SUB, [], 0
        for k in range(total):
            s = largo * k / total
            while acum[j + 1] < s:
                j += 1
            f = (s - acum[j]) / ((acum[j + 1] - acum[j]) or 1.0)
            out.append(2 * math.pi * (j + f) / nd)
        return out, pts, largo

    def cascaron(self, campo, o, angulos, labios, paredes, amp_col, n_ext=64, n_int=44, n_arco=8,
                 huecos=None):
        """Pared con piso: columnas en `angulos` desde `o`, cada una con su
        labio, su grosor y su factor de estría. Devuelve una malla cerrada.
        Con `huecos` (polígonos), el piso es una placa perforada aparte que
        entra en la pared; la pared baja entonces hasta z = 0 por los dos lados."""
        m = M.Malla()
        cols = []
        for j, (t, L, w, ac) in enumerate(zip(angulos, labios, paredes, amp_col)):
            fase = math.cos(2 * math.pi * (j % SUB) / SUB)
            rho = w / 2
            tope = L - rho
            col = []
            for z in cos_filas(n_ext, 0.0, tope):                    # cara de afuera
                x, y = self.rayo(campo, o, t, z)
                nx, ny = self.normal(campo, x, y, z)
                a = ac * ALTURA_ESTRIA * fase * S(z / LISO_PIE) * S((tope - z) / LISO_BOCA)
                col.append((x + nx * a, y + ny * a, z))
            xo, yo = self.rayo(campo, o, t, tope)
            xi, yi = self.rayo(campo, o, t, tope, nivel=-w)
            mx, my = (xo + xi) / 2, (yo + yi) / 2
            ux, uy = (xo - mx) / rho, (yo - my) / rho
            for i in range(1, n_arco):                                 # boca redonda
                f = math.pi * i / n_arco
                col.append((mx + rho * math.cos(f) * ux, my + rho * math.cos(f) * uy,
                            tope + rho * math.sin(f)))
            for z in cos_filas(n_int, tope, PISO if huecos is None else 0.0):  # cara de adentro
                x, y = self.rayo(campo, o, t, z, nivel=-w)
                col.append((x, y, z))
            cols.append([m.punto(*q) for q in col])
        n = len(cols)
        cierre = 0 if huecos is None else 1      # sin piso, la columna se cierra abajo
        for j in range(n):
            a, b = cols[j], cols[(j + 1) % n]
            for k in range(len(a) - 1 + cierre):
                k1 = (k + 1) % len(a)
                m.quad(a[k], b[k], b[k1], a[k1])
        if huecos is not None:
            if m.volumen() < 0:
                m.t = [(p, r, q) for p, q, r in m.t]
            z = PISO / 2
            borde = []
            for j in range(0, n, SUB):
                t, w = angulos[j], paredes[j]
                xo, yo = self.rayo(campo, o, t, z)
                xi, yi = self.rayo(campo, o, t, z, nivel=-w)
                borde.append(((xo + xi) / 2, (yo + yi) / 2))
            placa = M.placa(M.orientar(borde), huecos, 0.0, PISO)
            if placa is None:
                sys.exit("no se pudo perforar el piso")
            return m.unir(placa)
        abajo = m.punto(o[0], o[1], 0.0)
        piso = m.punto(o[0], o[1], PISO)
        for j in range(n):
            a, b = cols[j], cols[(j + 1) % n]
            m.cara(abajo, b[0], a[0])
            m.cara(piso, a[-1], b[-1])
        if m.volumen() < 0:
            m.t = [(p, r, q) for p, q, r in m.t]
        return m

    # --- piezas --------------------------------------------------------------
    def drenaje(self):
        if DRENAJE <= 0:
            return None
        n, r = DRENAJE_ANILLO
        centros = [self.c1] + [(self.c1[0] + r * math.cos(2 * math.pi * (i + 0.5) / n),
                                self.c1[1] + r * math.sin(2 * math.pi * (i + 0.5) / n))
                               for i in range(n)]
        return [M.circulo_puntos(x, y, DRENAJE / 2, 12) for x, y in centros]

    def tubo(self):
        n = round(2 * math.pi * self.rt / PASO)
        ang = [2 * math.pi * k / (n * SUB) for k in range(n * SUB)]
        cols = len(ang)
        return self.cascaron(self.campo_tubo, self.c1, ang, [self.alto] * cols,
                             [PARED_TUBO] * cols, [1.0] * cols, huecos=self.drenaje())

    def labio_taza(self, s):
        """Alto del borde de la tacita a `s` mm (sobre la pared) del punto
        donde sale del tubo: cuarto de elipse cóncavo, vertical contra el
        tubo y horizontal al llegar al borde de la tacita."""
        rh, rv = self.codo, self.codo * CODO_ALTO
        if s is None:
            return self.bajo + rv                       # escondida en el tubo, sin escalón
        if s < rh:
            u = 1 - s / rh
            return self.bajo + rv * (1 - math.sqrt(max(0.0, 1 - u * u)))
        return self.bajo

    def taza(self):
        o = (self.c1[0] + self.rt - 6.0, 0.0)          # dentro de la lente de los dos
        zref = self.bajo * 0.8
        ang, _, largo = self.angulos(self.campo_taza, o, zref)
        es = []
        for t in ang:
            x, y = self.rayo(self.campo_taza, o, t, zref)
            # e = 0 cuando la cara de la tacita queda a ras del valle de la estría
            es.append(math.hypot(x - self.c1[0], y - self.c1[1]) - self.r_tubo(zref) + 0.45)
        n, paso = len(ang), largo / len(ang)
        dentro = [e < 0 for e in es]
        salidas = [j for j in range(n) if dentro[j - 1] != dentro[j]]
        labios, paredes, amps = [], [], []
        for j, e in enumerate(es):
            if dentro[j]:
                s = None
            else:
                s = min(min((j - k) % n, (k - j) % n) for k in salidas) * paso
            labios.append(self.labio_taza(s))
            vis = S((e + 0.45) / 1.5)                   # 0 escondida → 1 a la vista
            paredes.append(ESCONDIDA[1] + (PARED_TAZA - ESCONDIDA[1]) * vis)
            amps.append(vis)
        self.largo_taza = largo
        return self.cascaron(self.campo_taza, o, ang, labios, paredes, amps, huecos=self.drenaje())

    def armar(self):
        return M.Malla().unir(self.tubo()).unir(self.taza())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=str(SALIDA))
    ap.add_argument("--nombre", default=NOMBRE)
    ap.add_argument("--alto", type=float, default=ALTO, help="alto del tubo")
    ap.add_argument("--bajo", type=float, default=BAJO, help="alto de la tacita")
    ap.add_argument("--codo", type=float, default=CODO, help="radio de la curva tubo-tacita")
    ap.add_argument("--r-tubo", type=float, default=R_TUBO)
    ap.add_argument("--r-taza", type=float, default=R_TAZA)
    ap.add_argument("--sep", type=float, default=SEP)
    ap.add_argument("--panza", type=float, default=PANZA)
    ap.add_argument("--pared-tubo", type=float, default=PARED_TUBO)
    ap.add_argument("--pared-taza", type=float, default=PARED_TAZA)
    ap.add_argument("--3mf", dest="tresmf", action="store_true",
                    help="también el .3mf centrado en la placa con el perfil de la casa")
    a = ap.parse_args()
    globals().update(PARED_TUBO=a.pared_tubo, PARED_TAZA=a.pared_taza)

    t = Torre(a.alto, a.bajo, a.codo, a.r_tubo, a.r_taza, a.sep, a.panza)
    pieza = t.armar()
    (x0, y0, z0), (x1, y1, z1) = pieza.caja()
    carpeta = Path(a.salida).expanduser()
    carpeta.mkdir(parents=True, exist_ok=True)
    base = carpeta / a.nombre
    print("  %.1f × %.1f × %.1f mm; tubo Ø %.0f, tacita Ø %.0f arriba y %.0f abajo; malla %.0f cm³"
          % (x1 - x0, y1 - y0, z1 - z0, 2 * t.rt, 2 * t.rb, 2 * (t.rb - t.panza),
             pieza.volumen() / 1000))
    img = render.render(pieza.v, pieza.t, tam=760, suavizado=2, colores=[CREMA] * len(pieza.t),
                        direccion=render.vector_vista(-18, 14), crudo=True)
    render.escribir_png(str(base) + ".png", 760, 760, img)
    exportar.guardar_stl([("pieza", pieza, 0, 0)], base.with_suffix(".stl"), a.nombre)
    print(str(base) + ".png")
    print(base.with_suffix(".stl"))
    if a.tresmf:
        import estante_tazas
        if not AJUSTES.exists():
            sys.exit("falta el perfil de la casa: %s" % AJUSTES)
        estante_tazas.AJUSTES = AJUSTES
        ruta = base.with_suffix(".3mf")
        dx, dy = 128.0 - (x0 + x1) / 2, 128.0 - (y0 + y1) / 2
        png = render.render(pieza.v, pieza.t, tam=320, suavizado=1,
                            direccion=render.vector_vista(-18, 14))
        params = {"diseno": "torre_tocador", "alto": a.alto, "bajo": a.bajo, "codo": a.codo,
                  "r_tubo": a.r_tubo, "r_taza": a.r_taza, "sep": a.sep, "panza": a.panza,
                  "pared_tubo": a.pared_tubo, "pared_taza": a.pared_taza}
        exportar.guardar_3mf([("torre", pieza, dx, dy)], ruta, a.nombre, miniatura=png,
                             parametros=params,
                             notas="Torre de tocador: tubo para cepillos y tacita para algodón")
        estante_tazas.aplicar_perfil(ruta, LAMINADO)
        print(ruta)


if __name__ == "__main__":
    main()
