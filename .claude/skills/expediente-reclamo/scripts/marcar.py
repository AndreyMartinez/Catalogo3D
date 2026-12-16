# -*- coding: utf-8 -*-
"""Resalta frases clave en las capturas reales (amarillo + barra roja al margen) y oculta datos de terceros.

python3 marcar.py caso.json
caso.json:
  "capturas": carpeta con mensajes/ y extra/ (de ahí lee) -> escribe marcadas/
  "marcas":  {"archivo.png": ["frase", {"t": "$ 67.60", "x0": 785, "x1": -12}, ...]}
             la frase se busca dentro de cada renglón del OCR, sin acentos ni mayúsculas; un "$" ignora espacios.
             x0/x1 fijan el ancho del resaltado (x1 negativo = desde el borde derecho).
  "ocultar": {"archivo.png": [[x0, y0, x1, y1, "Datos del comprador ocultos (privacidad)"], ...]}
  "recortar": {"archivo.png": [x0, y0, x1, y1]}   (antes del OCR; guarda el original en originales/ y recorta desde ahí)
Corre el OCR de macOS (ocr.sh) sobre lo que falte en capturas/ocr.json e imprime las frases no encontradas.
"""
import os, sys, json, unicodedata, subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFont

AMARILLO = (255, 226, 110); ROJO = (178, 34, 34)
def norm(s):
    s = s.translate(str.maketrans("уоаесрхі", "yoaecpxi"))  # el OCR a veces lee letras cirílicas iguales a las latinas
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn").replace("  ", " ")

def main(ruta):
    C = json.load(open(ruta)); D = os.path.expanduser(C["capturas"])
    out = os.path.join(D, "marcadas"); os.makedirs(out, exist_ok=True)
    orig = os.path.join(D, "originales"); os.makedirs(orig, exist_ok=True)
    for n, box in C.get("recortar", {}).items():   # siempre desde el original, para poder correrlo varias veces
        r, o = os.path.join(D, "extra", n), os.path.join(orig, n)
        if not os.path.exists(o): os.replace(r, o)
        Image.open(o).crop(tuple(box)).save(r)
    origen = {}
    for sub in ("mensajes", "extra"):
        for n in sorted(os.listdir(os.path.join(D, sub))) if os.path.isdir(os.path.join(D, sub)) else []:
            if n.endswith(".png"): origen[n] = os.path.join(D, sub, n)
    jo = os.path.join(D, "ocr.json"); OCR = json.load(open(jo)) if os.path.exists(jo) else {}
    falta = [r for n, r in origen.items() if n not in OCR or n in C.get("recortar", {})]
    if falta:
        tmp = jo + ".nuevo"
        subprocess.run([os.path.join(os.path.dirname(os.path.abspath(__file__)), "ocr.sh"), tmp] + falta, check=True)
        OCR.update(json.load(open(tmp))); os.remove(tmp); json.dump(OCR, open(jo, "w"))
    F = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 17)
    faltan = []
    for n, r in origen.items():
        im = Image.open(r).convert("RGB"); d = ImageDraw.Draw(im)
        for fr in C.get("marcas", {}).get(n, []):
            f = fr if isinstance(fr, dict) else {"t": fr}; hit = False
            for t, x, y, w, h in OCR.get(n, []):
                a, b = norm(f["t"]), norm(t)
                if a in b or ("$" in a and a.replace(" ", "") in b.replace(" ", "")):
                    x0, y0, x1, y1 = int(x) - 4, int(y) - 3, int(x + w) + 4, int(y + h) + 3
                    if "x0" in f: x0 = f["x0"]
                    if "x1" in f: x1 = f["x1"] if f["x1"] > 0 else im.width + f["x1"]
                    reg = im.crop((x0, y0, x1, y1))
                    im.paste(ImageChops.multiply(reg, Image.new("RGB", reg.size, AMARILLO)), (x0, y0))
                    d.rectangle([max(0, x0 - 9), y0, max(0, x0 - 5), y1], fill=ROJO); hit = True
            if not hit: faltan.append((n, f["t"]))
        for x0, y0, x1, y1, txt in C.get("ocultar", {}).get(n, []):
            d.rectangle([x0, y0, x1, y1], fill=(236, 236, 236))
            d.text((x0 + 12, (y0 + y1) / 2 - 9), txt, fill=(110, 110, 110), font=F)
        im.save(os.path.join(out, n))
    print("frases sin encontrar:", faltan)

if __name__ == "__main__":
    main(sys.argv[1])
