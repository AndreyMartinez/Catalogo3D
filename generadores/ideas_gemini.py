#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ideas de producto con Gemini, antes de que exista la pieza.

    python3 ideas_gemini.py concepto --slug bandeja-ola \\
        --forma "bandeja recibidor ovalada con una ola que sube a un lado y forma un florero" -n 2
    python3 ideas_gemini.py tendencias --categorias portacepillos "bandeja recibidor" \\
        --tipos "portacepillos de 2 vasos" "bandeja para llaves con florero"
    python3 ideas_gemini.py tendencias --modelos     # modelos de texto disponibles

`concepto` dibuja la idea desde texto, con las reglas de la línea Savia Raíz.
No acepta imagen de entrada a propósito: así nunca se le manda la foto de un
competidor y el diseño sale nuestro. Las fotos de venta NO salen de aquí:
salen de `fotos_gemini.py` con el render del modelo, cuando la pieza existe.

`tendencias` pregunta a Gemini, con búsqueda de Google, qué nichos de hogar
van subiendo en México. Solo recibe categorías y tipos de producto: nunca
cifras de ventas. Lo que devuelve es un **indicio** hasta que una publicación
de MercadoLibre con «+100 vendidos» lo respalde.

La llave es la de `fotos_gemini.py` (~/.catalogo3d/gemini_key o GEMINI_API_KEY).
Cada llamada suma una fila a ~/.catalogo3d/gemini_uso.csv. Solo biblioteca
estándar.
"""

import argparse
import base64
import csv
import json
import mimetypes
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fotos_gemini  # noqa: E402  (llave y llamadas a la API, sin repetirlas)

AQUI = Path(__file__).resolve().parent
CONFIG = AQUI.parent / ".claude" / "skills" / "producto-nuevo" / "config.json"
USO = Path.home() / ".catalogo3d" / "gemini_uso.csv"
MODELO_IMAGEN = fotos_gemini.MODELO
MODELO_TEXTO = "gemini-flash-latest"

# Lo que se le repite en cada concepto: la estética de la línea y los límites
# de la impresora. La forma la pone --forma; esto no se negocia.
BASE_CONCEPTO = (
    "Concept product photo of an ORIGINAL home object designed by Savia Raiz, a "
    "Mexican studio that makes 3D-printed home pieces. The object: {forma}. "
    "Style: elegant, modern, minimalist; one strong form idea (a silhouette or a "
    "surface finish), not many ornaments. It must look 3D-printed in matte PLA "
    "in {color}, with very fine horizontal layer lines visible up close, printed "
    "in one piece without supports: no overhangs steeper than 45 degrees, no "
    "floating parts, no thin hanging details, flat base. Size about {medidas}. "
    "{uso}Studio photo on a light seamless background, soft daylight, gentle "
    "contact shadow, three-quarter view from about 30 degrees above, the object "
    "centered and filling most of the frame. No text, no logos, no brand names, "
    "no characters or mascots, no watermark, no packaging. Any prop (toothpaste, "
    "controllers, books, bottles) must be plain and unbranded, with no readable "
    "lettering."
)

PIDE_TENDENCIAS = """Eres analista de mercado para Savia Raíz, un taller mexicano que
vende en MercadoLibre México piezas de hogar impresas en 3D (PLA mate, sin
soportes, máximo 25 cm por lado, 80–300 g). Hoy vende: {tipos}.
Categorías de interés: {categorias}.

Primero haz varias búsquedas en Google (es obligatorio: sin búsquedas la
respuesta no sirve). Busca qué productos de organización y decoración del hogar van
subiendo en México en los últimos meses (MercadoLibre, Amazon México, TikTok,
Pinterest, notas de tendencias de decoración). Dame de {n} nichos concretos que
una pieza impresa en 3D pueda resolver, incluidos nichos nuevos fuera de esas
categorías. Para cada uno: qué es, por qué está subiendo y qué tendría que
tener una pieza propia para destacar (sin copiar ningún producto existente).

Responde en texto, un nicho por párrafo."""

# Segundo paso, sin búsqueda: pedir JSON en la misma llamada hace que el
# modelo conteste de memoria y no busque, así que el formato va aparte.
PIDE_JSON = """Convierte este análisis a JSON. Responde SOLO con un bloque ```json
con una lista de objetos con las claves "nicho", "por_que_sube",
"pieza_posible" y "categoria" (una de: {categorias}, o "nueva"). No agregues
nichos ni datos que no estén en el texto.

{texto}"""


# ---------------------------------------------------------------- comunes

def carpeta_productos():
    """`.claude/productos` del repo principal (local, fuera del commit),
    aunque se corra desde un worktree."""
    try:
        comun = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=AQUI, capture_output=True, text=True, check=True).stdout.strip()
        return Path(comun).parent / ".claude" / "productos"
    except (subprocess.CalledProcessError, FileNotFoundError):
        return AQUI.parent / ".claude" / "productos"


def precio_millon_tokens_imagen():
    try:
        return float(json.loads(CONFIG.read_text(encoding="utf-8"))
                     ["gemini_usd_millon_tokens_imagen"])
    except (OSError, KeyError, ValueError):
        return None


def registrar(modo, modelo, imagenes, uso):
    """Una fila por llamada. Tokens de la respuesta de Gemini; el costo en
    dólares solo para imágenes y solo con el precio de config.json."""
    USO.parent.mkdir(mode=0o700, exist_ok=True)
    nuevo = not USO.exists()
    salida = (uso or {}).get("candidatesTokenCount", 0)
    precio = precio_millon_tokens_imagen() if imagenes else None
    usd = round(salida / 1e6 * precio, 4) if precio is not None else ""
    with USO.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["fecha", "modo", "modelo", "imagenes", "tokens_entrada",
                        "tokens_salida", "usd_estimado"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), modo, modelo,
                    imagenes, (uso or {}).get("promptTokenCount", 0), salida, usd])
    return usd


# ---------------------------------------------------------------- concepto

def una_imagen(modelo, texto, aspecto):
    cuerpo = {
        "contents": [{"parts": [{"text": texto}]}],
        "generationConfig": {"responseModalities": ["IMAGE"],
                             "imageConfig": {"aspectRatio": aspecto}},
    }
    r = fotos_gemini.pedir("POST", "/models/%s:generateContent" % modelo, cuerpo)
    for c in r.get("candidates", []):
        for parte in c.get("content", {}).get("parts", []):
            datos = parte.get("inlineData") or parte.get("inline_data")
            if datos:
                ext = mimetypes.guess_extension(datos.get("mimeType", "image/png")) or ".png"
                return base64.b64decode(datos["data"]), ext, r.get("usageMetadata")
    motivo = r.get("promptFeedback") or [c.get("finishReason") for c in r.get("candidates", [])]
    raise RuntimeError("sin imagen en la respuesta: %s" % motivo)


def cmd_concepto(a):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.slug):
        sys.exit("--slug: minúsculas, números y guiones (p. ej. bandeja-ola)")
    texto = BASE_CONCEPTO.format(
        forma=a.forma.strip().rstrip("."), color=a.color, medidas=a.medidas,
        uso=(a.uso.strip().rstrip(".") + ". ") if a.uso else "")
    carpeta = Path(a.salida) if a.salida else carpeta_productos() / "conceptos" / a.slug
    carpeta.mkdir(parents=True, exist_ok=True)
    previas = len(list(carpeta.glob("%s-v*" % a.slug)))
    total = 0.0
    for i in range(a.n):
        datos, ext, uso = una_imagen(a.modelo, texto, a.aspecto)
        ruta = carpeta / ("%s-v%d%s" % (a.slug, previas + i + 1, ext))
        ruta.write_bytes(datos)
        usd = registrar("concepto", a.modelo, 1, uso)
        total += usd or 0
        print(ruta)
    (carpeta / "prompts.txt").open("a", encoding="utf-8").write(
        "%s · %s · n=%d\n%s\n\n" % (date.today(), a.modelo, a.n, texto))
    print("Gemini: %d imagen(es) · ~US$%.3f estimado (precio en config.json)" % (a.n, total))


# ---------------------------------------------------------------- tendencias

def modelos_texto():
    for m in fotos_gemini.pedir("GET", "/models?pageSize=200").get("models", []):
        n = m["name"].split("/", 1)[1]
        if n.startswith("gemini") and "generateContent" in m.get("supportedGenerationMethods", []) \
                and not any(x in n for x in ("image", "tts", "audio", "transcribe", "embedding")):
            print(n)


def cmd_tendencias(a):
    if a.modelos:
        return modelos_texto()
    if not a.categorias:
        sys.exit("--categorias es obligatorio")
    texto = PIDE_TENDENCIAS.format(
        tipos=", ".join(a.tipos) if a.tipos else "(sin dato)",
        categorias=", ".join(a.categorias), n=a.n)
    # Defensa: a Gemini no le llegan cifras de ventas, solo palabras.
    if re.search(r"(\$\s*\d|\d+\s*(ventas|vendid))", texto, re.I):
        sys.exit("El pedido trae cifras de ventas; quítalas de --tipos/--categorias.")
    cuerpo = {"contents": [{"parts": [{"text": texto}]}],
              "tools": [{"google_search": {}}]}
    # A veces el modelo contesta de memoria sin buscar: se reintenta una vez.
    # Las URLs que el modelo escribe en el texto no cuentan (pueden ser
    # inventadas); solo valen las páginas que la búsqueda de verdad consultó.
    for intento in (1, 2):
        r = fotos_gemini.pedir("POST", "/models/%s:generateContent" % a.modelo, cuerpo)
        registrar("tendencias", a.modelo, 0, r.get("usageMetadata"))
        cand = (r.get("candidates") or [{}])[0]
        if cand.get("groundingMetadata", {}).get("webSearchQueries"):
            break
        print("Gemini no buscó en Google (intento %d)." % intento, file=sys.stderr)
    analisis = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
    if not analisis.strip():
        sys.exit("Gemini no devolvió texto: %s" % (cand.get("finishReason") or r.get("promptFeedback")))
    r2 = fotos_gemini.pedir("POST", "/models/%s:generateContent" % a.modelo, {
        "contents": [{"parts": [{"text": PIDE_JSON.format(
            categorias=", ".join(a.categorias), texto=analisis)}]}]})
    registrar("tendencias-json", a.modelo, 0, r2.get("usageMetadata"))
    respuesta = "".join(p.get("text", "") for p in
                        (r2.get("candidates") or [{}])[0].get("content", {}).get("parts", []))
    bloque = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", respuesta, re.S)
    try:
        nichos = json.loads(bloque.group(1) if bloque else respuesta)
    except (ValueError, AttributeError):
        sys.exit("Gemini no devolvió JSON legible:\n" + respuesta[:1500])
    consultadas = [c.get("web", {}) for c in
                   cand.get("groundingMetadata", {}).get("groundingChunks", [])]
    buscado = bool(cand.get("groundingMetadata", {}).get("webSearchQueries"))
    if not isinstance(nichos, list):
        nichos = [nichos]
    nichos = [n for n in nichos if isinstance(n, dict)]
    for n in nichos:
        n.pop("fuentes", None)
        # Indicio hasta que una publicación con +100 vendidos lo respalde;
        # sin búsqueda real, ni eso: es opinión del modelo.
        n["nivel"] = "indicio" if buscado else "sin búsqueda (opinión del modelo)"
    salida = {"fecha": date.today().isoformat(), "modelo": a.modelo,
              "categorias": a.categorias, "nichos": nichos,
              "busquedas": cand.get("groundingMetadata", {}).get("webSearchQueries", []),
              "paginas_consultadas": [{"titulo": c.get("title"), "url": c.get("uri")}
                                      for c in consultadas if c]}
    ruta = Path(a.salida) if a.salida else (
        carpeta_productos() / "investigacion" / ("%s-tendencias-gemini.json" % date.today()))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    for i, n in enumerate(nichos, 1):
        print("%2d. [%s] %s — %s" % (i, n.get("categoria", "?"), n.get("nicho"),
                                     n.get("por_que_sube", "")[:110]))
    print("\n%d nichos (%s) · %d búsquedas · %d páginas consultadas → %s"
          % (len(nichos), nichos[0]["nivel"] if nichos else "-", len(salida["busquedas"]),
             len(salida["paginas_consultadas"]), ruta))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("concepto", help="imagen de una idea, solo desde texto")
    s.add_argument("--slug", required=True)
    s.add_argument("--forma", required=True, help="la pieza en palabras: silueta, acabado, función")
    s.add_argument("--color", default="warm off-white cream",
                   help="p. ej. 'matte black', 'stone grey', 'warm off-white cream'")
    s.add_argument("--medidas", default="15 cm wide", help="tamaño aproximado, en inglés")
    s.add_argument("--uso", default="", help="qué se ve dentro o encima (llaves, cepillos…)")
    s.add_argument("-n", type=int, default=2, help="variantes")
    s.add_argument("--modelo", default=MODELO_IMAGEN)
    s.add_argument("--aspecto", default="1:1", choices=["1:1", "4:5", "3:4"])
    s.add_argument("--salida", help="carpeta (por omisión .claude/productos/conceptos/<slug>/)")
    s.set_defaults(fn=cmd_concepto)

    s = sub.add_parser("tendencias", help="nichos en ascenso con búsqueda de Google")
    s.add_argument("--categorias", nargs="+")
    s.add_argument("--tipos", nargs="*", help="tipos de producto que ya vendes (sin cifras)")
    s.add_argument("-n", type=int, default=12, help="cuántos nichos pedir")
    s.add_argument("--modelo", default=MODELO_TEXTO)
    s.add_argument("--modelos", action="store_true", help="lista modelos de texto y sale")
    s.add_argument("--salida", help="archivo JSON de salida")
    s.set_defaults(fn=cmd_tendencias)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
