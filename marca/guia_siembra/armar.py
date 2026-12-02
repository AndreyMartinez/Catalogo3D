"""Guía de siembra «Siembra vida» — diseño Raíz (2026-12-01).

Tarjeta de 107.5 × 140 mm que va en la caja con el humus y la semilla:
sello arriba, tres pasos colgando de una raíz (humus, semilla, riego) y
«¡Creaste vida!» al pie. Sin el paso de hojitas secas.

Usa ReportLab (no es parte del motor de generadores) y las fuentes del Mac
(Baskerville + Avenir Next). Los dibujos de línea viven en `dibujos/`
(sacados de la guía anterior). La salida no se versiona: va a
~/Desktop/SAVIA RAIZ/presentación/.

    python3 marca/guia_siembra/armar.py

Saca la tarjeta suelta, la hoja de 2 por hoja (140 × 215 mm, tarjetas
giradas con línea de corte al centro) y un PNG de vista de la hoja.
"""
import subprocess
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

AQUI = Path(__file__).resolve().parent
DIBUJOS = AQUI / "dibujos"
SALIDA = Path.home() / "Desktop/SAVIA RAIZ/presentación"
NOMBRE = "Savia_Raiz_Guia_Siembra"

CREMA, CARBON, ROSA = HexColor("#F1EDE2"), HexColor("#1D1913"), HexColor("#C97380")
W, H = 107.5 * mm, 140 * mm          # tarjeta
HW, HH = 140 * mm, 215 * mm          # hoja de 2
MARGEN_HOJA = 3 * mm                 # aire alrededor de cada tarjeta en la hoja

_B = "/System/Library/Fonts/Supplemental/Baskerville.ttc"
_A = "/System/Library/Fonts/Avenir Next.ttc"
for nombre, f, i in [("BaskI", _B, 2), ("Av", _A, 7), ("AvM", _A, 5), ("AvD", _A, 2)]:
    pdfmetrics.registerFont(TTFont(nombre, f, subfontIndex=i))

PASOS = [
    ("humus", "AÑADE HUMUS", ["Llena la maceta con", "el humus, sin apretar."]),
    ("semilla", "TOMA LA SEMILLA", ["Entiérrala a un dedo", "de hondo y cúbrela."]),
    ("riego", "RIEGA Y CUIDA", ["Riego suave, luz", "y paciencia."]),
]


def pon(c, nombre, cx, cy, w, h):
    """Dibujo centrado en (cx, cy) dentro de una caja w × h, sin deformar."""
    r = ImageReader(str(DIBUJOS / f"{nombre}.png"))
    iw, ih = r.getSize()
    s = min(w / iw, h / ih)
    c.drawImage(r, cx - iw * s / 2, cy - ih * s / 2, iw * s, ih * s, mask="auto")


def espaciado(c, txt, x, y, font, size, cs, color, align="c"):
    """Mayúsculas con espacio entre letras (sin dejar el espaciado puesto)."""
    c.saveState()
    w = pdfmetrics.stringWidth(txt, font, size) + cs * (len(txt) - 1)
    x0 = {"c": x - w / 2, "l": x, "r": x - w}[align]
    c.setFillColor(color)
    t = c.beginText(x0, y)
    t.setFont(font, size)
    t.setCharSpace(cs)
    t.textOut(txt)
    c.drawText(t)
    c.restoreState()


def renglones(c, lineas, x, y, font, size, color, align="c"):
    c.setFillColor(color)
    c.setFont(font, size)
    dibuja = {"c": c.drawCentredString, "l": c.drawString}[align]
    for i, l in enumerate(lineas):
        dibuja(x, y - i * size * 1.35, l)


def numero(c, n, x, y, r=3 * mm):
    c.setFillColor(ROSA)
    c.circle(x, y, r, stroke=0, fill=1)
    c.setFillColor(CREMA)
    c.setFont("AvD", r / mm * 2.6)
    c.drawCentredString(x, y - r * 0.36, str(n))


def tarjeta(c):
    """Dibuja la tarjeta con origen abajo a la izquierda."""
    c.saveState()
    p = c.beginPath()
    p.roundRect(0, 0, W, H, 4 * mm)
    c.setFillColor(CREMA)
    c.drawPath(p, stroke=0, fill=1)
    c.clipPath(p, stroke=0, fill=0)

    pon(c, "logo", W / 2, H - 21 * mm, 28 * mm, 28 * mm)
    espaciado(c, "UN REGALO PARA TI", W / 2, H - 41 * mm, "AvM", 6.3, 2.2, ROSA)
    c.setFillColor(CARBON)
    c.setFont("BaskI", 31)
    c.drawCentredString(W / 2, H - 52.5 * mm, "Siembra vida")
    renglones(c, ["Humus de lombriz y una semilla para crear",
                  "vida con tus manos y aprender a esperar."],
              W / 2, H - 59 * mm, "Av", 7.4, CARBON)

    # la raíz: línea con un nodo por paso y raicillas al final
    xr = 43 * mm
    ys = [H - 73 * mm, H - 91.5 * mm, H - 110 * mm]
    fin = ys[-1] - 4 * mm
    c.setStrokeColor(CARBON)
    c.setLineWidth(0.6)
    c.line(xr, ys[0] + 7 * mm, xr, fin)
    p = c.beginPath()
    p.moveTo(xr, fin)
    p.curveTo(xr, fin - 2 * mm, xr - 3 * mm, fin - 2.5 * mm, xr - 5 * mm, fin - 4 * mm)
    p.moveTo(xr, fin)
    p.curveTo(xr, fin - 2.5 * mm, xr + 2.5 * mm, fin - 3 * mm, xr + 4 * mm, fin - 4.5 * mm)
    c.drawPath(p, stroke=1, fill=0)

    for k, ((dibujo, titulo, cuerpo), y) in enumerate(zip(PASOS, ys), 1):
        pon(c, dibujo, 23 * mm, y, 24 * mm, 17 * mm)
        numero(c, k, xr, y)
        espaciado(c, titulo, xr + 6 * mm, y + 2.2 * mm, "AvD", 7.2, 1.5, CARBON, "l")
        renglones(c, cuerpo, xr + 6 * mm, y - 2.2 * mm, "Av", 7.8, CARBON, "l")

    c.setFillColor(CARBON)
    c.setFont("BaskI", 16)
    c.drawCentredString(W / 2, 14.5 * mm, "¡Creaste vida!")
    renglones(c, ["Cada brote llega a su tiempo."], W / 2, 10 * mm, "Av", 7, CARBON)
    espaciado(c, "HECHO CON CARIÑO  ·  SAVIA RAÍZ", W / 2, 5.5 * mm, "AvM", 5.2, 1.6, ROSA)
    c.restoreState()

    # línea de corte
    c.setStrokeColor(CARBON)
    c.setLineWidth(0.4)
    c.roundRect(0.2, 0.2, W - 0.4, H - 0.4, 4 * mm, stroke=1, fill=0)


def suelta(ruta):
    c = canvas.Canvas(str(ruta), pagesize=(W, H))
    tarjeta(c)
    c.showPage()
    c.save()


def hoja_x2(ruta):
    """Dos tarjetas giradas 90° (el título mira a la izquierda), como la guía anterior."""
    c = canvas.Canvas(str(ruta), pagesize=(HW, HH))
    mitad = HH / 2
    s = min((HW - 2 * MARGEN_HOJA) / H, (mitad - 2 * MARGEN_HOJA) / W)
    for cy in (mitad / 2, mitad + mitad / 2):
        c.saveState()
        c.translate(HW / 2, cy)
        c.rotate(90)
        c.scale(s, s)
        c.translate(-W / 2, -H / 2)
        tarjeta(c)
        c.restoreState()
    c.setStrokeColor(CARBON)
    c.setLineWidth(0.4)
    c.setDash(3, 3)
    c.line(0, mitad, HW, mitad)
    c.showPage()
    c.save()
    return s


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    uno = SALIDA / f"{NOMBRE}_107x140_raiz.pdf"
    dos = SALIDA / f"{NOMBRE}_x2_140x215_raiz.pdf"
    suelta(uno)
    s = hoja_x2(dos)
    vista = SALIDA / f"{NOMBRE}_x2_raiz_vista"
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", str(dos), str(vista)], check=True)
    print(uno)
    print(f"{dos}  (tarjetas al {s:.1%}: {W * s / mm:.1f} × {H * s / mm:.1f} mm)")
    print(f"{vista}.png")
