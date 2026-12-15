"""Carrusel de vida tranquila (no de producto): «Lo bueno crece despacio».
Reusa el estilo de armar.py: crema, Futura, Avenir, punto rosa y los iconos de
línea de las destacadas (brote, Arepo) como stickers.

    python3 marca/instagram/pausas.py   # → ~/Desktop/Logo Savia Raiz/Instagram/pausas/
"""
import sys
from pathlib import Path
from PIL import Image, ImageOps
import armar as A

SAL = Path(sys.argv[1]) if len(sys.argv) > 1 else A.SALIDA / "pausas"; SAL.mkdir(parents=True, exist_ok=True)
W, H = A.W, A.H

def sticker(nombre, alto):
    ic = A.icono(nombre, 700)
    caja = ImageOps.invert(ic.convert("L")).point(lambda v: 255 if v > 40 else 0).getbbox()
    ic = ic.crop(caja); k = alto / ic.height
    return ic.resize((int(ic.width * k), alto), Image.LANCZOS)

def portada():
    im, d = A.lienzo()
    s = sticker("consejos", 230); im.paste(s, ((W - s.width) // 2, 150))
    A.espaciado(d, (W / 2, 450), "UNA PAUSA", A.fuente("titulo", 34), A.ROSA, track=0.3)
    ft = A.fuente("titulo_bold", 92); y = 540
    for l in A.envolver("Lo bueno crece despacio", ft, W - 220):
        d.text((W / 2, y), l, font=ft, fill=A.CARBON, anchor="ma"); y += 112
    y += 40; d.ellipse((W/2-9, y, W/2+9, y+18), fill=A.ROSA); y += 70
    fs = A.fuente("texto", 40)
    for l in A.envolver("3 pausas pequeñas para tu tarde", fs, W - 260):
        d.text((W / 2, y), l, font=fs, fill=A.GRIS, anchor="ma"); y += 56
    ancho = A.espaciado(d, (W/2 - 40, H - 230), "DESLIZA", A.fuente("titulo", 28), A.CARBON, track=0.3)
    xf = W/2 - 40 + ancho/2 + 30; ym = H - 230 + 17
    d.line((xf, ym, xf+60, ym), fill=A.CARBON, width=3); d.line((xf+46, ym-12, xf+60, ym, xf+46, ym+12), fill=A.CARBON, width=3)
    A.pie(im, d); im.save(SAL / "01_portada.jpg", quality=95)

def cierre():
    im, d = A.lienzo()
    s = sticker("arepo", 300); im.paste(s, ((W - s.width) // 2, 230))
    fx = A.fuente("titulo_bold", 64); y = 620
    for l in A.envolver("Hoy no tienes que florecer. Solo echar raíz.", fx, W - 240):
        d.text((W / 2, y), l, font=fx, fill=A.CARBON, anchor="ma"); y += 82
    y += 50
    A.espaciado(d, (W / 2, y), "SEMBRAR CON AMOR · CRECER CON PACIENCIA", A.fuente("titulo", 24), A.ROSA, track=0.22)
    A.pie(im, d); im.save(SAL / "05_cierre.jpg", quality=95)

portada()
lam = [("Riega una planta sin prisa", "Mira cómo baja el agua y cómo se oscurece la tierra. Dos minutos, sin el celular en la mano."),
       ("Abre la ventana un rato", "Deja que entre el aire y la luz de la tarde. Escucha qué suena afuera."),
       ("Prepara algo caliente", "Un café, un té o un chocolate. Tómalo sentado, con las dos manos en la taza.")]
for i, (t, x) in enumerate(lam, 1):
    A.lamina_consejo(SAL / f"{i+1:02d}_pausa{i}.jpg", i, len(lam), t, x)
cierre()
print("ok")
