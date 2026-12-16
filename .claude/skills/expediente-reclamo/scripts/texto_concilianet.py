# -*- coding: utf-8 -*-
"""Texto para pegar en Concilianet (PROFECO), sin los caracteres que no acepta: { } [ ] < > ^ ' ´ ° ¬ ¨ ~

python3 texto_concilianet.py caso.json
caso.json -> "concilianet": {"salida": ".../00-texto-para-concilianet.txt", "campos": [["TITULO", "texto", limite_o_null], ...]}
Cambia × por x, «» y “” por ", – — → por -, … por ..., quita apóstrofos; avisa si algo pasa del límite.
"""
import os, sys, json
PROHIBIDOS = set("{}[]<>^'´°¬¨~")
CAMBIOS = {"×": "x", "«": '"', "»": '"', "“": '"', "”": '"', "…": "...", "–": "-", "—": "-", "→": "-", "’": "", "‘": "", "´": "", "'": "", "°": " grados"}

def limpiar(t):
    for a, b in CAMBIOS.items(): t = t.replace(a, b)
    return t

def main(ruta):
    C = json.load(open(ruta))["concilianet"]; partes, malos = [], []
    for titulo, texto, lim in C["campos"]:
        t = limpiar(texto)
        malos += [(titulo, c) for c in t if c in PROHIBIDOS]
        extra = f" ({len(t)} caracteres" + (f", límite {lim}" if lim else "") + ")"
        if lim and len(t) > lim: extra += "  <- PASA DEL LÍMITE"
        partes.append(f"{titulo}{extra}\n{t}\n")
        print(f"{titulo}: {len(t)}" + (f"/{lim}" if lim else ""))
    s = os.path.expanduser(C["salida"]); os.makedirs(os.path.dirname(s), exist_ok=True)
    open(s, "w").write("\n".join(partes))
    print("prohibidos:", malos, "->", s)

if __name__ == "__main__":
    main(sys.argv[1])
