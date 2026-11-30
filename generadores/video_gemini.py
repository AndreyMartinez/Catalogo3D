#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tomas de video de producto con Gemini Omni Flash, para los clips (reels) de
MercadoLibre. Las fotos de Gemini de la pieza van de referencia; el modelo
devuelve un MP4 con audio de 3 a 15 s.

    python3 video_gemini.py --imagen 01_principal.jpg --imagen 02.jpg \\
        --prompt "Slow dolly in ..." --duracion 6 --salida toma1.mp4
    python3 video_gemini.py --primera a.jpg --ultima b.jpg --prompt "..."  # interpola
    python3 video_gemini.py --video toma.mp4 --duracion 3 \
        --prompt "Extend this video: ..." --salida toma_larga.mp4       # alarga (+3–10 s)

Llave: la misma de fotos_gemini.py (~/.catalogo3d/gemini_key o GEMINI_API_KEY).
Precio (11-29, nivel de pago): ~US$0.07/s a 720p y ~US$0.10/s a 1080p.

Cada toma se revisa contra la pieza antes de usarla: el modelo puede cambiar el
número de compartimentos, la estría o las patas, igual que las fotos.
"""

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://generativelanguage.googleapis.com/v1beta"
MODELO = "gemini-omni-1.2-flash"
LLAVE = Path.home() / ".catalogo3d" / "gemini_key"
PRECIO_S = {"360p": 0.023, "720p": 0.07, "1080p": 0.104, "4k": 0.209}


def llave():
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    if not LLAVE.exists():
        sys.exit("Falta la llave: python3 fotos_gemini.py --guardar-llave")
    return LLAVE.read_text().strip()


def pedir(metodo, url, cuerpo=None, timeout=900, crudo=False):
    req = urllib.request.Request(
        url if url.startswith("http") else API + url, method=metodo,
        data=None if cuerpo is None else json.dumps(cuerpo).encode(),
        headers={"x-goog-api-key": llave(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            datos = r.read()
            return datos if crudo else json.loads(datos)
    except urllib.error.HTTPError as e:
        sys.exit("Gemini respondió %d: %s" % (e.code, e.read().decode(errors="replace")[:1200]))


def parte_imagen(ruta):
    tipo = mimetypes.guess_type(str(ruta))[0] or "image/jpeg"
    return {"type": "image", "mime_type": tipo,
            "data": base64.b64encode(Path(ruta).read_bytes()).decode()}


def subir_video(ruta):
    """Sube un MP4 (≤15 s) con la Files API y devuelve su uri cuando está ACTIVE."""
    datos = Path(ruta).read_bytes()
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/upload/v1beta/files", method="POST",
        data=json.dumps({"file": {"display_name": Path(ruta).stem}}).encode(),
        headers={"x-goog-api-key": llave(), "Content-Type": "application/json",
                 "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                 "X-Goog-Upload-Header-Content-Length": str(len(datos)),
                 "X-Goog-Upload-Header-Content-Type": "video/mp4"})
    with urllib.request.urlopen(req, timeout=60) as r:
        url = r.headers["X-Goog-Upload-URL"]
    req = urllib.request.Request(url, method="POST", data=datos, headers={
        "Content-Length": str(len(datos)), "X-Goog-Upload-Offset": "0",
        "X-Goog-Upload-Command": "upload, finalize"})
    with urllib.request.urlopen(req, timeout=300) as r:
        archivo = json.loads(r.read())["file"]
    nombre = archivo["name"]
    for _ in range(60):
        if archivo.get("state") == "ACTIVE":
            return archivo["uri"]
        if archivo.get("state") == "FAILED":
            sys.exit("Gemini no pudo procesar el video subido.")
        time.sleep(5)
        archivo = pedir("GET", "/" + nombre, timeout=60)
    sys.exit("El video subido no quedó listo a tiempo.")


def buscar_video(resp):
    """El video viene en steps[].content[] (REST) o en output_video."""
    if resp.get("output_video"):
        return resp["output_video"]
    for paso in resp.get("steps", []):
        for c in paso.get("content", []) or []:
            if c.get("type") == "video":
                return c
    return None


def bajar_uri(uri):
    archivo = uri.split("/files/")[-1] if "/files/" in uri else uri.split("files/")[-1]
    archivo = archivo.split(":")[0].split("?")[0]
    for _ in range(120):
        estado = pedir("GET", "/files/" + archivo, timeout=60).get("state")
        if estado == "ACTIVE":
            break
        if estado == "FAILED":
            sys.exit("Gemini: la generación del archivo falló.")
        time.sleep(5)
    return pedir("GET", "/files/%s:download?alt=media" % archivo, timeout=300, crudo=True)


def generar(prompt, imagenes=(), duracion=8, resolucion="1080p", aspecto="9:16",
            modelo=MODELO, video=None):
    entrada = [parte_imagen(i) for i in imagenes] + [{"type": "text", "text": prompt}]
    if video:  # alargar o editar una toma: el video va primero
        entrada.insert(0, {"type": "video", "uri": subir_video(video)})
    formato = {"type": "video", "aspect_ratio": aspecto, "resolution": resolucion,
               "duration": "%ds" % duracion, "delivery": "uri"}
    t0 = time.time()
    resp = pedir("POST", "/interactions", {"model": modelo, "input": entrada,
                                           "response_format": formato})
    video = buscar_video(resp)
    if not video:
        limpio = json.dumps(resp, ensure_ascii=False)[:1500]
        sys.exit("No vino video. Respuesta: " + limpio)
    datos = (base64.b64decode(video["data"]) if video.get("data")
             else bajar_uri(video["uri"]))
    return datos, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt", help="instrucciones en inglés (o @archivo.txt)")
    ap.add_argument("--imagen", action="append", default=[],
                    help="referencia de la pieza (hasta 6)")
    ap.add_argument("--primera", help="cuadro inicial (interpolación, 3–10 s)")
    ap.add_argument("--ultima", help="cuadro final (interpolación, 3–10 s)")
    ap.add_argument("--video", help="toma a alargar/editar (≤15 s); --duracion = lo que se agrega")
    ap.add_argument("--duracion", type=int, default=8, help="3–15 s")
    ap.add_argument("--resolucion", default="1080p", choices=list(PRECIO_S))
    ap.add_argument("--aspecto", default="9:16", choices=["9:16", "16:9"])
    ap.add_argument("--modelo", default=MODELO)
    ap.add_argument("--salida", required=True, help="ruta del .mp4")
    a = ap.parse_args()

    prompt = a.prompt or ""
    if prompt.startswith("@"):
        prompt = Path(prompt[1:]).read_text(encoding="utf-8")
    if not prompt:
        sys.exit("Falta --prompt.")
    imagenes = list(a.imagen)
    if a.primera or a.ultima:
        if not (a.primera and a.ultima):
            sys.exit("La interpolación pide --primera y --ultima.")
        if a.duracion > 10:
            sys.exit("Con primer y último cuadro el máximo es 10 s.")
        imagenes = [a.primera, a.ultima]
        prompt = ("The first image is the first frame and the second image is the last "
                  "frame of the video. " + prompt)
    if len(imagenes) > 6:
        sys.exit("Máximo 6 imágenes de referencia.")
    if not 3 <= a.duracion <= 15:
        sys.exit("La duración va de 3 a 15 s.")

    costo = a.duracion * PRECIO_S[a.resolucion]
    print("Pidiendo %d s a %s (~US$%.2f)…" % (a.duracion, a.resolucion, costo), flush=True)
    datos, seg = generar(prompt, imagenes, a.duracion, a.resolucion, a.aspecto, a.modelo,
                         a.video)
    salida = Path(a.salida).expanduser()
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_bytes(datos)
    print("Listo en %.0f s: %s (%.1f MB)" % (seg, salida, len(datos) / 1e6))


if __name__ == "__main__":
    main()
