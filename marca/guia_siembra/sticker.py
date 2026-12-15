"""Sticker «Cómo sembrar» con los datos de contacto de Savia Raíz (2026-12-14).

Sticker de 65 × 90 mm con el sello, los tres pasos de la guía de siembra
(humus, semilla, riego) y al pie el Instagram y el WhatsApp. Reutiliza los
dibujos y las fuentes de `armar.py`.

El WhatsApp NO se escribe en el repo (es público): sale de `--wa` o de
`~/.catalogo3d/contacto_temporal.json` (clave «whatsapp»). El de hoy es
temporal, solo para imprimir 15; no es el oficial.

    python3 marca/guia_siembra/sticker.py              # usa el JSON local
    python3 marca/guia_siembra/sticker.py --wa "+57 ..."

Saca el sticker suelto y la hoja de 140 × 215 mm dividida en 2 (un sticker
por mitad, girado, con línea de corte punteada). La salida va a ~/Desktop/SAVIA RAIZ/presentación/.
"""
import argparse
import json
import subprocess
from pathlib import Path

from reportlab.pdfgen import canvas

from armar import (CARBON, CREMA, ROSA, SALIDA, espaciado, mm, pon, renglones,
                   numero)

W, H = 65 * mm, 90 * mm
HW, HH = 140 * mm, 215 * mm          # hoja de 2 (la misma de la guía)
MARGEN = 3 * mm
INSTAGRAM = "@somossaviaraiz"
NOMBRE = "Savia_Raiz_Sticker_Siembra"

PASOS = [
    ("humus", "HUMUS", "Llena la maceta, sin apretar."),
    ("semilla", "SEMILLA", "A un dedo de hondo; cúbrela."),
    ("riego", "RIEGA", "Suave, con luz y paciencia."),
]


def wa_local():
    f = Path.home() / ".catalogo3d/contacto_temporal.json"
    return json.loads(f.read_text())["whatsapp"] if f.exists() else None


def sticker(c, wa):
    c.saveState()
    p = c.beginPath()
    p.roundRect(0, 0, W, H, 4 * mm)
    c.setFillColor(CREMA)
    c.drawPath(p, stroke=0, fill=1)
    c.clipPath(p, stroke=0, fill=0)

    pon(c, "logo", W / 2, H - 11.5 * mm, 17 * mm, 17 * mm)
    c.setFillColor(CARBON)
    c.setFont("BaskI", 21)
    c.drawCentredString(W / 2, H - 27 * mm, "Cómo sembrar")
    espaciado(c, "TRES PASOS, UNA VIDA NUEVA", W / 2, H - 31.5 * mm, "AvM", 4.4, 1.2, ROSA)

    xr = 12 * mm
    ys = [H - 39.5 * mm, H - 50 * mm, H - 60.5 * mm]
    c.setStrokeColor(CARBON)
    c.setLineWidth(0.5)
    c.line(xr, ys[0] + 4 * mm, xr, ys[-1] - 4 * mm)
    for k, ((dib, tit, cuerpo), y) in enumerate(zip(PASOS, ys), 1):
        numero(c, k, xr, y, r=2.4 * mm)
        pon(c, dib, xr + 10 * mm, y, 12 * mm, 9 * mm)
        espaciado(c, tit, xr + 18 * mm, y + 1.6 * mm, "AvD", 6, 1.2, CARBON, "l")
        renglones(c, [cuerpo], xr + 18 * mm, y - 2 * mm, "Av", 5.2, CARBON, "l")

    c.setFillColor(CARBON)
    c.setFont("BaskI", 10.5)
    c.drawCentredString(W / 2, 19 * mm, "¡Creaste vida!")
    c.setStrokeColor(ROSA)
    c.setLineWidth(0.4)
    c.line(W / 2 - 9 * mm, 16.2 * mm, W / 2 + 9 * mm, 16.2 * mm)
    c.setFont("AvD", 6.6)
    c.setFillColor(CARBON)
    c.drawCentredString(W / 2, 11.6 * mm, f"Instagram  {INSTAGRAM}")
    if wa:
        c.drawCentredString(W / 2, 7 * mm, f"WhatsApp  {wa}")
    c.restoreState()

    c.setStrokeColor(CARBON)
    c.setLineWidth(0.3)
    c.roundRect(0.15, 0.15, W - 0.3, H - 0.3, 4 * mm, stroke=1, fill=0)


def hoja_x2(ruta, wa):
    """Hoja de 140 × 215 mm dividida en 2: un sticker por mitad, girado 90°
    (como la guía de siembra), con línea de corte punteada al centro."""
    c = canvas.Canvas(str(ruta), pagesize=(HW, HH))
    mitad = HH / 2
    s = min((HW - 2 * MARGEN) / H, (mitad - 2 * MARGEN) / W)
    for cy in (mitad / 2, mitad + mitad / 2):
        c.saveState()
        c.translate(HW / 2, cy)
        c.rotate(90)
        c.scale(s, s)
        c.translate(-W / 2, -H / 2)
        sticker(c, wa)
        c.restoreState()
    c.setStrokeColor(CARBON)
    c.setLineWidth(0.4)
    c.setDash(3, 3)
    c.line(0, mitad, HW, mitad)
    c.showPage()
    c.save()
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--wa", default=wa_local(), help="WhatsApp a imprimir")
    a = ap.parse_args()
    if not a.wa:
        raise SystemExit("Falta el WhatsApp: --wa o ~/.catalogo3d/contacto_temporal.json")
    SALIDA.mkdir(parents=True, exist_ok=True)
    uno = SALIDA / f"{NOMBRE}_65x90.pdf"
    c = canvas.Canvas(str(uno), pagesize=(W, H))
    sticker(c, a.wa)
    c.showPage()
    c.save()
    h = SALIDA / f"{NOMBRE}_x2_140x215.pdf"
    esc = hoja_x2(h, a.wa)
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", str(h),
                    str(SALIDA / f"{NOMBRE}_x2_vista")], check=True)
    print(uno)
    print(f"{h}  (sticker al {esc:.0%}: {W * esc / mm:.1f} × {H * esc / mm:.1f} mm)")
