#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Arma el JSON del PDF de propuestas en el formato que Raphael aprobó
(corrida del 16-dic-2026): mensaje y KPIs arriba, barras con el puntaje de
cada propuesta, una ficha por propuesta con sus dos conceptos de Gemini y sus
líneas, y al final las acciones.

    python3 propuestas.py fichas.json cabecera.json --titulo "..." --fecha "16 dic 2026" \\
        --fuente "..." --salida .claude/mercado/visual/<fecha>-propuestas.json
    python3 .claude/skills/reporte-visual/scripts/reporte.py <salida>.json <salida>.pdf

fichas.json: lista de {slug, nombre, categoria, estado, palabra, puntaje, lineas: [[etiqueta, texto]]}.
cabecera.json: bloques de reporte-visual (mensaje, kpis, acciones); las acciones van al final.
Las imágenes salen de .claude/productos/conceptos/<slug>/<slug>-vN.* (las dos primeras).
"""
import argparse
import json
import os
import subprocess
from pathlib import Path


def productos():
    if os.environ.get("PRODUCTOS_DIR"):
        return Path(os.environ["PRODUCTOS_DIR"]).expanduser()
    comun = subprocess.run(["git", "rev-parse", "--git-common-dir"], capture_output=True,
                           text=True, check=True).stdout.strip()
    return Path(comun).resolve().parent / ".claude/productos"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fichas")
    ap.add_argument("cabecera")
    ap.add_argument("--titulo", required=True)
    ap.add_argument("--fecha", required=True)
    ap.add_argument("--fuente", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--destacar", type=int, default=2, help="cuántas barras van resaltadas")
    a = ap.parse_args()

    conc = productos() / "conceptos"
    items = []
    for p in json.loads(Path(a.fichas).read_text(encoding="utf-8")):
        items.append({
            "nombre": p["nombre"], "categoria": p["categoria"], "estado": p["estado"],
            "palabra": p["palabra"], "puntaje": f'{p["puntaje"]}/35',
            "imagenes": [str(i) for i in sorted((conc / p["slug"]).glob(f'{p["slug"]}-v*'))[:2]],
            "lineas": [[k, v] for k, v in p["lineas"]],
        })
    items.sort(key=lambda x: -int(x["puntaje"].split("/")[0]))

    cab = json.loads(Path(a.cabecera).read_text(encoding="utf-8"))
    datos = {
        "titulo": a.titulo, "fecha": a.fecha, "fuente": a.fuente,
        "bloques": [b for b in cab if b["tipo"] != "acciones"] + [
            {"tipo": "barras", "titulo": "¿Cuál conviene más? (puntaje de la rúbrica, de 35)",
             "unidad": "",
             "filas": [{"nombre": x["nombre"].split(" (")[0], "valor": int(x["puntaje"].split("/")[0]),
                        "nota": x["palabra"], "destacar": i < a.destacar}
                       for i, x in enumerate(items)]},
            {"tipo": "fichas", "titulo": "Las propuestas, con su concepto",
             "sub": "Dos variantes de Gemini por idea. Son el objetivo de diseño, no fotos de venta.",
             "items": items},
        ] + [b for b in cab if b["tipo"] == "acciones"],
    }
    sal = Path(a.salida)
    sal.parent.mkdir(parents=True, exist_ok=True)
    sal.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(sal)


if __name__ == "__main__":
    main()
