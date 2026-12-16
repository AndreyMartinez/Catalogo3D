# -*- coding: utf-8 -*-
"""Une capturas consecutivas de una página larga (zoom de Chrome por tramos) y la corta en un PNG por mensaje.

python3 tira.py caso.json
caso.json -> "capturas": carpeta base; "tiras": {"nombre": {"origen": carpeta, "tomas": [[sufijo_o_ruta, scrollY], ...]}}
Opcional: "escala" (px de imagen por px CSS; zoom de 812 px CSS -> 1120 px = 1120/812), "alto_css" (812), "recorte_x" [8, 1057].
Salida: capturas/tira-<nombre>.png, capturas/mensajes/<nombre>-NN.png y capturas/mensajes.json (alto y si el bloque es de la empresa).
"""
import os, sys, json
from PIL import Image
import numpy as np

def archivo(origen, s):
    if os.path.isabs(s) and os.path.exists(s): return s
    return next(os.path.join(origen, x) for x in os.listdir(origen) if x.endswith(s + ".png") or x == s)

def tira(tomas, origen, K, alto_css, crudas, nombre):
    tramos, cur = [], []
    for s, y in tomas:
        if cur and y > cur[-1][1] + alto_css: tramos.append(cur); cur = []
        cur.append((s, y))
    tramos.append(cur)
    partes = []
    for t in tramos:
        y0 = t[0][1]; ancho = Image.open(archivo(origen, t[0][0])).width
        c = Image.new("RGB", (ancho, round((t[-1][1] + alto_css - y0) * K)), "white")
        for s, y in t:
            im = Image.open(archivo(origen, s)).convert("RGB"); im.save(os.path.join(crudas, f"{nombre}-{y:05d}.png"))
            c.paste(im, (0, round((y - y0) * K)))
        partes.append(c)
    T = Image.new("RGB", (partes[0].width, sum(p.height for p in partes)), "white"); yy = 0
    for p in partes: T.paste(p, (0, yy)); yy += p.height
    return T

def cortes(T):
    """Separadores = renglones grises lisos de lado a lado (las líneas entre mensajes)."""
    a = np.asarray(T).astype(int); z = a[:, 30:T.width - 35, :]
    gris = (np.abs(z - z[:, :1, :]).max(axis=(1, 2)) < 6) & (z[:, 0, 0] > 200) & (z[:, 0, 0] < 245)
    seps = []
    for i in np.where(gris)[0]:
        if not seps or i > seps[-1] + 3: seps.append(i)
    out, prev = [], 0
    for s in seps + [T.height]:
        if s - prev > 40: out.append((prev, s))
        prev = s + 2
    return out

def main(ruta):
    C = json.load(open(ruta)); base = os.path.expanduser(C["capturas"])
    K = C.get("escala", 1120 / 812); alto = C.get("alto_css", 812); x0, x1 = C.get("recorte_x", [8, 1057])
    for d in ("crudas", "mensajes"): os.makedirs(os.path.join(base, d), exist_ok=True)
    res = {}
    for nombre, t in C["tiras"].items():
        T = tira(t["tomas"], os.path.expanduser(t["origen"]), K, alto, os.path.join(base, "crudas"), nombre)
        T.save(os.path.join(base, f"tira-{nombre}.png"))
        info = []
        for j, (y0, y1) in enumerate(cortes(T)):
            a = np.asarray(T.crop((x0, y0, x1, y1))).astype(int)
            blanca = a.min(axis=(1, 2)) > 248; keep, run = [], 0
            for i, b in enumerate(blanca):           # colapsa blancos largos
                run = run + 1 if b else 0
                if run <= 36: keep.append(i)
            c = Image.fromarray(a[keep].astype("uint8"))
            c.save(os.path.join(base, "mensajes", f"{nombre}-{j:02d}.png"))
            sub = a[:120, 25:70]; amar = ((sub[..., 0] > 200) & (sub[..., 1] > 180) & (sub[..., 2] < 120)).sum()
            info.append(dict(i=j, h=c.height, empresa=bool(amar > 30)))
        res[nombre] = info
        print(nombre, len(info), "bloques:", " ".join(("E" if x["empresa"] else "y") + str(x["h"]) for x in info))
    json.dump(res, open(os.path.join(base, "mensajes.json"), "w"), indent=1)

if __name__ == "__main__":
    main(sys.argv[1])
