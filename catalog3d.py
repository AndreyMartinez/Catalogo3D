#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
============================================================
  Catálogo 3D  -  Galería local de tus diseños .3mf
============================================================
Lee tus proyectos .3mf de Bambu Studio y muestra en el navegador:
  - Miniatura de cada diseño (la que ya trae el .3mf)
  - Peso en gramos (leído del laminado del propio archivo, o el que
    escribas tú por unidad en la propia tarjeta)
  - Costo estimado (peso x precio por kg, ajustable en vivo) más el costo
    de paquetería, y frente a eso el retorno de inversión (lo que te
    deposita MercadoLibre por una venta) y la ganancia que queda
  - Pestañas "Por cargar" y "Con información": los diseños a los que aún
    les falta un dato para cerrar la cuenta, y los que ya la tienen
  - Pestaña "Mi negocio": el cierre de cada mes (ventas y gastos como
    publicidad o el recibo de luz) con margen, utilidad, punto de
    equilibrio y qué diseño deja más. Arriba, «La semana»: lo vendido, la
    publicidad por campaña y las opiniones de MercadoLibre (semana_ml.py);
    se trae sola cada domingo a las 20:00 mientras la galería esté abierta
  - Pestaña "Finanzas": compras, deuda y abonos (finanzas.py), y las
    facturas de cada mes con el paquete para el contador (facturas.py).
    Todo se puede reflejar en una hoja de Google (finanzas_sheets.gs)
  - Y con eso, el análisis: si cada producto está caro o barato, cuánto
    puedes pagar de publicidad por una venta y qué ROAS necesitas
  - Paquetería: hasta tres paquetes con sus elementos (bolsa, etiquetas,
    maceta de regalo...). De cada uno se apunta lo que costó la última
    compra y cuántas unidades traía, y de ahí sale el costo por unidad
  - Renombrar el archivo REAL en disco desde la galería
  - Eliminar el archivo REAL en disco desde la galería
  - Muestra también los .3mf de todas las subcarpetas
  - Pestaña "Descargas": ve los .3mf que tienes en ~/Downloads y
    muévelos con un botón a tu carpeta de diseños
  - Pestaña "Corporativo": la subcarpeta «Corporativo», regalos con marca de
    otras empresas, aparte del catálogo de venta

No requiere instalar nada: solo Python 3 (stdlib).

USO:
  1) Pon este archivo donde quieras.
  2) Ejecuta:   python3 catalogo3d.py
     (por defecto busca la carpeta ~/Desktop/own design 3d)
     Para otra carpeta:  python3 catalogo3d.py "/ruta/a/mi/carpeta"
  3) Se abre solo en el navegador. Para cerrar: Ctrl+C en la terminal.
============================================================
"""

import os
import re
import errno
import sys
import json
import base64
import shutil
import zipfile
import platform
import subprocess
import threading
import webbrowser
import xml.etree.ElementTree as ET
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit, parse_qs

# ----------------------------------------------------------
#  CONFIGURACIÓN
# ----------------------------------------------------------
PUERTO            = 8770
PRECIO_KG_DEFECTO = 179      # MXN por kg si el .3mf no trae costo
MONEDA            = "MXN"

# Carpeta por defecto (se puede pasar otra como argumento)
CARPETA_DEFECTO   = Path.home() / "Desktop" / "own design 3d"
CARPETA_DESCARGAS = Path.home() / "Downloads"

# Sello de Savia Raíz para la barra de la galería (vive en el repo).
LOGO_MARCA = Path(__file__).resolve().parent / "marca" / "logo_oficial.jpg"

# Archivo donde se guarda el link de MercadoLibre y el precio de venta de
# cada diseño (vive dentro de la carpeta de diseños, uno por catálogo).
NOMBRE_ARCHIVO_ML = ".catalogo3d_mercadolibre.json"

# Archivo con los ajustes de costos del catálogo completo: precio del
# filamento, comisión, retorno de inversión y los paquetes de paquetería con
# sus elementos. Vive junto a los diseños, igual que el de MercadoLibre.
NOMBRE_ARCHIVO_COSTOS = ".catalogo3d_costos.json"

# Archivo del cierre de cada mes: las ventas y los gastos que no van dentro
# de la pieza (publicidad, luz, renta...). Un mes por clave, "2026-09".
NOMBRE_ARCHIVO_NEGOCIO = ".catalogo3d_negocio.json"
RE_MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")

# Paquetería de arranque: los mismos renglones de la hoja de cálculo. De cada
# elemento se guarda lo que costó la última compra y cuántas unidades traía;
# el costo por unidad sale de dividir una cosa entre la otra, así que basta
# con actualizar la compra para que todos los precios se recalculen.
PAQUETES_DEFECTO = [
    {"nombre": "Envío completo", "elementos": [
        {"nombre": "Bolsa semillas",    "costo_compra": 0.30, "unidades": 1},
        {"nombre": "Bolsa envío",       "costo_compra": 12.00, "unidades": 1},
        {"nombre": "Etiquetas",         "costo_compra": 0.30, "unidades": 1},
        {"nombre": "Maceta regalo",     "costo_compra": 4.00, "unidades": 1},
        {"nombre": "Nuevo tarro tierra", "costo_compra": 1.50, "unidades": 1},
    ]},
    {"nombre": "Envío simple", "elementos": [
        {"nombre": "Bolsa envío", "costo_compra": 12.00, "unidades": 1},
        {"nombre": "Etiquetas",   "costo_compra": 0.30, "unidades": 1},
    ]},
    {"nombre": "Entrega en mano", "elementos": [
        {"nombre": "Bolsa semillas", "costo_compra": 0.30, "unidades": 1},
        {"nombre": "Etiquetas",      "costo_compra": 0.30, "unidades": 1},
    ]},
]


# Rutas donde puede estar instalado Bambu Studio (se usa la primera que exista).
# Si ninguna existe, se abre el .3mf con la app por defecto del sistema.
APPS_BAMBU = {
    "Darwin": [
        "/Applications/BambuStudio.app",
        "/Applications/Bambu Studio.app",
        str(Path.home() / "Applications" / "BambuStudio.app"),
    ],
    "Windows": [
        r"C:\Program Files\Bambu Studio\bambu-studio.exe",
        r"C:\Program Files (x86)\Bambu Studio\bambu-studio.exe",
    ],
    "Linux": [
        "/usr/bin/bambu-studio",
        "/usr/local/bin/bambu-studio",
        "/opt/bambu-studio/bambu-studio",
    ],
}

# Generadores paramétricos (carpeta generadores/). Si no están, el catálogo
# funciona igual: nada más no aparece la pestaña «Crear».
CARPETA_GENERADORES = Path(__file__).resolve().parent / "generadores"
try:
    sys.path.insert(0, str(CARPETA_GENERADORES))
    import disenos as gen_disenos
    import crear as gen_crear
    from nucleo import cuerpo as gen_cuerpo, render as gen_render
    HAY_GENERADORES = True
except Exception as _e:            # pragma: no cover - depende de la instalación
    HAY_GENERADORES = False
    ERROR_GENERADORES = str(_e)

# Registro de compras (finanzas.py, junto a este archivo). Vive en
# ~/.catalogo3d/finanzas/, fuera del repo. Si falta el módulo, la galería
# funciona igual y la pestaña Finanzas lo explica.
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import finanzas
    HAY_FINANZAS = True
except Exception:                  # pragma: no cover - depende de la instalación
    HAY_FINANZAS = False
MSG_SIN_FINANZAS = "Falta finanzas.py junto a catalog3d.py."

# La semana de MercadoLibre (semana_ml.py) y las facturas por mes
# (facturas.py), junto a este archivo. Igual que finanzas: si faltan, el resto
# de la galería sigue.
try:
    import semana_ml
    HAY_SEMANA = True
except Exception:                  # pragma: no cover
    HAY_SEMANA = False
try:
    import facturas
    HAY_FACTURAS = HAY_FINANZAS
except Exception:                  # pragma: no cover
    HAY_FACTURAS = False
MSG_SIN_SEMANA = "Falta semana_ml.py junto a catalog3d.py."
MSG_SIN_FACTURAS = "Falta facturas.py junto a catalog3d.py."
RELOJ_PRIMERA = 10          # segundos tras arrancar
RELOJ_CADA = 15 * 60        # luego, cada 15 minutos


def vuelta_del_reloj(carpeta, otra_vez=True):
    """Lo que hace el reloj del domingo: trae las semanas que falten (la del
    domingo a partir de las 20:00) y sube a la hoja lo pendiente. Nunca
    revienta: lo que falle se reintenta en la siguiente vuelta."""
    try:
        if HAY_SEMANA and semana_ml.hay_cliente():
            semana_ml.traer_lo_que_falta(carpeta_disenos=carpeta)
        if HAY_FACTURAS:
            facturas.subir_pendientes()
    except Exception:              # noqa: BLE001
        pass
    finally:
        if otra_vez:
            programar_reloj(carpeta, RELOJ_CADA)


def programar_reloj(carpeta, segundos):
    t = threading.Timer(segundos, vuelta_del_reloj, args=(carpeta,))
    t.daemon = True
    t.start()
    return t


# ----------------------------------------------------------
#  LECTURA DE .3mf
# ----------------------------------------------------------
def _leer_miniatura(z):
    """Devuelve (bytes_png, nombre) de la mejor miniatura del .3mf."""
    candidatos = [n for n in z.namelist()
                  if n.lower().endswith(".png") and "metadata/" in n.lower()]
    if not candidatos:
        candidatos = [n for n in z.namelist() if n.lower().endswith(".png")]
    if not candidatos:
        return None
    # Preferir la vista de plato grande y con luz sobre las miniaturas chicas
    def rank(n):
        low = n.lower()
        score = 0
        if "plate_1.png" in low: score += 100
        if "plate_no_light" in low: score -= 40
        if "small" in low: score -= 60
        if "top_" in low or "pick_" in low: score -= 80
        # a mayor tamaño de archivo, mejor calidad
        try: score += z.getinfo(n).file_size / 5000.0
        except Exception: pass
        return score
    mejor = max(candidatos, key=rank)
    try:
        return z.read(mejor)
    except Exception:
        return None


def _leer_peso_g(z):
    """Suma los gramos de filamento del slice_info.config (todos los platos)."""
    nombre = next((n for n in z.namelist()
                   if n.lower().endswith("slice_info.config")), None)
    if not nombre:
        return None
    try:
        root = ET.fromstring(z.read(nombre))
    except Exception:
        return None
    total = 0.0
    encontrado = False
    # Los gramos vienen como atributo used_g en cada <filament>
    for el in root.iter():
        val = el.attrib.get("used_g")
        if val:
            try:
                total += float(val)
                encontrado = True
            except ValueError:
                pass
    return round(total, 1) if encontrado else None


def _leer_material(z):
    """Devuelve (tipo, color_hex) del primer filamento, si existe."""
    nombre = next((n for n in z.namelist()
                   if n.lower().endswith("slice_info.config")), None)
    if not nombre:
        return (None, None)
    try:
        root = ET.fromstring(z.read(nombre))
    except Exception:
        return (None, None)
    for el in root.iter("filament"):
        return (el.attrib.get("type"), el.attrib.get("color"))
    # fallback: cualquier elemento con atributo type
    for el in root.iter():
        if "used_g" in el.attrib:
            return (el.attrib.get("type"), el.attrib.get("color"))
    return (None, None)


def _leer_precio_kg(z):
    """Intenta leer el costo por kg de project_settings.config (JSON)."""
    nombre = next((n for n in z.namelist()
                   if n.lower().endswith("project_settings.config")), None)
    if not nombre:
        return None
    try:
        data = json.loads(z.read(nombre))
    except Exception:
        return None
    costo = data.get("filament_cost")
    if isinstance(costo, list) and costo:
        try:
            return float(costo[0])
        except (ValueError, TypeError):
            return None
    if isinstance(costo, (str, int, float)):
        try:
            return float(costo)
        except (ValueError, TypeError):
            return None
    return None


def leer_diseno(ruta: Path, carpeta: Path):
    """Extrae todos los datos de un archivo .3mf.
    'archivo' es la ruta relativa a 'carpeta' (incluye subcarpetas si las hay),
    y se usa como identificador para renombrar/eliminar.
    """
    rel = ruta.relative_to(carpeta)
    subcarpeta = str(rel.parent).replace(os.sep, "/")
    if subcarpeta == ".":
        subcarpeta = ""
    info = {
        "archivo": str(rel).replace(os.sep, "/"),
        "nombre": ruta.stem,
        "subcarpeta": subcarpeta,
        "peso_g": None,
        "precio_kg": None,
        "material": None,
        "color": None,
        "miniatura": None,   # data URI base64
        "error": None,
    }
    try:
        with zipfile.ZipFile(ruta) as z:
            info["peso_g"] = _leer_peso_g(z)
            info["precio_kg"] = _leer_precio_kg(z)
            mat, col = _leer_material(z)
            info["material"] = mat
            info["color"] = col
            png = _leer_miniatura(z)
            if png:
                b64 = base64.b64encode(png).decode("ascii")
                info["miniatura"] = "data:image/png;base64," + b64
    except zipfile.BadZipFile:
        info["error"] = "No es un .3mf válido (zip dañado)"
    except Exception as e:
        info["error"] = str(e)
    return info


def escanear(carpeta: Path):
    """Busca .3mf en 'carpeta' y en todas sus subcarpetas.

    Las subcarpetas cuyo nombre empieza con guion bajo no se miran: son de
    trastienda, no de catálogo. Es donde `rescatar.py` deja el original antes
    de volver a generar una pieza, y sin esta regla cada respaldo salía en la
    galería como una tarjeta repetida de la pieza que acababa de mejorar.
    """
    archivos = sorted((a for a in carpeta.rglob("*.3mf")
                       if not any(parte.startswith("_")
                                  for parte in a.relative_to(carpeta).parts[:-1])),
                      key=lambda p: str(p.relative_to(carpeta)).lower())
    disenos = [leer_diseno(a, carpeta) for a in archivos]
    ml = cargar_ml(carpeta)
    for d in disenos:
        entrada = ml.get(d["archivo"]) or {}
        d["ml_link"] = entrada.get("link")
        d["ml_precio_venta"] = entrada.get("precio_venta")
        # peso y costo escritos a mano: mandan sobre lo que trae el .3mf
        d["peso_manual"] = entrada.get("peso_g")
        d["costo_pieza"] = entrada.get("costo_pieza")
        d["retorno"] = entrada.get("retorno")
        d["competencia"] = entrada.get("competencia")
        d["paquete"] = entrada.get("paquete")
        d["etapa"] = etapa_de(d["subcarpeta"])
    return disenos


# ----------------------------------------------------------
#  RUTAS SEGURAS (anti path-traversal)
# ----------------------------------------------------------
def _resolver_relativo(carpeta: Path, rel: str):
    """Valida que 'rel' sea una ruta relativa que quede dentro de 'carpeta'.
    Devuelve el Path resuelto, o None si es inválida / intenta salir de la carpeta."""
    if not rel:
        return None
    rel = rel.strip().lstrip("/\\")
    if not rel:
        return None
    carpeta_res = carpeta.resolve()
    destino = (carpeta_res / rel).resolve()
    if destino != carpeta_res and carpeta_res not in destino.parents:
        return None
    return destino


# ----------------------------------------------------------
#  RENOMBRADO SEGURO EN DISCO
# ----------------------------------------------------------
def renombrar(carpeta: Path, viejo: str, nuevo: str):
    """Renombra viejo -> nuevo, conservando la subcarpeta del original.
    'viejo' es la ruta relativa a 'carpeta' (puede incluir subcarpetas).
    Devuelve (ok, mensaje, ruta_relativa_final)."""
    nuevo = nuevo.strip()
    if not nuevo:
        return (False, "El nombre está vacío", None)
    # el nuevo nombre es solo el nombre de archivo, sin ruta
    nuevo = os.path.basename(nuevo)
    # caracteres problemáticos
    if re.search(r'[\\/:*?"<>|]', nuevo):
        return (False, "El nombre tiene caracteres no permitidos", None)
    # asegurar extensión .3mf
    if not nuevo.lower().endswith(".3mf"):
        nuevo += ".3mf"

    origen = _resolver_relativo(carpeta, viejo)
    if origen is None:
        return (False, "Origen fuera de la carpeta", None)
    if not origen.exists():
        return (False, "El archivo original ya no existe", None)

    destino = origen.parent / nuevo
    if destino.exists() and destino != origen:
        return (False, f"Ya existe un archivo llamado «{nuevo}»", None)

    try:
        origen.rename(destino)
        rel_final = str(destino.relative_to(carpeta.resolve())).replace(os.sep, "/")
        return (True, "Renombrado", rel_final)
    except Exception as e:
        return (False, str(e), None)


# ----------------------------------------------------------
#  ELIMINAR ARCHIVO
# ----------------------------------------------------------
def eliminar(carpeta: Path, archivo: str):
    """Elimina un .3mf dentro de 'carpeta' (o subcarpeta). Devuelve (ok, mensaje)."""
    ruta = _resolver_relativo(carpeta, archivo)
    if ruta is None:
        return (False, "Ruta fuera de la carpeta")
    if ruta.suffix.lower() != ".3mf":
        return (False, "Solo se pueden eliminar archivos .3mf")
    if not ruta.exists():
        return (False, "El archivo ya no existe")
    try:
        ruta.unlink()
        return (True, "Eliminado")
    except Exception as e:
        return (False, str(e))


# ----------------------------------------------------------
#  MOVER DESDE DESCARGAS
# ----------------------------------------------------------
def mover_desde_descargas(carpeta_descargas: Path, carpeta_destino: Path, archivo: str):
    """Mueve un .3mf de 'carpeta_descargas' a la raíz de 'carpeta_destino'.
    Si ya existe un archivo con ese nombre, agrega ' (2)', ' (3)'... para no pisarlo.
    Devuelve (ok, mensaje, nombre_final)."""
    origen = _resolver_relativo(carpeta_descargas, archivo)
    if origen is None:
        return (False, "Ruta de origen inválida", None)
    if origen.suffix.lower() != ".3mf":
        return (False, "Solo se pueden mover archivos .3mf", None)
    if not origen.exists():
        return (False, "El archivo ya no existe en Descargas", None)

    carpeta_destino_res = carpeta_destino.resolve()
    carpeta_destino_res.mkdir(parents=True, exist_ok=True)
    destino = carpeta_destino_res / origen.name
    if destino.exists():
        base, ext = origen.stem, origen.suffix
        n = 2
        while destino.exists():
            destino = carpeta_destino_res / f"{base} ({n}){ext}"
            n += 1

    try:
        shutil.move(str(origen), str(destino))
        return (True, "Movido", destino.name)
    except Exception as e:
        return (False, str(e), None)


# ----------------------------------------------------------
#  ETAPAS Y MOVER ENTRE CARPETAS
# ----------------------------------------------------------
# Una etapa es una carpeta de primer nivel. «Cargados» no tiene carpeta
# propia: es todo lo demás (la raíz y las subcarpetas de producto como
# «portacubiertos/»), así esas subcarpetas siguen sirviendo sin moverlas.
ETAPAS = {
    "prueba":       "Pruebas de productos",
    "empresarial":  "Corporativo",       # en pantalla dice «Empresarial»
    "desahuciados": "Desahuciados",      # lo que se dejó de vender
}
ETIQUETAS_ETAPA = {
    "cargados":     "Cargados",
    "prueba":       "En prueba",
    "empresarial":  "Empresarial",
    "desahuciados": "Desahuciados",
}
RE_NOMBRE_PROHIBIDO = re.compile(r'[\\/:*?"<>|]')


def etapa_de(subcarpeta: str):
    """La etapa de un diseño según su subcarpeta. Solo cuenta el primer
    tramo: «Corporativo/Stratboost» es empresarial."""
    primero = (subcarpeta or "").replace("\\", "/").strip("/").split("/")[0]
    for clave, nombre in ETAPAS.items():
        if primero.casefold() == nombre.casefold():
            return clave
    return "cargados"


def _es_carpeta_etapa(nombre: str):
    return any(nombre.casefold() == c.casefold() for c in ETAPAS.values())


def _subcarpetas_cargados(carpeta: Path):
    """Subcarpetas de primer nivel que son parte de Cargados: ni etapa, ni de
    trastienda («_originales»), ni ocultas."""
    try:
        hijos = [p for p in carpeta.iterdir() if p.is_dir()]
    except OSError:
        return []
    return sorted((p.name for p in hijos
                   if not p.name.startswith(("_", "."))
                   and not _es_carpeta_etapa(p.name)),
                  key=str.casefold)


def destinos(carpeta: Path):
    """A dónde se puede mover un diseño: la raíz y las subcarpetas de
    Cargados, y las tres etapas (existan o no todavía: Desahuciados se crea
    con el primer diseño que llega)."""
    lista = [{"ruta": "", "etiqueta": "Cargados (raíz)", "etapa": "cargados",
              "existe": True}]
    for nombre in _subcarpetas_cargados(carpeta):
        lista.append({"ruta": nombre, "etiqueta": "Cargados › " + nombre,
                      "etapa": "cargados", "existe": True})
    for clave, nombre in ETAPAS.items():
        lista.append({"ruta": nombre, "etiqueta": ETIQUETAS_ETAPA[clave],
                      "etapa": clave, "existe": (carpeta / nombre).is_dir()})
    return lista


def _etiqueta_destino(destino_rel: str):
    if not destino_rel:
        return "Cargados"
    clave = etapa_de(destino_rel)
    if clave != "cargados":
        return ETIQUETAS_ETAPA[clave]
    return "Cargados › " + destino_rel


def _rel(carpeta: Path, ruta: Path):
    return str(ruta.relative_to(carpeta.resolve())).replace(os.sep, "/")


def _resolver_destino(carpeta: Path, destino_rel):
    """La carpeta destino ya resuelta, o None si no vale. Vale la raíz, una
    carpeta que ya exista dentro de la de diseños o una etapa (que se crea
    al llegar). Nunca una de trastienda ni una oculta: lo que entrara ahí
    desaparecería de la galería."""
    if not isinstance(destino_rel, str):
        return None
    destino_rel = destino_rel.strip().replace("\\", "/").strip("/")
    if not destino_rel:
        return carpeta.resolve()
    if any(parte.startswith(("_", ".")) for parte in destino_rel.split("/")):
        return None
    destino = _resolver_relativo(carpeta, destino_rel)
    if destino is None:
        return None
    if destino.is_dir():
        return destino
    if not destino.exists() and _es_carpeta_etapa(destino_rel):
        return destino
    return None


def _hermanos(origen: Path):
    """El .3mf y todo lo que comparte su nombre: miniatura, .stl y respaldos
    (.bak, .vN.bak). Otro .3mf que empiece igual («gato.v2.3mf») es otro
    diseño y se queda."""
    base = origen.stem
    return [p for p in origen.parent.iterdir()
            if p.is_file() and (p.name == origen.name
                                or (p.name.startswith(base + ".")
                                    and p.suffix.lower() != ".3mf"))]


def mover_diseno(carpeta: Path, archivo: str, destino_rel: str):
    """Mueve un diseño con sus hermanos a otra carpeta. Nunca pisa nada: si
    uno solo de los hermanos choca en el destino, no se mueve ninguno. Los
    datos guardados en la galería (peso a mano, MercadoLibre, ventas) siguen
    al diseño.

    Devuelve (ok, mensaje, ruta_relativa_final, movidos); 'movidos' es la
    lista [[origen, destino], ...] de cada archivo, para poder deshacer."""
    origen = _resolver_relativo(carpeta, archivo)
    if origen is None:
        return (False, "Ruta no válida", None, [])
    if origen.suffix.lower() != ".3mf":
        return (False, "Solo se pueden mover archivos .3mf", None, [])
    if not origen.is_file():
        return (False, "El archivo ya no existe", None, [])
    destino_dir = _resolver_destino(carpeta, destino_rel)
    if destino_dir is None:
        return (False, "Ruta no válida", None, [])
    etiqueta = _etiqueta_destino(_rel(carpeta, destino_dir)
                                 if destino_dir != carpeta.resolve() else "")
    if origen.parent == destino_dir:
        return (False, "Ya está en %s" % etiqueta, None, [])

    hermanos = _hermanos(origen)
    choques = [p.name for p in hermanos if (destino_dir / p.name).exists()]
    if choques:
        return (False, "Ya existe «%s» en %s" % (choques[0], etiqueta), None, [])

    movidos = []
    try:
        destino_dir.mkdir(exist_ok=True)
        for p in hermanos:
            nuevo = destino_dir / p.name
            shutil.move(str(p), str(nuevo))
            movidos.append([_rel(carpeta, p), _rel(carpeta, nuevo)])
    except Exception as e:
        # a medias no sirve: lo que ya se movió regresa a su lugar
        _regresar(carpeta, movidos)
        return (False, str(e), None, [])
    viejo, final = _rel(carpeta, origen), _rel(carpeta, destino_dir / origen.name)
    migrar_datos(carpeta, viejo, final)
    return (True, "Movido a %s" % etiqueta, final, movidos)


def _regresar(carpeta: Path, movidos):
    for o, d in reversed(movidos):
        try:
            shutil.move(str(carpeta.resolve() / d), str(carpeta.resolve() / o))
        except Exception:
            pass


def mover_lote(carpeta: Path, archivos, destino_rel: str):
    """Mueve varios diseños al mismo destino; cada uno por su cuenta, así
    uno que choque no detiene a los demás."""
    resultados = []
    for a in archivos:
        ok, msg, final, movidos = mover_diseno(carpeta, a, destino_rel)
        resultados.append({"archivo": a, "ok": ok, "mensaje": msg,
                           "nombre_final": final, "movidos": movidos})
    return resultados


def deshacer_movidos(carpeta: Path, movidos):
    """Regresa cada archivo [origen, destino] de destino a origen, en orden
    inverso. No pisa nada: si alguien ya puso otro archivo en el origen, ese
    par se salta y se reporta. Los datos del diseño regresan con él."""
    resultados = []
    if not isinstance(movidos, list):
        return resultados
    for par in reversed(movidos):
        if (not isinstance(par, (list, tuple)) or len(par) != 2
                or not all(isinstance(x, str) for x in par)):
            continue
        o_rel, d_rel = par
        o = _resolver_relativo(carpeta, o_rel)
        d = _resolver_relativo(carpeta, d_rel)
        r = {"archivo": o_rel, "ok": False}
        if o is None or d is None:
            r["mensaje"] = "Ruta no válida"
        elif not d.is_file():
            r["mensaje"] = "«%s» ya no está donde se movió" % d.name
        elif o.exists():
            r["mensaje"] = "Ya hay otro «%s» en el origen" % o.name
        else:
            try:
                o.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(d), str(o))
                r.update(ok=True, mensaje="Regresó")
                if o.suffix.lower() == ".3mf":
                    migrar_datos(carpeta, _rel(carpeta, d), _rel(carpeta, o))
            except Exception as e:
                r["mensaje"] = str(e)
        resultados.append(r)
    return resultados


def crear_subcarpeta(carpeta: Path, nombre):
    """Crea una subcarpeta de producto dentro de Cargados (primer nivel).
    Devuelve (ok, mensaje, ruta_relativa)."""
    nombre = (nombre if isinstance(nombre, str) else "").strip()
    if (not nombre or len(nombre) > 80 or RE_NOMBRE_PROHIBIDO.search(nombre)
            or nombre.startswith(("_", ".")) or _es_carpeta_etapa(nombre)):
        return (False, "Ese nombre no se puede usar", None)
    ruta = carpeta.resolve() / nombre
    if ruta.exists():
        return (False, "Ya existe «%s»" % nombre, None)
    try:
        ruta.mkdir()
    except Exception as e:
        return (False, str(e), None)
    return (True, "Subcarpeta «%s» creada" % nombre, nombre)



# ----------------------------------------------------------
#  COSTOS: FILAMENTO, PAQUETERÍA Y RETORNO DE INVERSIÓN
# ----------------------------------------------------------
def _num(valor, defecto=0.0, minimo=0.0):
    """Número usable o el de respaldo: lo que llega del navegador viene como
    texto y a veces vacío."""
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return defecto
    if n != n or n in (float("inf"), float("-inf")):
        return defecto
    return max(minimo, n)


def _num_opcional(valor, defecto):
    if valor is None or valor == "":
        return defecto
    return round(_num(valor, defecto), 2)


def costo_unitario(elemento):
    """Lo que cuesta UNA pieza del elemento: la última compra dividida entre
    las unidades que traía esa compra."""
    unidades = _num(elemento.get("unidades"), 1.0)
    if unidades <= 0:
        unidades = 1.0
    return _num(elemento.get("costo_compra")) / unidades


def total_paquete(paquete):
    """Costo de mandar un pedido con ese paquete: la suma de sus elementos."""
    return round(sum(costo_unitario(e) for e in (paquete.get("elementos") or [])), 2)


def _normalizar_elemento(e):
    if not isinstance(e, dict):
        return None
    nombre = str(e.get("nombre", "")).strip()[:60]
    if not nombre:
        return None
    unidades = _num(e.get("unidades"), 1.0)
    if unidades <= 0:
        unidades = 1.0
    return {"nombre": nombre,
            "costo_compra": round(_num(e.get("costo_compra")), 4),
            "unidades": round(unidades, 4)}


def _normalizar_paquete(p):
    if not isinstance(p, dict):
        return None
    elementos = [x for x in (_normalizar_elemento(e)
                             for e in (p.get("elementos") or [])) if x]
    limpio = {"nombre": str(p.get("nombre", "")).strip()[:60] or "Paquetería",
              "elementos": elementos}
    limpio["total"] = total_paquete(limpio)
    return limpio


def normalizar_config(data):
    """Deja la configuración con la forma que espera la galería, venga de
    donde venga: del archivo, del navegador o de ningún lado todavía."""
    data = data if isinstance(data, dict) else {}
    paquetes = [x for x in (_normalizar_paquete(p)
                            for p in (data.get("paquetes") or [])) if x]
    if not paquetes:
        paquetes = [_normalizar_paquete(p) for p in PAQUETES_DEFECTO]
    paquetes = paquetes[:6]

    try:
        activo = int(data.get("paquete_activo"))
    except (TypeError, ValueError):
        activo = 0
    if not -1 <= activo < len(paquetes):
        activo = 0

    precio_kg = _num_opcional(data.get("precio_kg"), None)
    if precio_kg is not None and precio_kg <= 0:
        precio_kg = None

    return {
        "precio_kg": precio_kg,
        "utilidad_objetivo": max(0.0, _num_opcional(data.get("utilidad_objetivo"), 0.0)),
        "paquete_activo": activo,
        "paquetes": paquetes,
    }


# Los archivos de ajustes se leen y se reescriben enteros. El servidor
# atiende varias peticiones a la vez, así que sin candado dos guardados
# simultáneos se pisan: el segundo escribe encima de lo que leyó antes.
_CANDADO = threading.Lock()


def cargar_config(carpeta: Path):
    ruta = carpeta / NOMBRE_ARCHIVO_COSTOS
    datos = {}
    if ruta.exists():
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except Exception:
            datos = {}
    return normalizar_config(datos)


def guardar_config(carpeta: Path, data):
    """Guarda los ajustes de costos ya normalizados. Devuelve (ok, config)."""
    cfg = normalizar_config(data)
    try:
        with _CANDADO:
            (carpeta / NOMBRE_ARCHIVO_COSTOS).write_text(
                json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        return True, cfg
    except Exception:
        return False, cfg


# ----------------------------------------------------------
#  CIERRE DEL MES (ventas y gastos generales)
# ----------------------------------------------------------
def _normalizar_gasto(g):
    """Un renglón de gasto del mes: publicidad, luz, renta, un rollo de
    filamento... lo que no se reparte pieza por pieza."""
    if not isinstance(g, dict):
        return None
    concepto = str(g.get("concepto", "")).strip()[:60]
    monto = round(_num(g.get("monto")), 2)
    if not concepto:
        # un renglón a medio escribir no es un gasto, pero si ya trae dinero
        # no se tira: se guarda con un nombre provisional
        if monto <= 0:
            return None
        concepto = "Sin concepto"
    # la publicidad se separa del resto porque es el único gasto que se
    # decide venta a venta: de ahí sale el ROAS
    tipo = "publicidad" if g.get("tipo") == "publicidad" else "general"
    return {"concepto": concepto, "monto": monto, "tipo": tipo}


def _normalizar_venta(v):
    """Una venta del mes. El retorno y el costo se guardan tal como estaban
    el día de la venta: si mañana sube el filamento, el mes cerrado no se
    mueve."""
    if not isinstance(v, dict):
        return None
    unidades = _num(v.get("unidades"), 1.0)
    if unidades <= 0:
        unidades = 1.0
    archivo = str(v.get("archivo", "")).strip()[:300]
    return {"archivo": archivo,
            "nombre": str(v.get("nombre", "")).strip()[:120] or "Sin diseño",
            "unidades": round(unidades, 2),
            "retorno": round(_num(v.get("retorno")), 2),
            "costo": round(_num(v.get("costo")), 2),
            # lo que pagó el comprador: es la base con la que las
            # plataformas reportan el ROAS de sus anuncios
            "publicado": round(_num(v.get("publicado")), 2)}


def normalizar_mes(datos):
    datos = datos if isinstance(datos, dict) else {}
    gastos = [x for x in (_normalizar_gasto(g)
                          for g in (datos.get("gastos") or [])) if x]
    ventas = [x for x in (_normalizar_venta(v)
                          for v in (datos.get("ventas") or [])) if x]
    return {"gastos": gastos[:200], "ventas": ventas[:1000]}


def cargar_negocio(carpeta: Path):
    ruta = carpeta / NOMBRE_ARCHIVO_NEGOCIO
    if not ruta.exists():
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(datos, dict):
        return {}
    return {mes: normalizar_mes(d) for mes, d in datos.items()
            if RE_MES.match(str(mes))}


def guardar_mes(carpeta: Path, mes: str, datos):
    """Reescribe un solo mes y deja los demás como estaban. Devuelve
    (ok, mes_guardado)."""
    if not RE_MES.match(str(mes or "")):
        return False, None
    limpio = normalizar_mes(datos)
    try:
        with _CANDADO:
            todo = cargar_negocio(carpeta)
            if limpio["gastos"] or limpio["ventas"]:
                todo[mes] = limpio
            else:
                todo.pop(mes, None)       # mes vacío: no ensucia el archivo
            (carpeta / NOMBRE_ARCHIVO_NEGOCIO).write_text(
                json.dumps(todo, ensure_ascii=False, indent=2), encoding="utf-8")
        return True, limpio
    except Exception:
        return False, limpio


# ----------------------------------------------------------
#  DATOS DE CADA DISEÑO (MercadoLibre, peso y costos a mano)
# ----------------------------------------------------------
def cargar_ml(carpeta: Path):
    """Lee el archivo con los links y precios de venta de MercadoLibre.
    Vive junto a los diseños, uno por carpeta; si no existe, no hay nada
    que vincular todavía."""
    ruta = carpeta / NOMBRE_ARCHIVO_ML
    if not ruta.exists():
        return {}
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return {}


def guardar_ml(carpeta: Path, datos):
    try:
        ruta = carpeta / NOMBRE_ARCHIVO_ML
        ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


# Campos que un diseño puede guardar a mano. 'peso_g' y 'costo_pieza' pisan
# lo que trae el .3mf; 'retorno' es lo que te deposita MercadoLibre por una
# venta (si no se escribe, sale del precio de venta menos la comisión) y
# 'paquete' pisa la paquetería que trae el catálogo.
CAMPOS_NUMERICOS = ("precio_venta", "peso_g", "costo_pieza", "retorno",
                    "competencia")


def set_datos(carpeta: Path, archivo: str, campos):
    """Mezcla los campos que manda la galería con lo que ya estaba guardado
    de ese diseño. Un campo vacío borra lo que hubiera, para volver a lo
    automático. Devuelve (ok, entrada_guardada)."""
    with _CANDADO:
        return _set_datos(carpeta, archivo, campos)


def _set_datos(carpeta: Path, archivo: str, campos):
    datos = cargar_ml(carpeta)
    entrada = dict(datos.get(archivo) or {})

    for clave, valor in (campos or {}).items():
        if clave == "link":
            entrada["link"] = (str(valor).strip() or None) if valor else None
        elif clave == "paquete":
            # None = el paquete activo del catálogo, -1 = sin paquetería,
            # 0..n = ese paquete en concreto.
            try:
                indice = int(valor)
            except (TypeError, ValueError):
                indice = None
            entrada["paquete"] = indice if indice is not None and indice >= -1 else None
        elif clave in CAMPOS_NUMERICOS:
            if valor is None or valor == "":
                entrada[clave] = None
                continue
            try:
                n = round(float(valor), 4)
            except (TypeError, ValueError):
                continue
            # un peso, un precio o un retorno en 0 es un campo vacío
            # disfrazado: vuelve a lo automático
            entrada[clave] = n if n > 0 else None

    entrada = {k: v for k, v in entrada.items() if v is not None}
    if entrada:
        datos[archivo] = entrada
    else:
        datos.pop(archivo, None)
    return guardar_ml(carpeta, datos), entrada


def migrar_ml(carpeta: Path, viejo: str, nuevo: str):
    """Cuando un diseño se renombra o se mueve, su link/precio de venta lo
    sigue en vez de perderse."""
    if not viejo or viejo == nuevo:
        return
    datos = cargar_ml(carpeta)
    if viejo in datos:
        if nuevo:
            datos[nuevo] = datos.pop(viejo)
        else:
            datos.pop(viejo)
        guardar_ml(carpeta, datos)


def migrar_datos(carpeta: Path, viejo: str, nuevo: str):
    """Todo lo que la galería guarda de un diseño lo sigue cuando se
    renombra o se mueve: el link, el precio y el peso a mano (migrar_ml) y
    el «archivo» de sus ventas en el cierre de cada mes, que antes se
    quedaba apuntando al nombre viejo. Si se elimina (nuevo vacío), las
    ventas pasadas no se tocan: ya traen su nombre y sus cifras."""
    if not viejo or viejo == nuevo:
        return
    with _CANDADO:
        migrar_ml(carpeta, viejo, nuevo)
        if not nuevo:
            return
        meses = cargar_negocio(carpeta)
        cambio = False
        for mes in meses.values():
            for v in mes["ventas"]:
                if v["archivo"] == viejo:
                    v["archivo"] = nuevo
                    cambio = True
        if cambio:
            try:
                (carpeta / NOMBRE_ARCHIVO_NEGOCIO).write_text(
                    json.dumps(meses, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass


# ----------------------------------------------------------
#  ACCIONES EN LOTE
# ----------------------------------------------------------
def _lista_archivos(data):
    """Saca una lista limpia de rutas relativas del cuerpo de la petición."""
    archivos = data.get("archivos")
    if not isinstance(archivos, list):
        return []
    return [a for a in archivos if isinstance(a, str) and a.strip()]


def eliminar_varios(carpeta: Path, archivos):
    """Elimina varios .3mf. Devuelve una lista con el resultado de cada uno,
    para que la galería sepa cuáles quitar y cuáles fallaron."""
    return [dict(zip(("archivo", "ok", "mensaje"), (a,) + eliminar(carpeta, a)))
            for a in archivos]


def mover_varios(carpeta_descargas: Path, carpeta_destino: Path, archivos):
    """Mueve varios .3mf de Descargas a la carpeta de diseños."""
    resultados = []
    for a in archivos:
        ok, msg, final = mover_desde_descargas(carpeta_descargas, carpeta_destino, a)
        resultados.append({"archivo": a, "ok": ok,
                           "mensaje": msg, "nombre_final": final})
    return resultados


# ----------------------------------------------------------
#  ABRIR EN BAMBU STUDIO
# ----------------------------------------------------------
def _ruta_bambu():
    """Devuelve la ruta de Bambu Studio instalada, o None si no se encuentra."""
    for candidata in APPS_BAMBU.get(platform.system(), []):
        if Path(candidata).exists():
            return candidata
    return None


def abrir_en_bambu(carpeta: Path, archivo: str):
    """Abre un .3mf de 'carpeta' en Bambu Studio (o en la app por defecto
    del sistema si no se encuentra instalado). Devuelve (ok, mensaje)."""
    ruta = _resolver_relativo(carpeta, archivo)
    if ruta is None:
        return (False, "Ruta fuera de la carpeta")
    if ruta.suffix.lower() != ".3mf":
        return (False, "Solo se pueden abrir archivos .3mf")
    if not ruta.exists():
        return (False, "El archivo ya no existe")

    app = _ruta_bambu()
    sistema = platform.system()
    try:
        if sistema == "Darwin":
            cmd = ["open", "-a", app, str(ruta)] if app else ["open", str(ruta)]
            subprocess.run(cmd, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        elif sistema == "Windows":
            if app:
                subprocess.Popen([app, str(ruta)])
            else:
                os.startfile(str(ruta))  # noqa: F821  (solo existe en Windows)
        else:  # Linux
            cmd = [app, str(ruta)] if app else ["xdg-open", str(ruta)]
            subprocess.Popen(cmd,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError as e:
        detalle = (e.stderr or b"").decode("utf-8", "replace").strip()
        return (False, detalle or "No se pudo abrir el archivo")
    except FileNotFoundError:
        return (False, "No se encontró Bambu Studio ni una app por defecto")
    except Exception as e:
        return (False, str(e))

    return (True, "Abriendo en Bambu Studio" if app else "Abriendo con la app por defecto")


def nombre_app():
    """Etiqueta para los botones de la galería."""
    return "Bambu Studio" if _ruta_bambu() else "el visor del sistema"


# ----------------------------------------------------------
#  GENERADORES PARAMÉTRICOS
# ----------------------------------------------------------
def catalogo_generadores():
    """Lo que la pestaña «Crear» necesita para dibujarse sola: la lista de
    parámetros declarados y los valores de arranque de cada receta."""
    if not HAY_GENERADORES:
        return {"disponible": False, "error": ERROR_GENERADORES,
                "parametros": [], "disenos": []}
    return {
        "disponible": True,
        "parametros": gen_disenos.PARAMETROS,
        "disenos": [{"clave": d["clave"], "nombre": d["nombre"],
                     "descripcion": d["descripcion"], "carpeta": d["carpeta"],
                     "valores": gen_disenos.parametros_de(d["clave"])}
                    for d in gen_disenos.DISENOS],
    }


def _vista_pedida(data, p):
    """(giro, elevación) del render: la que mandó el navegador, o la que le
    toca al diseño si el usuario todavía no movió la vista."""
    v = data.get("vista")
    if isinstance(v, dict):
        try:
            return (float(v.get("giro", 0)) % 360.0,
                    max(2.0, min(88.0, float(v.get("elevacion", 30)))))
        except (TypeError, ValueError):
            pass
    return gen_render.camara(p)


def vista_previa(data):
    """Construye la malla y devuelve un render en borrador, sin tocar disco.

    La malla también va en borrador: el acabado se muestrea con grano grueso
    para que el deslizador siga siendo un deslizador. Lo que el borrador
    conserva —y es lo que hay que juzgar aquí— es que todas las estrías caigan
    iguales; el archivo que se guarda se construye en calidad final.
    """
    p = gen_disenos.normalizar(data.get("valores") or {})
    malla, info = gen_cuerpo.construir(p, calidad="borrador")
    vista = _vista_pedida(data, p)
    png = gen_render.render(malla.v, malla.t, tam=360, suavizado=1,
                            direccion=gen_render.vector_vista(*vista))
    # «piezas» trae las mallas en crudo: no viaja al navegador.
    datos = {k: v for k, v in info.items() if k != "piezas"}
    datos["n_piezas"] = len(info["piezas"])
    return {"ok": True, "datos": datos,
            "vista": {"giro": round(vista[0]), "elevacion": round(vista[1])},
            "png": "data:image/png;base64," + base64.b64encode(png).decode("ascii")}


# El muestrario: la misma pieza repetida en todas las plantas, para elegir
# viéndolas y no leyendo una lista. Las miniaturas se calculan con grano
# grueso porque lo que se juzga ahí es la silueta y no el acabado —de cerca
# ya está la vista previa grande—, y eso baja cada una de tres cuartos de
# segundo a un cuarto. El peso sale del mismo cálculo grueso: se midió contra
# la malla final en las catorce plantas de las dos recetas y no se separa más
# de un gramo, así que se enseña con «≈» y no como número firme.
MUESTRA = {"grano": 1.4, "segmentos": 200, "capas": 16}
MUESTRA_TAM = 200
# Picada: lo que se está eligiendo es la planta, y la planta se lee desde
# arriba. Bastante inclinada, eso sí, para que la pared siga contando.
MUESTRA_VISTA = (26, 46)


def muestra_planta(data):
    """Una casilla del muestrario: la pieza de hoy con otra planta puesta."""
    clave = data.get("contorno")
    if clave not in gen_disenos.CONTORNOS:
        return {"ok": False, "mensaje": "No conozco esa planta."}
    valores = dict(data.get("valores") or {})
    valores["contorno"] = clave
    valores.update(MUESTRA)
    p = gen_disenos.normalizar(valores)
    malla, info = gen_cuerpo.construir(p, calidad="borrador")
    png = gen_render.render(malla.v, malla.t, tam=MUESTRA_TAM, suavizado=1,
                            direccion=gen_render.vector_vista(*MUESTRA_VISTA))
    return {"ok": True, "contorno": clave, "gramos": info["gramos"],
            "ancho": info["ancho"], "fondo": info["fondo"], "alto": info["alto"],
            "ranuras": info["ranuras"], "cerrada": info["cerrada"],
            "avisos": info["avisos"],
            "png": "data:image/png;base64," + base64.b64encode(png).decode("ascii")}


def _nombre_libre(carpeta: Path, nombre: str):
    """Evita pisar un archivo que ya exista, igual que al mover desde Descargas."""
    if not (carpeta / (nombre + ".3mf")).exists():
        return nombre
    for i in range(2, 100):
        if not (carpeta / ("%s_%d.3mf" % (nombre, i))).exists():
            return "%s_%d" % (nombre, i)
    return "%s_%d" % (nombre, os.getpid())


def generar_diseno(carpeta_base: Path, data):
    clave = data.get("clave")
    if clave not in gen_disenos.POR_CLAVE:
        return False, "No conozco ese diseño.", None

    p = gen_disenos.normalizar(data.get("valores") or {})
    pedido = re.sub(r'[/\\:*?"<>|]', "", (data.get("nombre") or "").strip())
    nombre = pedido or gen_disenos.nombre_sugerido(clave, p)

    destino = carpeta_base / gen_disenos.POR_CLAVE[clave]["carpeta"]
    destino.mkdir(parents=True, exist_ok=True)
    final = _nombre_libre(destino, nombre)

    try:
        info, rutas = gen_crear.generar(clave, p, destino, final,
                                        vista=_vista_pedida(data, p))
    except Exception as e:
        return False, "No se pudo generar: %s" % e, None
    if not info["cerrada"]:
        return False, "La malla salió abierta; no se guardó nada útil.", None

    aviso = (" ⚠ " + info["avisos"][0]) if info["avisos"] else ""
    renombrado = "" if final == nombre else " (ya existía, se guardó como «%s»)" % final
    return True, "Guardado en %s · %s g%s%s" % (
        gen_disenos.POR_CLAVE[clave]["carpeta"], info["gramos"], renombrado, aviso), final


# ----------------------------------------------------------
#  PÁGINA HTML (galería)
# ----------------------------------------------------------
def pagina_html(carpeta: Path):
    return """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Catálogo 3D</title>
<!-- Fraunces y Manrope si hay internet; si no, las del sistema -->
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600&amp;family=Manrope:wght@400;500;600;700&amp;display=swap">
<style>
  :root{
    --bg:#F1EDE2; --lateral:#EAE4D6; --card:#FFFDF8; --ink:#1D1913; --ink2:#3B362E;
    --muted:#5F594F; --line:#E2D9C6; --line2:#D8CDB6; --suave:#EFE8DA; --hundido:#E6DFCF;
    --raya:#EEE7D8; --accent:#9E4A57; --rosa:#C97380; --rosa-claro:#F6E3E6;
    --ok:#2F6B4A; --mal:#A53B3B; --crema:#F6F2E9;
    --serif:Fraunces,Georgia,"Times New Roman",serif;
    --sans:Manrope,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 var(--sans)}
  button,input,select,textarea{font-family:inherit}
  :focus-visible{outline:2px solid var(--rosa);outline-offset:2px}
  .app{display:flex;min-height:100vh;align-items:stretch}

  /* ---- Barra lateral: sello, etapas, taller, negocio y ajustes ---- */
  .lateral{flex:0 0 232px;width:232px;position:sticky;top:0;height:100vh;overflow-y:auto;
           background:var(--lateral);border-right:1px solid var(--line);padding:24px 16px;
           display:flex;flex-direction:column;gap:22px}
  .marca{display:flex;align-items:center;gap:12px;padding:0 6px}
  .marca img{width:48px;height:48px;border-radius:50%;object-fit:cover;
             border:1px solid var(--line2);flex:none}
  .marca .txt{display:flex;flex-direction:column;flex:1;min-width:0}
  .marca .nom{font-family:var(--serif);font-size:20px;font-weight:600;line-height:1.1}
  .marca .lema{font-size:12px;color:var(--muted)}
  .btn-ajustes{display:none}
  .navs{display:flex;flex-direction:column;gap:22px}
  .grupo-nav{display:flex;flex-direction:column;gap:2px}
  .leyenda-nav{font-size:11px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;
               color:var(--muted);padding:0 12px 6px}
  .nav{display:flex;align-items:center;gap:10px;width:100%;padding:9px 12px;border:0;
       border-radius:10px;background:transparent;font-size:14px;font-weight:500;
       color:var(--ink2);cursor:pointer;text-align:left}
  .nav svg{flex:none;width:18px;height:18px}
  .nav .et{flex:1}
  .nav .n{font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
  .nav:hover{background:rgba(255,253,248,.6)}
  .nav.activo{background:var(--card);font-weight:700;color:var(--ink);
              box-shadow:0 1px 2px rgba(29,25,19,.08)}
  .nav.activo svg{color:var(--accent)}
  .ajustes{margin-top:auto;background:var(--crema);border:1px solid var(--line);
           border-radius:12px;padding:14px;display:flex;flex-direction:column;gap:10px}
  .ajustes .leyenda-nav{padding:0}
  .ajustes label{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)}
  .ajustes input,.ajustes select{font-size:14px;font-weight:600;color:var(--ink);
           border:1px solid var(--line2);border-radius:8px;padding:7px 10px;
           background:var(--card);width:100%;min-width:0}
  .paqsel{display:flex;gap:6px;align-items:stretch}
  .paqsel select{flex:1;padding:7px 8px;font-size:13px}
  .paqsel .btn{width:36px;padding:0;display:flex;align-items:center;justify-content:center}

  /* ---- Cabeza de cada vista ---- */
  main{flex:1;min-width:0;padding:32px 40px 48px}
  .cabeza{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-end;
          justify-content:space-between;margin-bottom:20px}
  .sobre{font-size:12px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;
         color:var(--accent)}
  h1{margin:2px 0 0;font-family:var(--serif);font-size:36px;font-weight:600;line-height:1.1}
  .sub{color:var(--muted);font-size:13px}
  .cabeza .desc{margin:4px 0 0;font-size:14px;color:var(--muted)}
  .cabeza .ruta{margin:2px 0 0;font-size:11.5px;color:#8C857A;word-break:break-all}
  .herramientas{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
  .buscador{display:flex;align-items:center;gap:8px;background:var(--card);
            border:1px solid var(--line2);border-radius:10px;padding:0 12px;height:42px;width:260px}
  .buscador:focus-within{border-color:var(--accent)}
  .buscador input{flex:1;min-width:0;border:0;background:transparent;font-size:14px;
                  font-weight:500;color:var(--ink);outline:none}
  .herramientas .btn{height:42px;padding:0 16px;border-radius:10px;font-weight:600;font-size:14px}
  .btn.icono{width:42px;padding:0;display:flex;align-items:center;justify-content:center}
  .filtro{display:inline-flex;flex-wrap:wrap;gap:6px;background:var(--hundido);padding:4px;
          border-radius:12px;margin:0 0 22px}
  .filtro button{border:0;border-radius:9px;padding:8px 16px;background:transparent;
                 color:var(--ink2);font-size:13px;font-weight:600;cursor:pointer}
  .filtro button[aria-pressed=true]{background:var(--ink);color:var(--crema)}
  .tabs{display:flex;gap:6px}
  .tab{border:1px solid var(--line2);background:var(--card);border-radius:999px;padding:6px 14px;
       font-size:13px;cursor:pointer;color:var(--muted)}
  .tab.activo{background:var(--ink);color:var(--crema);border-color:var(--ink)}

  /* ---- Botones ---- */
  .btn{border:1px solid var(--line2);background:var(--card);border-radius:8px;padding:6px 10px;
       font-size:13px;cursor:pointer;color:var(--ink);white-space:nowrap;flex-shrink:0}
  .btn:hover{border-color:var(--ink)}
  .btn.del{color:var(--mal);padding:6px 9px}
  .btn.del:hover{border-color:var(--mal);background:#fbeaea}
  .btn.principal{background:var(--ink);color:var(--crema);border-color:var(--ink);font-weight:700}
  .btn.principal:hover{background:var(--accent);border-color:var(--accent)}
  .btn.abrir{width:100%;text-align:center;font-weight:600}
  .btn.abrir:hover{background:var(--ink);color:var(--crema);border-color:var(--ink)}
  .btn:disabled{opacity:.45;cursor:not-allowed}

  /* ---- Tarjeta ---- */
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(232px,1fr));gap:20px}
  .card{position:relative;background:var(--card);border:1px solid var(--line);border-radius:14px;
        display:flex;flex-direction:column;box-shadow:0 1px 2px rgba(29,25,19,.04);
        transition:box-shadow .12s ease}
  .card:hover{box-shadow:0 8px 24px rgba(29,25,19,.08)}
  .card.sel{border-color:var(--ink);box-shadow:0 0 0 1px var(--ink)}
  .thumb{position:relative;aspect-ratio:1/1;background:var(--suave);border-radius:13px 13px 0 0;
         overflow:hidden;display:flex;align-items:center;justify-content:center;cursor:pointer}
  .thumb img{width:100%;height:100%;object-fit:cover;display:block}
  .thumb .noimg{color:var(--muted);font-size:13px}
  .thumb .abrir-capa{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
         background:rgba(29,25,19,.42);color:var(--crema);font-size:13px;font-weight:700;
         opacity:0;transition:opacity .15s}
  .thumb:hover .abrir-capa{opacity:1}
  .selbox{position:absolute;top:10px;left:10px;z-index:2;width:30px;height:30px;border-radius:8px;
          background:rgba(255,253,248,.92);display:flex;align-items:center;justify-content:center;
          cursor:pointer}
  .selbox input{width:16px;height:16px;margin:0;cursor:pointer;accent-color:var(--ink)}
  .menu-btn{position:absolute;top:10px;right:10px;z-index:2;width:32px;height:30px;border:0;
            border-radius:8px;background:rgba(255,253,248,.92);color:var(--ink);cursor:pointer;
            display:flex;align-items:center;justify-content:center}
  .menu-btn:hover,.menu-btn[aria-expanded=true]{background:var(--card);
            box-shadow:0 1px 4px rgba(29,25,19,.18)}
  .insignia{position:absolute;left:10px;bottom:10px;z-index:2;background:var(--ink);
            color:var(--crema);font-size:12px;font-weight:700;padding:4px 9px;border-radius:999px}
  .body{padding:12px 14px 14px;display:flex;flex-direction:column;gap:10px}
  .titulo-t{display:flex;flex-direction:column;gap:1px;min-width:0}
  .titulo-t .nom{font-size:15px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .titulo-t .donde{font-size:12px;color:var(--muted);white-space:nowrap;overflow:hidden;
                   text-overflow:ellipsis}
  .renombre{display:flex;gap:6px;align-items:center}
  .renombre input{flex:1;min-width:0;border:1px solid var(--accent);border-radius:8px;
                  padding:5px 8px;font-size:14px;font-weight:700;background:#fff;color:var(--ink);outline:none}
  .renombre .btn{padding:5px 9px}
  .fila{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px}
  .fila .c{display:flex;flex-direction:column;min-width:0}
  .fila .e{font-size:11px;color:var(--muted)}
  .fila .v{font-size:13px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
           font-variant-numeric:tabular-nums}
  .fila .v.gana{color:var(--ok)}
  .fila .v.pierde{color:var(--mal)}
  .falta{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
  .etq-falta{background:var(--rosa-claro);color:#8A3E4B;font-size:12px;font-weight:700;
             padding:3px 9px;border-radius:999px}
  .falta .que{font-size:12px;color:var(--muted)}
  .fila-plana{border-top:1px solid var(--raya);padding-top:10px}
  details.costos{border-top:1px solid var(--raya);padding-top:6px}
  details.costos summary{cursor:pointer;list-style:none;user-select:none;border-radius:8px;
                         margin:0 -6px;padding:4px 6px}
  details.costos summary::-webkit-details-marker{display:none}
  details.costos summary:hover{background:var(--crema)}
  details.costos[open] summary{background:var(--crema)}

  /* ---- Menú ⋯ de la tarjeta ---- */
  .menu{position:fixed;z-index:40;width:236px;background:var(--card);border:1px solid var(--line);
        border-radius:12px;box-shadow:0 12px 32px rgba(29,25,19,.16);padding:6px;
        display:none;flex-direction:column}
  .menu.show{display:flex}
  .menu button,.menu a{display:block;text-align:left;border:0;background:transparent;
        padding:9px 10px;border-radius:8px;font-size:14px;font-weight:500;color:var(--ink);
        cursor:pointer;text-decoration:none}
  .menu button:hover,.menu a:hover,.menu button:focus-visible,.menu a:focus-visible{
        background:var(--bg);outline:none}
  .menu .sep{height:1px;background:var(--raya);margin:4px 6px}
  .menu .peligro{color:var(--mal);font-weight:600}

  /* ---- Selección y avisos ---- */
  .barra{position:fixed;bottom:20px;left:50%;transform:translateX(-50%) translateY(80px);
         background:var(--ink);color:var(--crema);border-radius:14px;padding:10px 14px;
         display:flex;gap:10px;align-items:center;font-size:14px;z-index:20;
         box-shadow:0 12px 32px rgba(29,25,19,.3);opacity:0;pointer-events:none;
         transition:opacity .18s,transform .18s;flex-wrap:wrap;max-width:92vw}
  .barra.show{opacity:1;transform:translateX(-50%) translateY(0);pointer-events:auto}
  .barra b{font-weight:700}
  .barra .btn{background:transparent;color:var(--crema);border-color:rgba(246,242,233,.35)}
  .barra .btn:hover{background:rgba(246,242,233,.14);border-color:var(--crema)}
  .barra .btn.peligro{border-color:rgba(255,150,150,.5);color:#ffb4b4}
  .barra .btn.peligro:hover{background:var(--mal);color:#fff;border-color:var(--mal)}
  .barra .btn.mover{background:var(--crema);color:var(--ink);border-color:var(--crema);font-weight:700}
  .barra .btn.mover:hover{background:var(--rosa);border-color:var(--rosa);color:var(--ink)}
  .toast{position:fixed;bottom:24px;left:50%;transform:translateX(-50%) translateY(40px);
         background:var(--ink);color:var(--crema);padding:10px 18px;border-radius:14px;font-size:14px;
         font-weight:600;box-shadow:0 12px 32px rgba(29,25,19,.3);
         opacity:0;transition:.25s;pointer-events:none;z-index:50;max-width:92vw}
  .toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
  .toast.conaccion.show{pointer-events:auto;display:flex;gap:14px;align-items:center;
                        padding:8px 8px 8px 18px}
  .toast .accion{background:var(--crema);color:var(--ink);border:0;border-radius:10px;
                 padding:8px 16px;font-weight:700;font-size:14px;cursor:pointer}
  body.conbarra .toast{bottom:96px}
  .empty{text-align:center;color:var(--muted);padding:80px 20px}

  /* ---- Diálogo «Mover a…» ---- */
  .modal .caja.angosta{max-width:500px}
  .grupo-dest{margin:0 0 16px}
  .leyenda{font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;
           color:var(--muted);margin-bottom:8px}
  .dest-etapas{display:flex;flex-direction:column;gap:6px}
  .dest{display:flex;align-items:center;gap:12px;padding:10px 14px;background:#fff;
        border:1px solid var(--line);border-radius:12px;cursor:pointer;font-weight:600;font-size:14px}
  .dest input{accent-color:var(--ink);width:17px;height:17px;margin:0}
  .dest .nota{display:block;font-size:12px;color:var(--muted);font-weight:400}
  .dest .n{margin-left:auto;font-size:12px;color:var(--muted);font-weight:400}
  .dest.elegido{border:2px solid var(--ink);padding:9px 13px;background:var(--crema)}
  .dest.no{opacity:.45;cursor:not-allowed}
  .dest-sub{display:flex;flex-wrap:wrap;gap:8px}
  .chip-dest{border:1px solid var(--line2);background:#fff;border-radius:999px;
             padding:7px 12px;font-size:13px;cursor:pointer;color:var(--ink)}
  .chip-dest.elegido{background:var(--ink);color:var(--crema);border-color:var(--ink)}
  .chip-dest:disabled{background:var(--hundido);color:var(--muted);cursor:default;border-color:transparent}
  .chip-dest.nueva{border-style:dashed;border-color:var(--accent);color:var(--accent);
                   background:transparent;font-weight:600}

  /* ---- Chips (Crear) y panel de costos de la tarjeta ---- */
  .meta{display:flex;gap:8px;flex-wrap:wrap}
  .chip{font-size:12px;background:var(--suave);color:#5b564d;padding:3px 9px;border-radius:999px}
  .chip.peso{background:#e4efe7;color:#2f5e43}
  .chip.costo{background:var(--rosa-claro);color:#8A3E4B;font-weight:600}
  .chip.mat{background:#eae6f0;color:#5b4c78}
  .chip.warn{background:#fbeaea;color:var(--mal)}
  .chip.folder{background:#eef1f5;color:#4a5b73}
  .chip.precio{background:#e9eef6;color:#3c5680;font-weight:600}
  .chip.manual{background:#f3ecdd;color:#7a6320}
  .cgrid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px}
  .cgrid label{display:flex;flex-direction:column;gap:3px;font-size:10.5px;
               color:var(--muted);text-transform:uppercase;letter-spacing:.4px}
  .cgrid input,.cgrid select{border:1px solid var(--line2);border-radius:8px;
               padding:5px 7px;font-size:13.5px;background:#fff;color:var(--ink);
               width:100%;text-transform:none;letter-spacing:0}
  .cgrid input:focus,.cgrid select:focus{border-color:var(--accent);outline:none}
  .cgrid .ancho{grid-column:1 / -1}
  .resumen{margin-top:10px;display:flex;flex-direction:column;gap:3px;font-size:13px}
  .resumen .linea{display:flex;justify-content:space-between;gap:10px;
                  color:var(--muted);font-variant-numeric:tabular-nums}
  .resumen .linea b{color:var(--ink);font-weight:600}
  .resumen .linea.fuerte{color:var(--ink);border-top:1px dashed var(--line);
                         padding-top:4px;margin-top:2px}
  .resumen .linea.gana b{color:var(--ok);font-size:15px}
  .resumen .linea.pierde b{color:var(--mal);font-size:15px}

  /* ---- Editor de paquetería ---- */
  .modal{position:fixed;inset:0;background:rgba(29,25,19,.45);z-index:30;
         display:none;align-items:flex-start;justify-content:center;padding:40px 16px;
         overflow:auto}
  .modal.show{display:flex}
  .modal .caja{background:var(--card);border-radius:18px;padding:22px;width:100%;
               max-width:720px;box-shadow:0 20px 50px rgba(0,0,0,.22)}
  .modal h2{margin:0 0 4px;font-family:var(--serif);font-size:24px;font-weight:600}
  .modal .hint{margin:0 0 16px;font-size:13px;color:var(--muted)}
  .modal .tabs{margin-bottom:14px;flex-wrap:wrap}
  .modal .nombrepaq{width:100%;border:1px solid var(--line);border-radius:8px;
                    padding:7px 10px;font-size:14px;font-weight:600;background:#fff;
                    color:var(--ink);margin-bottom:12px}
  table.paq{width:100%;border-collapse:collapse;font-size:13px}
  table.paq th{text-align:left;font-size:10.5px;text-transform:uppercase;
               letter-spacing:.4px;color:var(--muted);font-weight:600;
               padding:0 6px 6px 0}
  table.paq td{padding:3px 6px 3px 0;vertical-align:middle}
  table.paq input{width:100%;border:1px solid var(--line);border-radius:8px;
                  padding:5px 7px;font-size:13.5px;background:#fff;color:var(--ink)}
  table.paq input:focus{border-color:var(--accent);outline:none}
  table.paq td.unit{font-variant-numeric:tabular-nums;font-weight:600;
                    white-space:nowrap;color:var(--ok)}
  table.paq td.quita{width:34px}
  .paqpie{display:flex;justify-content:space-between;align-items:center;
          gap:10px;margin-top:14px;flex-wrap:wrap}
  .paqtotal{font-size:15px;font-weight:600}
  .paqtotal span{color:var(--muted);font-weight:400;font-size:13px}
  .modal .acciones{display:flex;gap:8px;justify-content:flex-end;margin-top:16px}
  .btn.principal{background:var(--ink);color:#fff;border-color:var(--ink);font-weight:600}
  .btn.principal:hover{background:var(--accent);border-color:var(--accent);color:#fff}
  @media(max-width:620px){ .cgrid{grid-template-columns:1fr} }

  /* ---- Pestaña Mi negocio ---- */
  .mescab{display:flex;gap:10px;align-items:center;margin-bottom:18px;flex-wrap:wrap}
  .mescab input[type=month]{border:1px solid var(--line);border-radius:10px;padding:7px 10px;
        font-size:15px;font-weight:600;background:var(--card);color:var(--ink)}
  .mescab .btn{padding:7px 12px;font-size:15px;line-height:1}
  .negcols{display:grid;grid-template-columns:1.45fr 1fr;gap:20px;align-items:start}
  .tablacaja{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px}
  .tablacaja h3{margin:0 0 4px;font-size:14px}
  .tablacaja .pista{margin:0 0 12px;font-size:12.5px;color:var(--muted)}
  .tablacaja table{width:100%;border-collapse:collapse;font-size:13px}
  .tablacaja th{text-align:left;font-size:10.5px;text-transform:uppercase;letter-spacing:.4px;
                color:var(--muted);font-weight:600;padding:0 6px 6px 0}
  .tablacaja td{padding:3px 6px 3px 0;vertical-align:middle}
  .tablacaja input,.tablacaja select{width:100%;border:1px solid var(--line);border-radius:8px;
                padding:5px 7px;font-size:13.5px;background:#fff;color:var(--ink)}
  .tablacaja input:focus,.tablacaja select:focus{border-color:var(--accent);outline:none}
  .tablacaja td.nums{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap;
                     text-align:right}
  .tablacaja td.quita{width:34px}
  .tablacaja .vacio{color:var(--muted);padding:10px 0;font-size:13px}
  .tablacaja .masbtn{margin-top:12px}
  .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;
        margin-top:22px}
  .kpi{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:13px 15px}
  .kpi .et{font-size:10.5px;text-transform:uppercase;letter-spacing:.5px;color:var(--muted)}
  .kpi .n{font-size:21px;font-weight:600;margin-top:5px;font-variant-numeric:tabular-nums}
  .kpi .pie{font-size:12px;color:var(--muted);margin-top:3px}
  .kpi.fuerte{border-color:var(--ink)}
  .kpi.bien .n{color:var(--ok)}
  .kpi.mal .n{color:#a53b3b}
  .ranking{background:var(--card);border:1px solid var(--line);border-radius:16px;
           padding:16px;margin-top:20px}
  .ranking h3{margin:0 0 12px;font-size:14px}
  .rfila{display:grid;grid-template-columns:minmax(90px,1.1fr) 2fr auto;gap:12px;
         align-items:center;font-size:13px;margin-bottom:8px}
  .rfila .nom{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .rfila .val{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}
  .barrita{height:10px;background:var(--suave);border-radius:6px;overflow:hidden}
  .barrita i{display:block;height:100%;background:var(--ok);border-radius:6px}
  .barrita i.mal{background:#c9736f}
  .analisis{background:var(--card);border:1px solid var(--line);border-radius:16px;
            padding:16px;margin-top:20px}
  .preciocab{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin-bottom:6px}
  .preciocab h3{margin:0;font-size:14px}
  .preciocab label{font-size:11px;color:var(--muted);text-transform:uppercase;
                   letter-spacing:.5px;display:flex;align-items:center;gap:8px;
                   margin-left:auto}
  .preciocab input{width:110px;border:1px solid var(--line);border-radius:8px;
                   padding:5px 8px;font-size:13.5px;background:#fff;color:var(--ink);
                   text-transform:none;letter-spacing:0}
  .analisis .pista{margin:0 0 12px;font-size:12.5px;color:var(--muted)}
  table.precios{width:100%;border-collapse:collapse;font-size:13px}
  table.precios th{text-align:right;font-size:10.5px;text-transform:uppercase;
                   letter-spacing:.4px;color:var(--muted);font-weight:600;
                   padding:0 0 7px 10px;white-space:nowrap}
  table.precios th:first-child,table.precios td:first-child{text-align:left;padding-left:0}
  table.precios td{text-align:right;padding:6px 0 6px 10px;
                   font-variant-numeric:tabular-nums;white-space:nowrap;
                   border-top:1px solid var(--line)}
  table.precios td.nom{max-width:190px;overflow:hidden;text-overflow:ellipsis;
                       white-space:nowrap;font-weight:600}
  table.precios td.dic{text-align:left;white-space:normal;color:var(--muted);
                       font-size:12.5px;min-width:150px}
  table.precios td.dic b{font-weight:600}
  table.precios .ojo b{color:#8a6420}
  table.precios .mal b{color:#a53b3b}
  table.precios .bien b{color:var(--ok)}
  table.precios tr.flojo td{opacity:.55}
  .roas{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
        gap:12px;margin:2px 0 18px}
  @media(max-width:900px){ .negcols{grid-template-columns:1fr} }

  /* ---- Pestaña Crear ---- */
  .crear{display:grid;grid-template-columns:330px 1fr;gap:24px;align-items:start}
  .panelp{background:var(--card);border:1px solid var(--line);border-radius:16px;
          padding:16px;display:flex;flex-direction:column;gap:16px;
          position:sticky;top:24px;max-height:calc(100vh - 48px);overflow:auto}
  .grupo{display:flex;flex-direction:column;gap:11px}
  .grupo h3{margin:0;font-size:11px;text-transform:uppercase;letter-spacing:.6px;
            color:var(--muted);border-top:1px solid var(--line);padding-top:13px}
  .par{display:flex;flex-direction:column;gap:4px}
  .par .fila{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
  .par label{font-size:13px}
  .par .val{font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
  .par input[type=range]{width:100%;accent-color:var(--accent);margin:0}
  .par select{border:1px solid var(--line);border-radius:8px;padding:6px 8px;
              font-size:14px;background:#fff;color:var(--ink);width:100%}
  .vistaprev{background:var(--card);border:1px solid var(--line);border-radius:16px;
             padding:18px;display:flex;flex-direction:column;gap:14px}
  .lienzo{position:relative;background:var(--suave);border-radius:12px;overflow:hidden;
          aspect-ratio:1/1;width:100%;max-width:460px;margin:0 auto}
  .lienzo img{width:100%;height:100%;object-fit:contain;display:block}
  .lienzo .cargando{position:absolute;inset:0;display:flex;align-items:center;
                    justify-content:center;background:rgba(239,234,226,.72);
                    font-size:13px;color:var(--muted);opacity:0;transition:opacity .15s}
  .lienzo.trabajando .cargando{opacity:1}
  .vistactrl{display:flex;align-items:center;gap:10px;max-width:460px;
             margin:0 auto;width:100%}
  .vistactrl label{font-size:11px;color:var(--muted);text-transform:uppercase;
                   letter-spacing:.5px;white-space:nowrap}
  .vistactrl input[type=range]{flex:1;min-width:0;accent-color:var(--accent);margin:0}
  .vistactrl .btn{padding:4px 9px;line-height:1.2}
  .guardar{display:flex;gap:8px}
  .guardar input{flex:1;min-width:0;border:1px solid var(--line);border-radius:8px;
                 padding:8px 10px;font-size:14px;background:#fff;color:var(--ink)}
  .aviso{font-size:12.5px;background:#fbf3e6;color:#8a6420;padding:7px 10px;
         border-radius:8px;margin-bottom:6px}
  /* ---- Muestrario de plantas ---- */
  .btn.muestra{width:100%;text-align:center;margin-top:5px;border-color:var(--accent);
               color:var(--accent);font-weight:600}
  .btn.muestra:hover{background:var(--accent);color:#fff}
  .modal .caja.ancha{max-width:1060px}
  .rejilla{display:grid;gap:12px;
           grid-template-columns:repeat(auto-fill,minmax(148px,1fr))}
  .forma{border:1px solid var(--line);border-radius:12px;background:#fff;padding:8px;
         cursor:pointer;display:flex;flex-direction:column;gap:5px;text-align:left;
         font:inherit;color:inherit}
  .forma:hover{border-color:var(--accent)}
  .forma.puesta{border-color:var(--ink);box-shadow:inset 0 0 0 1px var(--ink)}
  .forma .lam{background:var(--suave);border-radius:8px;aspect-ratio:1/1;overflow:hidden;
              display:flex;align-items:center;justify-content:center}
  .forma .lam img{width:100%;height:100%;object-fit:contain;display:block}
  .forma .lam span{font-size:11px;color:var(--muted);text-align:center;padding:0 6px}
  .forma b{font-size:13px;font-weight:600;line-height:1.25}
  .forma .g{font-size:11.5px;color:var(--muted);font-variant-numeric:tabular-nums}
  .forma .g.warn{color:#8a6420}
  @media(max-width:900px){
    .crear{grid-template-columns:1fr}
    .panelp{position:static;max-height:none}
  }
  /* ---- Pestaña Finanzas ---- */
  .fin-cab{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:16px}
  .mesnav{display:flex;align-items:center;background:var(--card);border:1px solid var(--line2);
          border-radius:10px;height:42px}
  .mesnav button{width:40px;height:40px;border:0;background:transparent;cursor:pointer;
                 font-size:18px;font-weight:700;color:var(--ink);border-radius:10px}
  .mesnav button:hover{background:var(--crema)}
  .mesnav span{font-size:14px;font-weight:700;padding:0 6px;min-width:150px;text-align:center}
  .fin-tarjetas{display:flex;flex-wrap:wrap;gap:16px;margin-bottom:16px}
  .fin-t{flex:1 1 220px;min-width:0;background:var(--card);border:1px solid var(--line);
         border-radius:14px;padding:18px 20px;display:flex;flex-direction:column;gap:4px}
  .fin-t.ancha{flex:2 1 380px;gap:10px}
  .fin-t .et{font-size:13px;color:var(--muted);font-weight:600}
  .fin-t .grande{font-family:var(--serif);font-size:38px;font-weight:600;line-height:1.1;
                 font-variant-numeric:tabular-nums}
  .fin-t .pie{font-size:13px;color:var(--muted)}
  .barras-cat{display:flex;flex-direction:column;gap:10px}
  .barra-cat{display:grid;grid-template-columns:minmax(90px,170px) minmax(0,1fr) auto;gap:12px;
             align-items:center;font-size:13px}
  .barra-cat .nom{font-weight:600}
  .barra-cat .riel{height:10px;background:var(--raya);border-radius:999px;overflow:hidden}
  .barra-cat .riel i{display:block;height:100%;background:var(--rosa);border-radius:999px}
  .barra-cat b{font-variant-numeric:tabular-nums;text-align:right}
  .fin-cols{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start}
  .fin-form{flex:1 1 360px;min-width:0;background:var(--card);border:1px solid var(--line);
            border-radius:14px;padding:20px;display:flex;flex-direction:column;gap:16px}
  .fin-form.editando{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
  .fin-form.encima{border-color:var(--accent);border-style:dashed}
  .fin-form h2,.fin-lista h2{margin:0;font-family:var(--serif);font-size:22px;font-weight:600}
  .campo{display:flex;flex-direction:column;gap:6px;font-size:12px;font-weight:700;
         color:var(--muted);min-width:0}
  .campo input,.campo select{font-size:14px;font-weight:500;color:var(--ink);
         border:1px solid var(--line2);border-radius:10px;padding:10px 12px;
         background:var(--card);min-width:0;width:100%}
  .campo input:focus,.campo select:focus{border-color:var(--accent);outline:none}
  .campo [aria-invalid=true]{border-color:var(--mal);background:#fdf3f3}
  .campo .err{color:var(--mal);font-weight:600;font-size:12px}
  .campo .err:empty{display:none}
  .chips{display:flex;flex-wrap:wrap;gap:6px}
  .chips button{padding:8px 12px;border-radius:999px;border:1px solid var(--line2);
                background:var(--card);color:var(--ink);font-size:13px;font-weight:600;cursor:pointer}
  .chips button[aria-pressed=true]{background:var(--ink);border-color:var(--ink);
                                   color:var(--crema);font-weight:700}
  .fin-tres{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
  .conunidad{display:flex;border:1px solid var(--line2);border-radius:10px;
             background:var(--card);overflow:hidden}
  .conunidad:focus-within{border-color:var(--accent)}
  .campo .conunidad input{border:0;border-radius:0}
  .campo .conunidad select{width:auto;flex:none;border:0;border-radius:0;
             background:var(--raya);font-weight:700;padding:0 6px}
  .campo .conunidad input[aria-invalid=true]{background:#fdf3f3}
  .porkg{display:flex;align-items:center;gap:10px;background:var(--rosa-claro);
         border-radius:10px;padding:10px 12px;color:#6E2F3A;font-size:13px}
  .porkg b{font-size:15px}
  .fin-fila{display:flex;flex-wrap:wrap;gap:10px;align-items:stretch}
  .chk{display:flex;align-items:center;gap:10px;padding:0 14px;min-height:46px;
       border:1px solid var(--line2);border-radius:10px;font-size:14px;font-weight:600;
       cursor:pointer;background:var(--card)}
  .chk input{width:18px;height:18px;margin:0;accent-color:var(--ink)}
  .adjuntar{flex:1 1 200px;min-width:0;display:flex;align-items:center;justify-content:center;
            gap:8px;min-height:46px;border:1px dashed #B9AC92;border-radius:10px;
            background:var(--crema);font-size:14px;font-weight:600;color:var(--ink2);
            cursor:pointer;padding:6px 12px;text-align:center}
  .adjuntar svg{width:18px;height:18px;flex:none}
  .adjuntar .arch{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:left}
  .adjuntar.lleno{border-style:solid;border-color:var(--line2);background:var(--card)}
  .adjuntar .quitar{border:0;background:transparent;cursor:pointer;font-size:15px;
                    color:var(--muted);padding:4px 6px;border-radius:6px}
  .adjuntar .quitar:hover{background:var(--crema);color:var(--ink)}
  .btn-grande{height:48px;border:0;border-radius:12px;background:var(--ink);color:var(--crema);
              font-size:15px;font-weight:700;cursor:pointer}
  .btn-grande:hover{background:var(--accent)}
  .btn-grande:disabled{opacity:.5;cursor:wait}
  .fin-lista{flex:2 1 520px;min-width:0;background:var(--card);border:1px solid var(--line);
             border-radius:14px;padding:20px;display:flex;flex-direction:column}
  .fin-lista .cab{display:flex;flex-wrap:wrap;gap:10px;align-items:center;
                  justify-content:space-between;padding-bottom:8px}
  .fin-lista .cab .btn{height:38px;padding:0 14px;border-radius:10px;font-weight:600;
                       display:flex;align-items:center;text-decoration:none}
  .compra{display:grid;grid-template-columns:52px minmax(0,1fr) auto auto;gap:14px;
          align-items:center;padding:12px 4px;border-top:1px solid var(--raya)}
  .compra.editando{background:var(--crema);border-radius:10px}
  .compra .dia{display:flex;flex-direction:column;align-items:center;background:var(--bg);
               border-radius:10px;padding:6px 0}
  .compra .dia b{font-size:17px;line-height:1}
  .compra .dia span{font-size:11px;color:var(--muted)}
  .compra .que{display:flex;flex-direction:column;gap:2px;min-width:0}
  .compra .que b{font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .compra .que span{font-size:12px;color:var(--muted)}
  .compra .cuanto{display:flex;align-items:center;gap:8px}
  .compra .cuanto b{font-size:15px;min-width:86px;text-align:right;font-variant-numeric:tabular-nums}
  .etq-factura{background:#e4efe7;color:#2f5e43;font-size:11px;font-weight:700;
               padding:3px 8px;border-radius:999px}
  .acc{display:flex;gap:2px}
  .acc button,.acc a{width:34px;height:34px;border:0;border-radius:8px;background:transparent;
                     cursor:pointer;display:flex;align-items:center;justify-content:center;color:var(--muted)}
  .acc svg{width:16px;height:16px}
  .acc button:hover,.acc a:hover{background:var(--crema);color:var(--ink)}
  .acc .borrar{color:var(--mal)}
  .acc .hueco{width:34px}
  .fin-vacia{color:var(--muted);padding:24px 4px;border-top:1px solid var(--raya);font-size:14px}

  /* ---- Finanzas: deuda ---- */
  .fin-vistas{display:flex;gap:3px;padding:3px;height:42px;background:var(--card);
              border:1px solid var(--line2);border-radius:10px}
  .fin-vistas button{border:0;background:transparent;border-radius:8px;padding:0 16px;
                     font-size:14px;font-weight:700;color:var(--ink2);cursor:pointer}
  .fin-vistas button[aria-pressed=true]{background:var(--ink);color:var(--crema)}
  .fin-t.deuda .grande{color:var(--accent)}
  .fin-t .mini-btn{align-self:flex-start;margin-top:8px;height:38px;padding:0 18px;border:0;
                   border-radius:10px;background:var(--ink);color:var(--crema);font-weight:700;
                   font-size:14px;cursor:pointer}
  .fin-t .mini-btn:hover{background:var(--accent)}
  .fin-t .mini-btns{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
  .fin-t .mini-btns .mini-btn{margin-top:0}
  .fin-t .mini-btn.claro,.deuda-caja .mini-btn.claro{background:var(--card);color:var(--ink);border:1px solid var(--line2)}
  .fin-t .mini-btn.claro:hover{background:var(--crema)}
  .deuda-caja .cab-fila{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
  .deuda-caja .cab-fila .mini-btn{height:34px;padding:0 14px;border-radius:10px;font-weight:700;
                                  font-size:13px;cursor:pointer;flex:none}
  .orden{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
  .orden li{display:grid;grid-template-columns:34px minmax(0,1fr) auto;gap:12px;align-items:center;
            border:1px solid var(--line);border-radius:12px;padding:10px 12px}
  .orden li.principal{border-color:var(--ink);background:var(--crema)}
  .orden .n{width:30px;height:30px;border-radius:50%;display:flex;align-items:center;justify-content:center;
            font-weight:700;font-size:13px;background:var(--line)}
  .orden li.principal .n{background:var(--ink);color:var(--crema)}
  .orden .que{min-width:0}
  .orden .que b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .orden .que span{font-size:12.5px;color:var(--muted)}
  .orden .que .etq{font-weight:700;color:var(--ink)}
  .orden .mover{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
  .orden .mover .btn{white-space:nowrap}
  @media (max-width:640px){
    .orden li{grid-template-columns:30px minmax(0,1fr)}
    .orden .mover{grid-column:1 / -1;justify-content:flex-start}
  }
  .fin-t .mini-btn:disabled{opacity:.4;cursor:default;background:var(--ink)}
  .fin-pago{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end}
  .fin-pago>.campo:first-child{flex:0 0 auto}
  .fin-pago>.campo{flex:0 1 180px}
  .etq-debe{background:var(--rosa-claro);color:#7A2E3B;font-size:11px;font-weight:700;
            padding:3px 8px;border-radius:999px;white-space:nowrap}
  .hist-buscar{display:flex;gap:10px;align-items:flex-end;margin-bottom:16px}
  .hist-buscar .campo{flex:0 1 280px}
  .hist-buscar .btn{height:42px;padding:0 18px;border-radius:10px;font-weight:600;font-size:14px}
  .hist-nums{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-bottom:12px}
  .hist-nums div{border:1px solid var(--line);border-radius:12px;padding:10px 14px}
  .hist-nums .e{display:block;font-size:11.5px;font-weight:700;color:var(--muted)}
  .hist-nums .v{font-family:var(--serif);font-size:24px;font-weight:600}
  .hist-nums .v.debe{color:#9B3B4C}
  .hist-cuadre{border-radius:12px;padding:12px 14px;font-size:14px;font-weight:600;margin-bottom:6px;
               background:#E4EFE7;color:#2F5E43}
  .hist-cuadre.ambar{background:#FBEFD9;color:#6B4A10}
  .hist-cuadre ul{margin:6px 0 0;padding-left:18px;font-size:13px;font-weight:500}
  .hist-mes{margin-top:18px}
  .hist-mes h3{margin:0 0 6px;font-size:15px;display:flex;gap:6px 14px;flex-wrap:wrap;align-items:baseline}
  .hist-mes h3 .d{font-size:13px;font-weight:500;color:var(--muted)}
  .hist-tabla{overflow-x:auto}
  table.hist{width:100%;border-collapse:collapse;font-size:13.5px;min-width:600px;table-layout:fixed}
  table.hist th:nth-child(1){width:84px}
  table.hist th:nth-child(3){width:96px}
  table.hist th:nth-child(4){width:140px}
  table.hist th:nth-child(5){width:200px}
  table.hist td:nth-child(2){overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  table.hist th{text-align:left;font-size:10.5px;text-transform:uppercase;letter-spacing:.4px;
                color:var(--muted);font-weight:600;padding:0 8px 6px 0;border-bottom:1px solid var(--line)}
  table.hist td{padding:6px 8px 6px 0;border-bottom:1px solid var(--line);vertical-align:middle}
  table.hist td.n{font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap;text-align:right}
  table.hist td.f{white-space:nowrap;color:var(--muted)}
  table.hist td.f .sin{display:block;font-size:11px;color:#9A6B12}
  table.hist select{border:1px solid var(--line2);border-radius:8px;padding:5px 8px;font-size:13px;
                    background:var(--card);color:var(--ink);max-width:190px}
  table.hist tr.ya td{color:var(--muted)}
  table.hist tr.ya td:not(:last-child){opacity:.6}
  .etq-ya{font-size:11px;font-weight:700;color:var(--muted);white-space:nowrap}
  .etq-pagada{font-size:12px;color:var(--muted);white-space:nowrap}
  @media (max-width:640px){
    .hist-nums{gap:6px}
    .hist-nums div{padding:8px 10px}
    .hist-nums .v{font-size:18px}
  }
  .monto-grande{font-family:var(--serif);font-size:30px !important;font-weight:600 !important}
  .fin-dos{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.4fr);gap:10px}
  .reparto{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
  .reparto li{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:12px;align-items:center;
              font-size:14px;padding:10px 12px;border-radius:10px;background:var(--crema)}
  .reparto .m{font-variant-numeric:tabular-nums;font-size:15px}
  .reparto .que{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .reparto .que span{color:var(--muted)}
  .etq-termina{background:#E4EFE7;color:#2F5E43;font-size:11px;font-weight:700;
               padding:3px 8px;border-radius:999px;white-space:nowrap}
  .etq-queda{background:var(--rosa-claro);color:#7A2E3B;font-size:11px;font-weight:700;
             padding:3px 8px;border-radius:999px;white-space:nowrap}
  .sobra{background:#FBEFD9;color:#6B4A10;border-radius:10px;padding:10px 12px;
         font-weight:600;font-size:14px}
  .reparto-et{margin:16px 0 8px}
  .deuda-caja{background:var(--card);border:1px solid var(--line);border-radius:14px;
              padding:20px;display:flex;flex-direction:column;gap:6px;min-width:0;margin-bottom:16px}
  .deuda-caja h2{margin:0;font-family:var(--serif);font-size:22px;font-weight:600}
  .deuda-caja .sub{font-size:13px;color:var(--muted);margin:0 0 6px}
  .deuda-cols{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start}
  .deuda-cols>div{flex:1 1 420px;min-width:0}
  .cierres{display:flex;align-items:flex-end;gap:8px;height:210px;overflow-x:auto;padding-top:8px}
  .cierre{flex:1 0 58px;display:flex;flex-direction:column;align-items:center;gap:4px;
          height:100%;justify-content:flex-end}
  .cierre .v{font-size:12px;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
  .cierre .col{width:70%;max-width:46px;background:var(--rosa);border-radius:6px 6px 2px 2px}
  .cierre.actual .col{background:var(--accent)}
  .cierre .m{font-size:12px;font-weight:600;color:var(--ink2)}
  .cierre .mov{font-size:11px;color:var(--muted);white-space:nowrap;font-variant-numeric:tabular-nums}
  .pend{display:grid;grid-template-columns:30px minmax(0,1fr) auto;gap:12px;align-items:center;
        padding:12px 2px;border-top:1px solid var(--raya)}
  .pend .n{width:30px;height:30px;border-radius:50%;background:var(--bg);font-weight:700;
           font-size:13px;display:flex;align-items:center;justify-content:center}
  .pend .n.primera{background:var(--ink);color:var(--crema)}
  .pend .n.chica{font-size:10px;letter-spacing:-.3px}
  .pend .que{display:flex;flex-direction:column;gap:2px;min-width:0}
  .pend .que b{font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .pend .que span{font-size:12px;color:var(--muted)}
  .avance{height:6px;background:var(--raya);border-radius:999px;overflow:hidden;margin-top:6px}
  .avance i{display:block;height:100%;background:var(--ok);border-radius:999px}
  .pend .lado{display:flex;flex-direction:column;align-items:flex-end;gap:6px}
  .pend .lado b{font-size:15px;font-variant-numeric:tabular-nums;white-space:nowrap}
  .pend .botones{display:flex;gap:6px}
  .pend .botones .btn{height:32px;padding:0 12px;border-radius:8px;font-weight:600;font-size:13px}
  .abono{display:grid;grid-template-columns:52px minmax(0,1fr) auto auto;gap:12px;align-items:center;
         padding:12px 2px;border-top:1px solid var(--raya)}
  .abono .que{display:flex;flex-direction:column;gap:2px;min-width:0}
  .abono .que b{font-size:15px;font-variant-numeric:tabular-nums}
  .abono .que span{font-size:12px;color:var(--muted)}
  .abono .dia{display:flex;flex-direction:column;align-items:center;background:var(--bg);
              border-radius:10px;padding:6px 0}
  .abono .dia b{font-size:17px;line-height:1}
  .abono .dia span{font-size:11px;color:var(--muted)}

  /* ---- Finanzas: Google Sheets ---- */
  .sheets{display:flex}
  .sheets-chip{display:flex;align-items:center;gap:10px;height:42px;padding:0 6px 0 14px;
               border-radius:10px;font-size:13px;font-weight:600;border:1px solid var(--line2);
               background:var(--card);color:var(--ink2)}
  button.sheets-chip{cursor:pointer;padding:0 14px}
  .sheets-chip.ambar{background:#FBEFD9;border-color:#E8CF9F;color:#6B4A10}
  .sheets-chip.verde{background:#E4EFE7;border-color:#BFD9C6;color:#2F5E43}
  .sheets-chip .punto{width:8px;height:8px;border-radius:50%;background:#B7791F;flex:none}
  .sheets-chip .punto.gris{background:var(--muted);animation:latido .8s infinite alternate}
  @keyframes latido{to{opacity:.2}}
  .sheets-chip .mini{height:32px;padding:0 12px;border:0;border-radius:8px;background:var(--ink);
                     color:var(--crema);font-weight:700;font-size:13px;cursor:pointer}
  .sheets-btn{display:flex;align-items:center;gap:8px;height:42px;padding:0 14px;
              border:1px dashed var(--accent);border-radius:10px;background:transparent;
              color:var(--accent);font-weight:700;font-size:13px;cursor:pointer}
  .sheets-btn:hover{background:var(--rosa-claro)}
  .sheets-btn svg,.sheets-chip svg{width:16px;height:16px;flex:none}
  .fin-lista .botones{display:flex;gap:8px;flex-wrap:wrap}
  .fin-lista .botones .btn{height:38px;padding:0 14px;border-radius:10px;font-weight:600;
                           display:flex;align-items:center;text-decoration:none}
  .etq-pend{background:#FBEFD9;color:#6B4A10;font-size:11px;font-weight:700;
            padding:3px 8px;border-radius:999px;white-space:nowrap}
  .pasos{list-style:none;margin:0 0 8px;padding:0;display:flex;flex-direction:column;gap:16px}
  .pasos li{display:grid;grid-template-columns:32px minmax(0,1fr);gap:14px;align-items:start;
            font-size:14px;line-height:1.5}
  .pasos .num{width:32px;height:32px;border-radius:50%;background:var(--ink);color:var(--crema);
              font-weight:700;display:flex;align-items:center;justify-content:center}
  .pasos li>div{padding-top:5px;display:flex;flex-direction:column;gap:10px;min-width:0}
  .pasos a{color:var(--accent);font-weight:700}
  .codigo{margin:0;background:var(--ink);color:#E9E2D2;border-radius:12px;padding:14px 16px;
          font:12.5px/1.6 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre;
          overflow:auto;max-height:170px}
  .url-fila{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
  .url-fila input{flex:1 1 260px;min-width:0;font-size:14px;border:1px solid var(--line2);
                  border-radius:10px;padding:10px 12px;background:var(--card);color:var(--ink)}
  .url-fila input:focus{border-color:var(--accent);outline:none}
  .url-fila .btn{height:42px;padding:0 16px;border-radius:10px;font-size:14px}
  .copiado{font-size:13px;color:var(--ok);font-weight:600}
  .resultado{border-radius:10px;padding:10px 12px;font-weight:600;font-size:14px}
  .resultado:empty{display:none}
  .resultado.bien{background:#E4EFE7;color:#2F5E43}
  .resultado.mal{background:#fbeaea;color:var(--mal)}

  /* ---- Pantallas angostas: tira de secciones arriba y dos columnas ---- */
  @media(max-width:859px){
    .app{flex-direction:column}
    .lateral{position:static;width:auto;height:auto;flex:none;overflow:visible;
             padding:16px 16px 12px;gap:12px;border-right:0;border-bottom:1px solid var(--line)}
    .marca{padding:0;gap:10px}
    .marca img{width:38px;height:38px}
    .marca .nom{font-size:19px}
    .marca .lema{display:none}
    .btn-ajustes{display:flex;flex:none;width:44px;height:44px;border:1px solid var(--line2);
                 border-radius:12px;background:var(--card);color:var(--ink);cursor:pointer;
                 align-items:center;justify-content:center}
    .btn-ajustes svg{width:18px;height:18px}
    .btn-ajustes[aria-expanded=true]{background:var(--ink);color:var(--crema);border-color:var(--ink)}
    .navs{flex-direction:row;gap:6px;overflow-x:auto;margin:0 -16px;padding:0 16px 2px;
          scrollbar-width:none}
    .navs::-webkit-scrollbar{display:none}
    .grupo-nav{display:contents}
    .navs .leyenda-nav{display:none}
    .nav{flex:none;width:auto;padding:10px 14px;border-radius:999px;background:var(--card);
         border:1px solid var(--line2);font-weight:600;white-space:nowrap;gap:6px}
    .nav svg{display:none}
    .nav .et{flex:none}
    .nav.activo{background:var(--ink);color:var(--crema);border-color:var(--ink);box-shadow:none}
    .nav.activo .n{color:var(--line2)}
    .ajustes{display:none;margin-top:0}
    .lateral.ajustes-abiertos .ajustes{display:flex}
    main{padding:16px 16px 96px}
    .cabeza{margin-bottom:12px;gap:12px}
    .cabeza>div:first-child{width:100%}
    h1{font-size:28px}
    .cabeza .desc{font-size:13px}
    .cabeza .ruta{display:none}
    .herramientas{width:100%}
    .buscador{flex:1 1 100%;width:auto;height:44px}
    .herramientas .btn{height:44px}
    .filtro{display:flex;margin-bottom:14px}
    .filtro button{flex:1;padding:9px 4px}
    .grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
    .card:hover{box-shadow:0 1px 2px rgba(29,25,19,.04)}
    .thumb .abrir-capa{display:none}
    .selbox{top:6px;left:6px;width:36px;height:36px}
    .menu-btn{top:6px;right:6px;width:44px;height:36px}
    .insignia{left:6px;bottom:6px;font-size:11px;padding:3px 8px}
    .body{padding:10px 12px 12px;gap:8px}
    .titulo-t .nom{font-size:14px}
    .fila{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:6px}
    .cgrid{grid-template-columns:1fr}
    .barra{bottom:12px;max-width:calc(100vw - 24px)}
    .fin-t .grande{font-size:30px}
    .fin-tres{grid-template-columns:1fr 1fr}
    .fin-tres .campo:last-child{grid-column:1 / -1}
    .fin-form,.fin-lista{padding:16px}
    .compra{grid-template-columns:44px minmax(0,1fr) auto;gap:10px}
    .compra .acc{grid-column:2 / -1;justify-content:flex-end;margin-top:-6px}
    .compra .cuanto b{min-width:0}
    .fin-dos{grid-template-columns:1fr}
    .pend{grid-template-columns:30px minmax(0,1fr)}
    .pend .lado{grid-column:2 / -1;flex-direction:row;justify-content:space-between;align-items:center}
    .abono{grid-template-columns:44px minmax(0,1fr) auto}
    .abono .acc{grid-column:2 / -1;justify-content:flex-end;margin-top:-6px}
    .cierres{height:180px}
  }
  /* ---- La semana (Mi negocio) ---- */
  .semana{margin-bottom:26px}
  .sem-cab{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center;margin-bottom:12px}
  .sem-cab h2{margin:0;font-family:var(--serif);font-size:24px;font-weight:600;margin-right:4px}
  .sem-cab .btn{height:40px;padding:0 16px;border-radius:10px;font-weight:600;display:flex;
                align-items:center;gap:8px}
  .pastilla{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;
            padding:4px 9px;border-radius:999px;background:var(--rosa-claro);color:var(--accent)}
  .sem-aviso{margin:0 0 12px;padding:10px 14px;border-radius:10px;background:#FBF1DC;
             border:1px solid #E9D2A2;font-size:13px;color:#6B4E12}
  .sem-quedo{margin:12px 0 0;padding:13px 15px;background:var(--card);border:1px solid var(--line);
             border-radius:14px;display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline}
  .sem-quedo b{font-size:19px;font-variant-numeric:tabular-nums}
  .sem-quedo .pista{font-size:12.5px;color:var(--muted);flex:1 1 320px}
  .sem-cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px;margin-top:16px;
            align-items:start}
  .sem-cols .tablacaja{overflow-x:auto}
  .sem-cols td:first-child{min-width:120px}
  .sem-cols td.nums{text-align:right}
  .sem-cols th.nums{text-align:right}
  .kpi .sube{color:var(--ok);font-weight:700}
  .kpi .baja{color:var(--mal);font-weight:700}
  .etq{display:inline-block;font-size:10.5px;font-weight:700;padding:2px 7px;border-radius:6px;
       background:var(--suave);color:var(--ink2)}
  .etq.full{background:#E4EFE7;color:var(--ok)}
  .opi{border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:8px;
       font-size:13px;background:var(--card)}
  .opi.baja{border-color:#E0B85C;background:#FFF8EA}
  .opi .est{color:#B7791F;letter-spacing:1px;font-size:14px}
  .opi .meta{font-size:11.5px;color:var(--muted);margin:2px 0 4px}
  .girando{width:14px;height:14px;border:2px solid var(--line2);border-top-color:var(--accent);
           border-radius:50%;animation:gira .8s linear infinite;display:inline-block}
  @keyframes gira{to{transform:rotate(360deg)}}
  @media(max-width:700px){ .sem-cols{grid-template-columns:1fr} }

  /* ---- Facturas (Finanzas) ---- */
  .fac{margin-top:22px;background:var(--card);border:1px solid var(--line);border-radius:14px;
       padding:20px}
  .fac .cab{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}
  .fac .cab h2{margin:0;font-family:var(--serif);font-size:22px;font-weight:600}
  .fac .botones{display:flex;gap:8px;flex-wrap:wrap}
  .fac .botones .btn{height:38px;padding:0 14px;border-radius:10px;font-weight:600}
  .fac-pie{margin:4px 0 12px;font-size:13px;color:var(--muted)}
  .fac-zona{display:flex;align-items:center;justify-content:center;gap:10px;min-height:74px;
            border:2px dashed var(--line2);border-radius:12px;color:var(--muted);font-size:14px;
            cursor:pointer;padding:12px;text-align:center;position:relative}
  .fac-zona:hover,.fac-zona.encima{border-color:var(--accent);color:var(--accent);background:var(--crema)}
  .fac-zona svg{width:22px;height:22px;flex:none}
  .fac-zona input{position:absolute;opacity:0;width:1px;height:1px;pointer-events:none}
  .fac-zona:focus-within{outline:2px solid var(--accent);outline-offset:2px}
  .fac-fila{display:grid;grid-template-columns:82px minmax(0,1.6fr) 110px minmax(0,1.3fr) auto;
            gap:10px;align-items:center;padding:10px 0;border-bottom:1px solid var(--raya);font-size:13.5px}
  .fac-fila:last-child{border-bottom:0}
  .fac-fila .fecha{color:var(--muted);font-variant-numeric:tabular-nums}
  .fac-fila .emisor{font-weight:600;overflow-wrap:anywhere}
  .fac-fila .emisor small{display:block;font-weight:400;color:var(--muted);font-size:11.5px}
  .fac-fila .total{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}
  .fac-fila select{width:100%;border:1px solid var(--line);border-radius:8px;padding:6px 8px;
                   background:var(--card);font:inherit;font-size:12.5px}
  .fac-fila .arch{display:flex;gap:6px;flex-wrap:wrap}
  .fac-fila .arch a{font-size:11px;font-weight:700;text-decoration:none;color:var(--ink2);
                    border:1px solid var(--line2);border-radius:6px;padding:2px 7px}
  .fac-fila .arch a:hover{border-color:var(--accent);color:var(--accent)}
  .etq.ambar{background:#FBEBC8;color:#7A5410}
  .fac-menu{position:relative}
  .fac-menu summary{list-style:none;cursor:pointer;width:34px;height:34px;border-radius:8px;
                    display:flex;align-items:center;justify-content:center;font-weight:700;
                    border:1px solid var(--line)}
  .fac-menu summary::-webkit-details-marker{display:none}
  .fac-menu[open] .menu-caja{position:absolute;right:0;top:38px;z-index:5;background:var(--card);
                    border:1px solid var(--line2);border-radius:10px;padding:10px;width:220px;
                    box-shadow:0 8px 24px rgba(29,25,19,.14);display:flex;flex-direction:column;gap:8px}
  .menu-caja label{font-size:12px;color:var(--muted);display:flex;flex-direction:column;gap:3px}
  .menu-caja input[type=month]{border:1px solid var(--line);border-radius:8px;padding:6px;font:inherit}
  .menu-caja .btn{height:34px;border-radius:8px;justify-content:center}
  .fac-faltan{margin-top:14px;border:1px solid #E9D2A2;background:#FFF8EA;border-radius:12px;
              padding:10px 14px;font-size:13px}
  .fac-faltan summary{cursor:pointer;font-weight:700;color:#6B4E12}
  .fac-faltan ul{margin:8px 0 0;padding-left:18px}
  .fac-faltan li{margin:3px 0}
  .fac-vacio{color:var(--muted);font-size:13px;padding:12px 0}
  @media(max-width:700px){
    .fac-fila{grid-template-columns:70px minmax(0,1fr) auto;grid-template-areas:none}
    .fac-fila .liga{grid-column:1 / -1}
    .fac-fila .arch{grid-column:1 / 3}
  }
</style>
</head>
<body>
<div class="app">
<nav class="lateral" id="lateral" aria-label="Secciones">
  <div class="marca">
    <img src="/marca/logo" alt="Sello de Savia Raíz con Arepo" onerror="this.remove()">
    <div class="txt"><span class="nom">Savia Raíz</span><span class="lema">Catálogo 3D</span></div>
    <button type="button" class="btn-ajustes" id="btnAjustes" aria-label="Ajustes de costo"
            aria-expanded="false" aria-controls="ajustes" onclick="alternarAjustes()"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h9"/><path d="M17 6h3"/><path d="M4 12h3"/><path d="M11 12h9"/><path d="M4 18h11"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/></svg></button>
  </div>
  <div class="navs">
    <div class="grupo-nav">
      <span class="leyenda-nav">Catálogo</span>
      <button type="button" class="nav" id="tab-cargados" onclick="cambiarVista('cargados')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/></svg><span class="et">Cargados</span><span class="n" id="n-cargados"></span></button>
      <button type="button" class="nav" id="tab-prueba" onclick="cambiarVista('prueba')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 3h6"/><path d="M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3"/><path d="M7.5 15h9"/></svg><span class="et">En prueba</span><span class="n" id="n-prueba"></span></button>
      <button type="button" class="nav" id="tab-empresarial" onclick="cambiarVista('empresarial')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M3 13h18"/></svg><span class="et">Empresarial</span><span class="n" id="n-empresarial"></span></button>
      <button type="button" class="nav" id="tab-desahuciados" onclick="cambiarVista('desahuciados')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9"/><path d="M10 13h4"/></svg><span class="et">Desahuciados</span><span class="n" id="n-desahuciados"></span></button>
    </div>
    <div class="grupo-nav">
      <span class="leyenda-nav">Taller</span>
      <button type="button" class="nav" id="tab-crear" onclick="cambiarVista('crear')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/></svg><span class="et">Crear</span></button>
      <button type="button" class="nav" id="tab-descargas" onclick="cambiarVista('descargas')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M5 20h14"/></svg><span class="et">Descargas</span><span class="n" id="n-descargas"></span></button>
    </div>
    <div class="grupo-nav">
      <span class="leyenda-nav">Negocio</span>
      <button type="button" class="nav" id="tab-negocio" onclick="cambiarVista('negocio')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 20V11"/><path d="M11 20V5"/><path d="M17 20v-7"/><path d="M3 20h18"/></svg><span class="et">Mi negocio</span></button>
      <button type="button" class="nav" id="tab-finanzas" onclick="cambiarVista('finanzas')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6"/><path d="M9 12h6"/></svg><span class="et">Finanzas</span></button>
    </div>
  </div>
  <div class="ajustes" id="ajustes">
    <span class="leyenda-nav">Ajustes de costo</span>
    <label>Filamento por kg
      <input id="precio" type="number" min="0" step="10" value="350"></label>
    <label>Paquetería
      <span class="paqsel">
        <select id="paquete" title="Paquetería que se usa por defecto en todas las tarjetas"></select>
        <button type="button" class="btn" onclick="abrirPaqueteria()" aria-label="Editar los costos de paquetería"
                title="Editar los costos de paquetería"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h9"/><path d="M17 6h3"/><path d="M4 12h3"/><path d="M11 12h9"/><path d="M4 18h11"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/></svg></button>
      </span></label>
  </div>
</nav>
<main>
  <div class="cabeza">
    <div>
      <span class="sobre" id="sobre">Catálogo</span>
      <h1 id="titulo">Cargados</h1>
      <p class="desc" id="desc"></p>
      <p class="ruta" id="carpeta"></p>
    </div>
    <div class="herramientas">
      <label class="buscador" id="vistabar">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#5F594F" stroke-width="2"
             stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>
        <input type="search" id="buscar" placeholder="Buscar por nombre"
               aria-label="Buscar en esta pestaña" oninput="buscarCambio(this.value)">
      </label>
      <button type="button" class="btn" onclick="alternarTodo()" id="btnTodo">Seleccionar todo</button>
      <button type="button" class="btn icono" onclick="cargar()" aria-label="Recargar del disco"
              title="Recargar del disco"><svg width="18" height="18" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"
              aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/></svg></button>
    </div>
  </div>
  <div class="filtro" id="filtro" role="group" aria-label="Filtrar por datos">
    <button type="button" data-f="todos" data-et="Todos" onclick="cambiarFiltro('todos')">Todos</button>
    <button type="button" data-f="faltan" data-et="Faltan datos" onclick="cambiarFiltro('faltan')">Faltan datos</button>
    <button type="button" data-f="completos" data-et="Completos" onclick="cambiarFiltro('completos')">Completos</button>
  </div>
  <div class="grid" id="grid"></div>
  <div class="empty" id="empty" style="display:none">
    No se encontraron archivos .3mf.
  </div>
  <section id="panelNegocio" style="display:none">
    <section class="semana" id="semana" aria-labelledby="semTitulo">
      <div class="sem-cab">
        <h2 id="semTitulo">La semana</h2>
        <div class="mesnav">
          <button type="button" id="semAnt" onclick="semMover(1)" aria-label="Semana anterior">‹</button>
          <span id="semEtiqueta" aria-live="polite">—</span>
          <button type="button" id="semSig" onclick="semMover(-1)" aria-label="Semana siguiente">›</button>
        </div>
        <span class="pastilla" id="semPastilla" style="display:none"></span>
        <button type="button" class="btn" id="semTraerBtn" onclick="semTraer()">Traer la semana</button>
      </div>
      <p class="sem-aviso" id="semAviso" style="display:none" role="status"></p>
      <div id="semCuerpo"></div>
    </section>
    <div class="mescab">
      <button class="btn" onclick="cambiarMes(-1)" title="Mes anterior">‹</button>
      <input type="month" id="negMes" onchange="elegirMes(this.value)">
      <button class="btn" onclick="cambiarMes(1)" title="Mes siguiente">›</button>
      <span class="sub" id="negEstado"></span>
    </div>
    <div class="negcols">
      <div class="tablacaja">
        <h3>Ventas del mes</h3>
        <p class="pista">Lo que te retornó cada venta y lo que te costó producirla.
          Al elegir el diseño se llenan solos con lo que tiene cargado, y se
          quedan congelados: si mañana sube el filamento, el mes cerrado no cambia.</p>
        <table><thead><tr>
          <th>Diseño</th><th>Piezas</th><th>Me retornó c/u</th>
          <th>Me costó c/u</th><th>Margen</th><th></th>
        </tr></thead><tbody id="negVentas"></tbody></table>
        <button class="btn masbtn" onclick="agregarVenta()">+ Registrar venta</button>
      </div>
      <div class="tablacaja">
        <h3>Gastos del mes</h3>
        <p class="pista">Lo que no va dentro de la pieza: publicidad, luz, renta,
          la compra de un rollo…</p>
        <table><thead><tr>
          <th>Concepto</th><th>Tipo</th><th>Monto</th><th></th>
        </tr></thead><tbody id="negGastos"></tbody></table>
        <datalist id="conceptos">
          <option value="Publicidad">
          <option value="Recibo de luz">
          <option value="Compra de filamento">
          <option value="Insumos de paquetería">
          <option value="Renta">
          <option value="Mantenimiento de impresora">
          <option value="Comisiones y envíos">
        </datalist>
        <button class="btn masbtn" onclick="agregarGasto()">+ Agregar gasto</button>
      </div>
    </div>
    <div id="negResumen"></div>
    <div class="analisis">
      <div class="preciocab">
        <h3>Precios y publicidad</h3>
        <label>Quiero ganar por pieza
          <input type="number" id="negObjetivo" min="0" step="10" value="0"
                 oninput="cambioObjetivo(this.value)">
        </label>
      </div>
      <p class="pista">El ROAS está calculado sobre el precio que paga el
        comprador, que es como lo reporta MercadoLibre. El de equilibrio solo
        paga la pieza; el objetivo paga además los gastos generales del mes
        repartidos entre lo que vendiste y la utilidad que pediste arriba.</p>
      <div id="negPrecios"></div>
    </div>
  </section>
  <section id="panelFinanzas" style="display:none">
    <div class="empty" id="finFalta" style="display:none"></div>
    <div id="finSi">
      <div class="fin-cab">
        <div class="fin-vistas" role="group" aria-label="Qué ver">
          <button type="button" id="finVerCompras" aria-pressed="true" onclick="finVer('compras')">Compras</button>
          <button type="button" id="finVerDeuda" aria-pressed="false" onclick="finVer('deuda')">Deuda</button>
        </div>
        <div class="mesnav" id="finMesNav">
          <button type="button" onclick="finCambiarMes(-1)" aria-label="Mes anterior">‹</button>
          <span id="finMesNombre" aria-live="polite"></span>
          <button type="button" onclick="finCambiarMes(1)" aria-label="Mes siguiente">›</button>
        </div>
        <div class="sheets" id="finSheets" aria-live="polite"></div>
      </div>
      <div id="finVistaCompras">
      <div class="fin-tarjetas">
        <div class="fin-t">
          <span class="et" id="finTotalEt">Compras del mes</span>
          <span class="grande" id="finTotal">$0</span>
          <span class="pie" id="finTotalPie"></span>
        </div>
        <div class="fin-t">
          <span class="et">Filamento comprado</span>
          <span class="grande" id="finKg">0 kg</span>
          <span class="pie" id="finKgPie"></span>
        </div>
        <div class="fin-t deuda">
          <span class="et">Deuda</span>
          <span class="grande" id="finDeudaTotal">$0</span>
          <span class="pie" id="finDeudaPie"></span>
          <span class="mini-btns">
            <button type="button" class="mini-btn" id="finAbonarBtn" onclick="abrirAbono()">Abonar</button>
            <button type="button" class="mini-btn claro" id="finOrdenBtn" onclick="abrirOrden()">Cambiar orden</button>
          </span>
        </div>
        <div class="fin-t ancha">
          <span class="et">En qué se fue</span>
          <div class="barras-cat" id="finBarras"></div>
        </div>
      </div>
      <div class="fin-cols">
        <form class="fin-form" id="finForm" novalidate onsubmit="event.preventDefault(); finGuardar()">
          <h2 id="finFormTitulo">Registrar compra</h2>
          <div class="campo">
            <span id="finProvEt">Proveedor</span>
            <div class="chips" role="group" aria-labelledby="finProvEt" id="finProveedores"></div>
          </div>
          <div class="campo">
            <span id="finCatEt">Categoría</span>
            <div class="chips" role="group" aria-labelledby="finCatEt" id="finCategorias"></div>
          </div>
          <label class="campo">Concepto
            <input id="finConcepto" type="text" maxlength="200" autocomplete="off"
                   placeholder="Por ejemplo: PLA negro mate, 4 rollos"
                   aria-describedby="finErr-concepto" oninput="finQuitarError('concepto')">
            <span class="err" id="finErr-concepto"></span>
          </label>
          <div class="fin-tres">
            <label class="campo">Fecha
              <input id="finFecha" type="date" aria-describedby="finErr-fecha"
                     oninput="finQuitarError('fecha')">
              <span class="err" id="finErr-fecha"></span>
            </label>
            <div class="campo">
              <span id="finCantEt">Cantidad</span>
              <span class="conunidad">
                <input id="finCantidad" type="text" inputmode="decimal" autocomplete="off"
                       aria-labelledby="finCantEt" aria-describedby="finErr-cantidad"
                       oninput="finQuitarError('cantidad'); finPorKg()">
                <select id="finUnidad" aria-label="Unidad" onchange="finPorKg()">
                  <option value="">—</option><option>kg</option><option>pieza</option><option>paquete</option>
                </select>
              </span>
              <span class="err" id="finErr-cantidad"></span>
            </div>
            <label class="campo">Monto total
              <input id="finMonto" type="text" inputmode="decimal" autocomplete="off" placeholder="$0.00"
                     aria-describedby="finErr-monto" oninput="finQuitarError('monto'); finPorKg()">
              <span class="err" id="finErr-monto"></span>
            </label>
          </div>
          <div class="porkg" id="finPorKg" style="display:none">Esta compra sale a <b id="finPorKgN"></b></div>
          <div class="fin-pago">
            <div class="campo">
              <span id="finPagoEt">¿Ya la pagaste?</span>
              <div class="chips" role="group" aria-labelledby="finPagoEt" id="finPago"></div>
              <span class="err" id="finErr-credito"></span>
            </div>
            <label class="campo" id="finMesesCampo" style="display:none">A meses (opcional)
              <input id="finMeses" type="text" inputmode="numeric" autocomplete="off" placeholder="Por ejemplo: 12"
                     aria-describedby="finErr-meses" oninput="finQuitarError('meses')">
              <span class="err" id="finErr-meses"></span>
            </label>
          </div>
          <div class="fin-fila">
            <label class="chk"><input type="checkbox" id="finFactura"> Tiene factura</label>
            <div class="adjuntar" id="finAdjuntar" role="button" tabindex="0"
                 onclick="document.getElementById('finArchivo').click()"
                 onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();this.click()}"></div>
          </div>
          <input type="file" id="finArchivo" hidden
                 accept=".pdf,.jpg,.jpeg,.png,.heic,application/pdf,image/jpeg,image/png,image/heic"
                 onchange="finElegirArchivo(this.files[0]); this.value=''">
          <label class="campo">Nota (opcional)
            <input id="finNota" type="text" maxlength="500" autocomplete="off"
                   placeholder="Por ejemplo: promo de 3×2" aria-describedby="finErr-nota"
                   oninput="finQuitarError('nota')">
            <span class="err" id="finErr-nota"></span>
          </label>
          <button type="submit" class="btn-grande" id="finGuardarBtn">Guardar compra</button>
          <button type="button" class="btn" id="finCancelar" style="display:none"
                  onclick="finLimpiar()">Cancelar edición</button>
        </form>
        <section class="fin-lista" aria-labelledby="finListaTitulo">
          <div class="cab">
            <h2 id="finListaTitulo">Compras del mes</h2>
            <span class="botones">
              <button type="button" class="btn" id="finTraer" style="display:none"
                      onclick="finTraer()">Traer de la hoja</button>
              <button type="button" class="btn" id="finHistorialBtn" style="display:none"
                      onclick="abrirHistorial()">Traer historial</button>
              <a class="btn" href="/api/finanzas/csv" download>Descargar CSV</a>
            </span>
          </div>
          <div id="finLista"></div>
        </section>
      </div>
      <section class="fac" id="facSeccion" aria-labelledby="facTitulo">
        <div class="cab">
          <h2 id="facTitulo">Facturas del mes</h2>
          <span class="botones">
            <button type="button" class="btn" id="facMLBtn" onclick="facTraerML()">Traer de MercadoLibre</button>
            <button type="button" class="btn principal" onclick="facPaquete()">Paquete del mes</button>
          </span>
        </div>
        <p class="fac-pie" id="facPie"></p>
        <label class="fac-zona" id="facZona">
          <input type="file" id="facArchivos" multiple accept=".pdf,.xml,.jpg,.jpeg,.png"
                 onchange="facElegidos(this.files); this.value=''">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>
          <span>Suelta aquí tus facturas (XML, PDF o foto) o <u>elígelas</u>. Puedes soltar varias.</span>
        </label>
        <div id="facLista"></div>
        <details class="fac-faltan" id="facFaltan" style="display:none">
          <summary id="facFaltanTit"></summary>
          <ul id="facFaltanLista"></ul>
        </details>
      </section>
      </div>
    <div id="finVistaDeuda" style="display:none">
      <div class="fin-tarjetas">
        <div class="fin-t deuda">
          <span class="et">Debes</span>
          <span class="grande" id="finDDebes">$0</span>
          <span class="pie" id="finDDebesPie"></span>
          <button type="button" class="mini-btn" id="finDAbonarBtn" onclick="abrirAbono()">Abonar</button>
        </div>
        <div class="fin-t">
          <span class="et">Terminando de pagar</span>
          <span class="grande" id="finDTerm">—</span>
          <span class="pie" id="finDTermPie"></span>
        </div>
        <div class="fin-t">
          <span class="et" id="finDMesEt">Abonado este mes</span>
          <span class="grande" id="finDMes">$0</span>
          <span class="pie" id="finDMesPie"></span>
        </div>
      </div>
      <section class="deuda-caja" aria-labelledby="finCierresTit">
        <h2 id="finCierresTit">¿Cómo va la deuda mes a mes?</h2>
        <p class="sub">Con cuánto cerró cada mes; abajo, lo que entró y lo que abonaste.</p>
        <div class="cierres" id="finCierres"></div>
      </section>
      <div class="deuda-cols">
        <div>
          <section class="deuda-caja" aria-labelledby="finFilaTit">
            <div class="cab-fila"><div>
              <h2 id="finFilaTit">Fila de pago</h2>
              <p class="sub">El abono del día se reparte en este orden.</p></div>
              <button type="button" class="mini-btn claro" id="finDOrdenBtn" onclick="abrirOrden()">Cambiar orden</button>
            </div>
            <div id="finFila"></div>
          </section>
          <section class="deuda-caja" id="finAMesesCaja" aria-labelledby="finAMesesTit">
            <h2 id="finAMesesTit">A meses</h2>
            <p class="sub">No entran en la fila: se les paga la mensualidad.</p>
            <div id="finAMeses"></div>
          </section>
        </div>
        <div>
          <section class="deuda-caja" aria-labelledby="finAbonosTit">
            <h2 id="finAbonosTit">Abonos</h2>
            <p class="sub">Cada uno con cómo se repartió. Si borras uno, lo que pagó vuelve a deberse.</p>
            <div id="finAbonos"></div>
          </section>
        </div>
      </div>
    </div>
    </div>
  </section>
  <section id="panelCrear" style="display:none">
    <div id="crearNo" class="empty" style="display:none">
      No encontré la carpeta <b>generadores/</b> junto a catalog3d.py.
    </div>
    <div class="crear" id="crearSi">
      <aside class="panelp">
        <div class="par">
          <div class="fila"><label>Diseño base</label></div>
          <select id="crDiseno"></select>
          <span class="val" id="crDesc"></span>
        </div>
        <div id="crGrupos"></div>
      </aside>
      <div class="vistaprev">
        <div class="lienzo" id="crLienzo">
          <img id="crImg" alt="Vista previa">
          <div class="cargando">Calculando…</div>
        </div>
        <div class="vistactrl">
          <label for="crGiro">Girar</label>
          <input type="range" id="crGiro" min="0" max="355" step="5" value="32">
          <label for="crElev">Altura</label>
          <input type="range" id="crElev" min="5" max="85" step="5" value="31">
          <button class="btn" onclick="vistaAuto()" title="Volver a la vista automática">↺</button>
        </div>
        <div class="meta" id="crDatos"></div>
        <div id="crAvisos"></div>
        <div class="guardar">
          <input id="crNombre" placeholder="Nombre del archivo (automático)">
          <button class="btn abrir" id="crGuardar" style="width:auto"
                  onclick="guardarDiseno()">Guardar en mi carpeta</button>
        </div>
      </div>
    </div>
  </section>
</main>
</div>
<div class="barra" id="barra">
  <b id="barraCuenta">0 seleccionados</b>
  <button class="btn mover" id="barraMover" onclick="moverSeleccionados()">→ Mover a mi carpeta</button>
  <button class="btn mover" id="barraMoverA" onclick="abrirMoverSel()">↪ Mover a…</button>
  <button class="btn peligro" onclick="eliminarSeleccionados()">🗑 Eliminar</button>
  <button class="btn" onclick="limpiarSeleccion()">Cancelar</button>
</div>
<div class="modal" id="modalPaq" onclick="if(event.target===this)cerrarPaqueteria()">
  <div class="caja">
    <h2>Costos de paquetería</h2>
    <p class="hint">Apunta lo que te costó la última compra de cada elemento y
      cuántas unidades traía: el costo por unidad se calcula solo. La suma de
      un paquete es lo que le cuesta el envío a cada pieza.</p>
    <div class="tabs" id="paqTabs"></div>
    <input class="nombrepaq" id="paqNombre" placeholder="Nombre del paquete"
           oninput="paqRenombrar(this.value)">
    <table class="paq">
      <thead><tr>
        <th>Elemento</th><th>Última compra</th><th>Unidades</th>
        <th>Por unidad</th><th></th>
      </tr></thead>
      <tbody id="paqFilas"></tbody>
    </table>
    <div class="paqpie">
      <button class="btn" onclick="paqAgregar()">+ Agregar elemento</button>
      <div class="paqtotal">Total costos generales:
        <b id="paqTotal">$0.00</b> <span>por pedido</span></div>
    </div>
    <div class="acciones">
      <button class="btn" onclick="cerrarPaqueteria()">Cancelar</button>
      <button class="btn principal" onclick="paqGuardar()">Guardar paquetería</button>
    </div>
  </div>
</div>
<div class="modal" id="modalFormas" onclick="if(event.target===this)cerrarMuestrario()">
  <div class="caja ancha">
    <h2>Las plantas, una al lado de la otra</h2>
    <p class="hint" id="formasHint"></p>
    <div class="rejilla" id="formasRejilla"></div>
    <div class="acciones">
      <button class="btn" onclick="cerrarMuestrario()">Cerrar</button>
    </div>
  </div>
</div>
<div class="modal" id="modalMover" onclick="if(event.target===this)cerrarMover()">
  <div class="caja angosta" role="dialog" aria-modal="true" aria-labelledby="moverTitulo">
    <h2 id="moverTitulo">Mover</h2>
    <p class="hint" id="moverHint"></p>
    <div class="grupo-dest">
      <div class="leyenda">Otra etapa</div>
      <div class="dest-etapas" id="moverEtapas"></div>
    </div>
    <div class="grupo-dest">
      <div class="leyenda">Dentro de Cargados</div>
      <div class="dest-sub" id="moverSub"></div>
    </div>
    <div class="acciones">
      <button class="btn" onclick="cerrarMover()">Cancelar</button>
      <button class="btn principal" id="moverOk" onclick="confirmarMover()" disabled>Mover</button>
    </div>
  </div>
</div>
<div class="menu" id="menuTarjeta" role="menu" aria-label="Acciones del diseño" onkeydown="teclaMenu(event)"></div>
<div class="modal" id="modalSheets" onclick="if(event.target===this)cerrarSheets()">
  <div class="caja" role="dialog" aria-modal="true" aria-labelledby="sheetsTitulo">
    <h2 id="sheetsTitulo">Conectar Google Sheets</h2>
    <p class="hint">Se hace una sola vez. Aunque no la conectes, tus compras se guardan igual en tu computadora.</p>
    <ol class="pasos">
      <li><span class="num">1</span>
        <div><span>Abre la hoja donde ya anotas tus gastos, o
          <a href="https://sheets.new" target="_blank" rel="noopener">crea una nueva</a>.
          Tus pestañas no se tocan: la galería escribe solo en las suyas.</span></div></li>
      <li><span class="num">2</span>
        <div><span>En la hoja, abre <b>Extensiones › Apps Script</b>.</span></div></li>
      <li><span class="num">3</span>
        <div><span>Pega este script en lugar del que trae de ejemplo (o del anterior de la galería). Ya trae tu clave puesta.</span>
          <pre class="codigo" id="sheetsVista"></pre>
          <span class="url-fila">
            <button type="button" class="btn" onclick="copiarScript()">Copiar script</button>
            <span class="copiado" id="sheetsCopiado" aria-live="polite"></span>
          </span></div></li>
      <li><span class="num">4</span>
        <div><span><b>Implementar › Nueva implementación › Aplicación web.</b> En «Ejecutar como»
          elige tu cuenta; en «Quién tiene acceso», «Cualquier usuario». La primera vez Google
          te pide autorizar el script. Si ya estaba implementado: <b>Implementar › Gestionar
          implementaciones</b>, el lápiz, y en «Versión» elige «Nueva versión»; así la URL no cambia.</span></div></li>
      <li><span class="num">5</span>
        <div><label for="sheetsUrl">Pega aquí la URL de la aplicación web (termina en /exec)</label>
          <span class="url-fila">
            <input id="sheetsUrl" type="url" autocomplete="off" spellcheck="false"
                   placeholder="https://script.google.com/macros/s/…/exec"
                   onkeydown="if(event.key==='Enter'){event.preventDefault();probarSheets()}">
            <button type="button" class="btn principal" id="sheetsProbar"
                    onclick="probarSheets()">Probar y conectar</button>
          </span>
          <div class="resultado" id="sheetsResultado" role="status"></div></div></li>
    </ol>
    <div class="acciones"><button type="button" class="btn" onclick="cerrarSheets()">Cerrar</button></div>
  </div>
</div>
<div class="modal" id="modalFacDatos" onclick="if(event.target===this)cerrarFacDatos()">
  <div class="caja angosta" role="dialog" aria-modal="true" aria-labelledby="facDatosTitulo">
    <h2 id="facDatosTitulo">Datos de la factura</h2>
    <p class="hint" id="facDatosHint">Este archivo no trae datos que pueda leer.</p>
    <form id="facDatosForm" onsubmit="event.preventDefault(); facGuardarDatos()">
      <label class="campo">Fecha de la factura
        <input type="date" id="facDFecha" required>
        <span class="err" id="facDErr-fecha"></span></label>
      <label class="campo">¿Quién la emitió?
        <input type="text" id="facDEmisor" maxlength="120" required autocomplete="off">
        <span class="err" id="facDErr-emisor"></span></label>
      <label class="campo">Total
        <input type="text" id="facDTotal" inputmode="decimal" required autocomplete="off">
        <span class="err" id="facDErr-total"></span></label>
      <div class="acciones">
        <button type="button" class="btn" onclick="facSaltarDatos()">Saltar este archivo</button>
        <button type="submit" class="btn principal">Guardar</button>
      </div>
    </form>
  </div>
</div>
<div class="modal" id="modalRfc" onclick="if(event.target===this)cerrarRfc()">
  <div class="caja angosta" role="dialog" aria-modal="true" aria-labelledby="rfcTitulo">
    <h2 id="rfcTitulo">¿Cuál es tu RFC?</h2>
    <p class="hint">Sirve para quedarme solo con las facturas que vienen a tu nombre y marcar las
      que no. Se guarda en tu Mac, fuera del repo.</p>
    <form onsubmit="event.preventDefault(); guardarRfc()">
      <label class="campo">RFC
        <input type="text" id="rfcValor" maxlength="13" autocomplete="off" style="text-transform:uppercase">
        <span class="err" id="rfcErr"></span></label>
      <div class="acciones">
        <button type="button" class="btn" onclick="cerrarRfc()">Cancelar</button>
        <button type="submit" class="btn principal">Guardar</button>
      </div>
    </form>
  </div>
</div>
<div class="modal" id="modalOrden" onclick="if(event.target===this)cerrarOrden()">
  <div class="caja angosta" role="dialog" aria-modal="true" aria-labelledby="ordenTitulo">
    <h2 id="ordenTitulo">¿A cuál abonas primero?</h2>
    <p class="hint">El abono del día se reparte de arriba hacia abajo. La de arriba es la principal:
      ahí cae primero tu dinero, y lo que sobre pasa a la siguiente.</p>
    <ol class="orden" id="ordenLista"></ol>
    <div class="acciones"><button type="button" class="btn principal" onclick="cerrarOrden()">Listo</button></div>
  </div>
</div>
<div class="modal" id="modalHistorial" onclick="if(event.target===this)cerrarHistorial()">
  <div class="caja ancha" role="dialog" aria-modal="true" aria-labelledby="histTitulo">
    <h2 id="histTitulo">Traer tu historial</h2>
    <p class="hint">Leo una pestaña de tu hoja sin cambiarla y te enseño qué compras entrarían.
      Nada se guarda hasta que tú lo confirmes.</p>
    <form class="hist-buscar" novalidate onsubmit="event.preventDefault(); histLeer()">
      <label class="campo">Pestaña
        <input id="histHoja" autocomplete="off" spellcheck="false" value="Salvia gastos"></label>
      <button type="submit" class="btn" id="histLeerBtn">Leer</button>
    </form>
    <div id="histCuerpo" aria-live="polite"></div>
    <div class="acciones">
      <button type="button" class="btn" onclick="cerrarHistorial()">Cancelar</button>
      <button type="button" class="btn principal" id="histImportarBtn" onclick="histImportar()"
              disabled>Importar</button>
    </div>
  </div>
</div>
<div class="modal" id="modalAbono" onclick="if(event.target===this)cerrarAbono()">
  <div class="caja angosta" role="dialog" aria-modal="true" aria-labelledby="abonoTitulo">
    <h2 id="abonoTitulo">Abono del día</h2>
    <p class="hint" id="abonoHint"></p>
    <form novalidate onsubmit="event.preventDefault(); abonoGuardar()" style="display:flex;flex-direction:column;gap:12px">
      <label class="campo">Monto
        <input id="abonoMonto" class="monto-grande" type="text" inputmode="decimal" autocomplete="off"
               placeholder="$0" aria-describedby="abonoErr-monto" oninput="abonoVista()">
        <span class="err" id="abonoErr-monto"></span>
      </label>
      <div class="fin-dos">
        <label class="campo">Fecha
          <input id="abonoFecha" type="date" aria-describedby="abonoErr-fecha" oninput="abonoVista()">
          <span class="err" id="abonoErr-fecha"></span>
        </label>
        <label class="campo">Nota (opcional)
          <input id="abonoNota" type="text" maxlength="200" autocomplete="off"
                 placeholder="Por ejemplo: depósito ML" aria-describedby="abonoErr-nota">
          <span class="err" id="abonoErr-nota"></span>
        </label>
      </div>
      <div>
        <div class="leyenda reparto-et" id="abonoRepartoEt" style="display:none">Así se reparte</div>
        <ul class="reparto" id="abonoReparto" aria-live="polite"></ul>
      </div>
      <div class="sobra" id="abonoSobra" style="display:none"></div>
      <div class="acciones">
        <button type="button" class="btn" onclick="cerrarAbono()">Cancelar</button>
        <button type="submit" class="btn principal" id="abonoGuardarBtn">Guardar abono</button>
      </div>
    </form>
  </div>
</div>
<div class="toast" id="toast"></div>

<script>
const MONEDA = "__MONEDA__";
const APP_NOMBRE = "__APP_NOMBRE__";
let disenosMios = [];
let disenosDescargas = [];
let descargasCargadas = false;
/* La galería se ordena por etapa: una etapa es una carpeta de primer
   nivel (el servidor la manda en d.etapa). Cargados es todo lo que no está
   en otra etapa: la raíz y las subcarpetas de producto. */
const ETAPAS_VISTA = ['cargados', 'prueba', 'empresarial', 'desahuciados'];
const VISTAS = ETAPAS_VISTA.concat(['descargas', 'negocio', 'finanzas', 'crear']);
const FILTROS = ['todos', 'faltan', 'completos'];
function leerGuardado(clave, validos, defecto){
  try{ const v = localStorage.getItem(clave); return validos.includes(v) ? v : defecto; }
  catch(e){ return defecto; }
}
function guardarLocal(clave, v){ try{ localStorage.setItem(clave, v); }catch(e){} }

// al recargar se abre la última pestaña y el último filtro
let vista = leerGuardado('galeria.vista', VISTAS, 'cargados');
let filtro = leerGuardado('galeria.filtro', FILTROS, 'todos');
let busqueda = '';
let destinosLista = [];

function esMio(){ return ETAPAS_VISTA.includes(vista); }
function etapa(d){ return d.etapa || 'cargados'; }
function deEtapa(e){ return disenosMios.filter(d => etapa(d) === e); }

function hayTarjetas(){ return !['crear', 'negocio', 'finanzas'].includes(vista); }

function sinAcentos(t){
  return String(t || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
}
function coincide(d){ return !busqueda || sinAcentos(d.nombre).includes(sinAcentos(busqueda)); }

function activos(){
  if(!hayTarjetas()) return [];    // Crear y Mi negocio no tienen tarjetas
  let lista;
  if(vista==='descargas') lista = disenosDescargas;
  else {
    lista = deEtapa(vista);
    // «Faltan datos» y «Completos» reemplazan a «Por cargar» y «Con información»
    if(vista==='cargados' && filtro==='faltan') lista = lista.filter(d => !tieneInfo(d));
    if(vista==='cargados' && filtro==='completos') lista = lista.filter(d => tieneInfo(d));
  }
  return lista.filter(coincide);
}

function cambiarFiltro(f){
  filtro = f;
  guardarLocal('galeria.filtro', f);
  render();
  purgarSeleccion(claveSel(), listaVista);
  actualizarBarra();
}

function buscarCambio(t){
  busqueda = t.trim();
  render();
  purgarSeleccion(claveSel(), listaVista);
  actualizarBarra();
}

/* Lo que está pintado ahora mismo, en su orden. Los botones de cada tarjeta
   mandan su posición, y en una vista filtrada esa posición no es la de la
   lista completa; si además el diseño deja de cumplir el filtro mientras
   escribes, recalcularlo movería las tarjetas debajo del cursor. */
let listaVista = [];
function enVista(i){ return listaVista[i]; }

/* Al borrar o mover hay que sacarlo de la lista de verdad, no de la copia
   filtrada que se está viendo. */
function quitar(archivo){
  [disenosMios, disenosDescargas].forEach(lista => {
    const k = lista.findIndex(d => d.archivo === archivo);
    if(k >= 0) lista.splice(k, 1);
  });
}

// Selección múltiple: se guarda por carpeta y por ruta de archivo, así
// sobrevive a los re-render y no se mezcla entre pestañas.
const seleccion = {mios: new Set(), descargas: new Set()};
function claveSel(){ return vista==='descargas' ? 'descargas' : 'mios'; }
function selActual(){ return seleccion[claveSel()]; }

function alternarSel(i, marcado){
  const d = enVista(i);
  if(!d) return;
  if(marcado) selActual().add(d.archivo); else selActual().delete(d.archivo);
  render();
}

function alternarTodo(){
  const lista = listaVista;
  const sel = selActual();
  if(sel.size === lista.length && lista.length){ sel.clear(); }
  else { lista.forEach(d => sel.add(d.archivo)); }
  render();
}

function limpiarSeleccion(){ selActual().clear(); render(); }

/* Tras recargar del disco, olvida lo seleccionado que ya no existe. */
function purgarSeleccion(clave, lista){
  const vivos = new Set(lista.map(d => d.archivo));
  seleccion[clave].forEach(a => { if(!vivos.has(a)) seleccion[clave].delete(a); });
}

function actualizarBarra(){
  const n = hayTarjetas() ? selActual().size : 0;
  const total = listaVista.length;
  const barra = document.getElementById('barra');
  barra.classList.toggle('show', n > 0);
  document.body.classList.toggle('conbarra', n > 0);
  document.getElementById('barraCuenta').textContent =
    n === 1 ? '1 seleccionado' : n + ' seleccionados';
  // desde Descargas se trae a la carpeta; dentro de ella, se mueve entre etapas
  document.getElementById('barraMover').style.display =
    vista === 'descargas' ? '' : 'none';
  document.getElementById('barraMoverA').style.display = esMio() ? '' : 'none';
  document.getElementById('btnTodo').textContent =
    (n === total && total) ? 'Quitar selección' : 'Seleccionar todo';
}

function fmtCosto(n){
  return new Intl.NumberFormat('es-MX',{style:'currency',currency:MONEDA,
    maximumFractionDigits:2}).format(n);
}
function precioKg(){ return parseFloat(document.getElementById('precio').value)||0; }
function escapa(s){ return String(s==null?'':s)
  .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function escapaAttr(s){ return escapa(s).replace(/"/g,'&quot;'); }
function num(v){ const n = parseFloat(v); return isFinite(n) ? n : 0; }

/* ---------- Paquetería ---------- */
/* El costo por unidad sale de la última compra: lo que costó entre lo que
   traía. Se calcula aquí y no en el servidor para que el editor enseñe el
   número mientras se escribe. */
function costoUnidad(e){
  const u = num(e.unidades) > 0 ? num(e.unidades) : 1;
  return num(e.costo_compra) / u;
}
function totalPaquete(p){
  return p ? (p.elementos||[]).reduce((s,e) => s + costoUnidad(e), 0) : 0;
}
function paqPorIndice(i){
  return (i!=null && i>=0 && config.paquetes[i]) ? config.paquetes[i] : null;
}
function paqueteActivo(){ return paqPorIndice(config.paquete_activo); }
/* Cada diseño puede seguir al catálogo (null), elegir otro paquete, o no
   llevar paquetería (-1), por ejemplo si se entrega en mano. */
function paqueteDe(d){
  if(d.paquete === -1) return null;
  if(d.paquete == null) return paqueteActivo();
  return paqPorIndice(d.paquete);
}

/* ---------- Cuentas de una pieza ---------- */
function pesoDe(d){ return d.peso_manual != null ? d.peso_manual : d.peso_g; }
function costoMaterial(d){
  if(d.costo_pieza != null) return d.costo_pieza;   // costo escrito a mano
  const p = pesoDe(d);
  return p != null ? p/1000*precioKg() : null;
}
/* El retorno de inversión es lo que te DEPOSITAN cuando alguien compra: no
   un porcentaje, sino el dinero que te llega a la cuenta. Es el número que
   ves en MercadoLibre, así que se escribe tal cual. */
function retornoDe(d){ return d.retorno != null ? d.retorno : null; }

function cuentas(d){
  const material = costoMaterial(d);
  const paq = paqueteDe(d);
  const envio = totalPaquete(paq);
  const total = material != null ? material + envio : null;
  const retorno = retornoDe(d);
  return {material, paq, envio, total, retorno,
          ganancia: (total != null && retorno != null) ? retorno - total : null};
}

/* Lo que le falta a un diseño para tener la cuenta completa. Es lo que
   separa la pestaña «Por cargar» de la de «Con información». */
function faltantes(d){
  const f = [];
  if(pesoDe(d) == null && d.costo_pieza == null) f.push('peso');
  if(retornoDe(d) == null) f.push('retorno');
  return f;
}
function tieneInfo(d){ return faltantes(d).length === 0; }

/* La tarjeta enseña una sola fila con lo que se usa para decidir: peso,
   lo que cuesta, lo que te depositan y lo que ganas. Si falta algo para
   cerrar la cuenta, una etiqueta lo dice. El detalle vive en el panel que
   se abre al tocar la fila. */
function fmtEntero(n){
  return new Intl.NumberFormat('es-MX',{style:'currency',currency:MONEDA,
    maximumFractionDigits:0}).format(n);
}
function celda(et, valor, clase, titulo){
  return `<div class="c"${titulo ? ` title="${escapaAttr(titulo)}"` : ''}>` +
         `<span class="e">${et}</span><span class="v ${clase||''}">${valor}</span></div>`;
}
function filaHTML(d){
  const peso = pesoDe(d);
  const pesoTxt = peso != null ? peso.toFixed(0) + ' g' + (d.peso_manual != null ? ' ✎' : '') : '—';

  if(!esMio()){
    return '<div class="fila">' +
      celda('Peso', peso != null ? pesoTxt : 'sin laminar', peso != null ? '' : 'pierde') +
      celda('Filamento', peso != null ? fmtCosto(peso/1000*precioKg()) : '—') + '</div>';
  }

  const f = faltantes(d);
  if(f.length){
    return `<div class="falta"><span class="etq-falta">Faltan datos</span>` +
           `<span class="que">${f.join(' y ')}</span></div>`;
  }
  const c = cuentas(d);
  const gana = c.ganancia >= 0;
  return '<div class="fila">' +
    celda('Peso', pesoTxt) +
    celda('Costo', fmtCosto(c.total), '',
          `Material ${fmtCosto(c.material)} + paquetería ${fmtCosto(c.envio)}`) +
    celda('Recibes', fmtEntero(c.retorno), '', 'Te depositan ' + fmtCosto(c.retorno)) +
    celda('Ganas', (gana ? '+' : '') + fmtEntero(c.ganancia), gana ? 'gana' : 'pierde',
          `Retorno ${fmtCosto(c.retorno)} menos costo ${fmtCosto(c.total)} = ${fmtCosto(c.ganancia)}`) +
    '</div>';
}

/* Dónde vive el diseño, sin repetir la etapa en la que ya estás. */
function dondeDe(d){
  const partes = String(d.subcarpeta || '').split('/').filter(Boolean);
  if(vista === 'descargas') return partes.join(' › ') || 'Descargas';
  if(etapa(d) === 'cargados') return partes.length ? partes.join(' › ') : 'raíz';
  return partes.slice(1).join(' › ') || partes[0] || '';
}

function linea(txt, valor, clase){
  return `<div class="linea ${clase||''}"><span>${txt}</span><b>${valor}</b></div>`;
}

function resumenHTML(d){
  const c = cuentas(d);
  if(c.total == null){
    return linea('Escribe el peso o el costo de la pieza', '—');
  }
  const etiquetaPaq = c.paq ? 'Paquetería · ' + escapa(c.paq.nombre) : 'Sin paquetería';
  let cuenta = linea(d.costo_pieza!=null ? 'Pieza (a mano)' : 'Pieza · filamento', fmtCosto(c.material))
             + linea(etiquetaPaq, fmtCosto(c.envio))
             + linea('Me cuesta el producto', fmtCosto(c.total), 'fuerte');
  if(d.ml_precio_venta != null){
    cuenta += linea('Precio publicado', fmtCosto(d.ml_precio_venta));
  }
  if(c.retorno == null){
    return cuenta + linea('Me retorna la venta', 'falta cargarlo');
  }
  return cuenta
       + linea('Me retorna la venta', fmtCosto(c.retorno))
       + linea('Ganancia por venta', fmtCosto(c.ganancia),
               'fuerte ' + (c.ganancia >= 0 ? 'gana' : 'pierde'));
}

function panelCostosHTML(d, i){
  const opciones = ['<option value=""' + (d.paquete==null?' selected':'') + '>Del catálogo · ' +
                    (paqueteActivo() ? escapa(paqueteActivo().nombre) : 'ninguna') + '</option>']
    .concat(config.paquetes.map((p,k) =>
      `<option value="${k}"${d.paquete===k?' selected':''}>${escapa(p.nombre)} · ${fmtCosto(totalPaquete(p))}</option>`))
    .concat([`<option value="-1"${d.paquete===-1?' selected':''}>Sin paquetería</option>`])
    .join('');
  const pesoVal = d.peso_manual != null ? d.peso_manual : (d.peso_g != null ? d.peso_g : '');
  const autoTxt = costoMaterialAuto(d);
  return `<details class="costos"${abiertos.has(d.archivo)?' open':''}
             ontoggle="alternarPanel(${i}, this.open)">
    <summary id="chips-${i}" title="Toca para ver y editar los costos">${filaHTML(d)}</summary>
    <div class="cgrid">
      <label>Peso por unidad (g)
        <input type="number" min="0" step="0.1" value="${pesoVal}"
               placeholder="${d.peso_g!=null?d.peso_g:'—'}"
               oninput="cambioCosto(${i},'peso_g',this.value)"></label>
      <label>Costo de la pieza
        <input type="number" min="0" step="0.5" value="${d.costo_pieza!=null?d.costo_pieza:''}"
               placeholder="${autoTxt}"
               oninput="cambioCosto(${i},'costo_pieza',this.value)"></label>
      <label class="ancho">Paquetería
        <select onchange="cambioCosto(${i},'paquete',this.value)">${opciones}</select></label>
      <label class="ancho">Retorno de inversión (lo que me depositan)
        <input type="number" min="0" step="10" value="${d.retorno!=null?d.retorno:''}"
               placeholder="cuánto te depositan"
               oninput="cambioCosto(${i},'retorno',this.value)"></label>
      <label class="ancho">Precio de la competencia (opcional)
        <input type="number" min="0" step="10" value="${d.competencia!=null?d.competencia:''}"
               placeholder="para saber si vas caro o barato"
               oninput="cambioCosto(${i},'competencia',this.value)"></label>
    </div>
    <div class="resumen" id="resumen-${i}">${resumenHTML(d)}</div>
  </details>`;
}

/* Lo que costaría la pieza solo por filamento: es la pista del campo
   «costo de la pieza», para saber qué número estás pisando. */
function costoMaterialAuto(d){
  const p = pesoDe(d);
  return p != null ? fmtCosto(p/1000*precioKg()) + ' auto' : 'sin peso';
}

/* Los paneles abiertos se recuerdan por archivo: render() rehace las
   tarjetas y si no, se cerrarían solos a cada rato. */
const abiertos = new Set();
function alternarPanel(i, abierto){
  const d = enVista(i);
  if(!d) return;
  if(abierto) abiertos.add(d.archivo); else abiertos.delete(d.archivo);
}

/* Al escribir en una tarjeta no se rehace la galería entera: solo se
   recalculan sus chips y su resumen, para no perder el cursor. */
function refrescarTarjeta(i){
  const d = enVista(i);
  if(!d) return;
  const chips = document.getElementById('chips-'+i);
  const res = document.getElementById('resumen-'+i);
  if(chips) chips.innerHTML = filaHTML(d);
  if(res) res.innerHTML = resumenHTML(d);
  // la tarjeta puede acabar de cambiar de pestaña, pero no se mueve de
  // sitio hasta que tú cambies de vista: solo se actualiza la cuenta
  actualizarPestanas();
}

function cambioCosto(i, campo, valor){
  const d = enVista(i);
  if(!d) return;
  let v;
  if(campo === 'paquete'){
    v = valor === '' ? null : parseInt(valor, 10);
    d.paquete = v;
  } else {
    const txt = String(valor).trim();
    v = txt === '' ? null : parseFloat(txt);
    if(v != null && (!isFinite(v) || v < 0)) return;   // medio número: aún no
    // un 0 es el campo vacío: vuelve a lo automático, igual que lo
    // entiende el servidor
    if(v === 0) v = null;
    if(campo === 'peso_g') d.peso_manual = v;
    else if(campo === 'costo_pieza') d.costo_pieza = v;
    else if(campo === 'competencia') d.competencia = v;
    else d.retorno = v;
  }
  refrescarTarjeta(i);
  guardarCampo(d.archivo, campo, v);
}

/* Se guarda en disco poco después de la última tecla, no en cada una, y
   todos los campos de un diseño viajan juntos: si cada uno se fuera por su
   cuenta, dos guardados a la vez se pisarían en el archivo. */
const pendientes = {}, relojes = {};
function guardarCampo(archivo, campo, valor){
  pendientes[archivo] = Object.assign(pendientes[archivo] || {}, {[campo]: valor});
  clearTimeout(relojes[archivo]);
  relojes[archivo] = setTimeout(async () => {
    const campos = pendientes[archivo];
    delete pendientes[archivo];
    try{
      const r = await fetch('/api/datos_set', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({archivo, campos})});
      const res = await r.json();
      if(!res.ok) toast('✗ ' + (res.mensaje || 'No se pudo guardar'));
    }catch(e){ toast('✗ Error de conexión'); }
  }, 500);
}

/* ---------- Configuración del catálogo ---------- */
let config = {precio_kg:null, paquete_activo:0, paquetes:[]};
let relojConfig = null;

function guardarConfig(){
  clearTimeout(relojConfig);
  relojConfig = setTimeout(async () => {
    try{
      const r = await fetch('/api/config_set', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({config})});
      const res = await r.json();
      if(res.ok && res.config) config = res.config;
      else if(!res.ok) toast('✗ No pude guardar los ajustes de costos');
    }catch(e){ toast('✗ Error de conexión'); }
  }, 500);
}

function pintarPaquetes(){
  const sel = document.getElementById('paquete');
  sel.innerHTML = config.paquetes.map((p,i) =>
      `<option value="${i}"${config.paquete_activo===i?' selected':''}>${escapa(p.nombre)} · ${fmtCosto(totalPaquete(p))}</option>`)
    .concat([`<option value="-1"${config.paquete_activo===-1?' selected':''}>Sin paquetería</option>`])
    .join('');
}

/* ---------- Editor de paquetería ---------- */
let paqEdit = null, paqTab = 0;

function abrirPaqueteria(){
  paqEdit = JSON.parse(JSON.stringify(config.paquetes));
  paqTab = Math.max(0, config.paquete_activo);
  if(paqTab >= paqEdit.length) paqTab = 0;
  document.getElementById('modalPaq').classList.add('show');
  dibujarPaqueteria();
}
function cerrarPaqueteria(){
  document.getElementById('modalPaq').classList.remove('show');
}

function dibujarPaqueteria(){
  const p = paqEdit[paqTab];
  document.getElementById('paqTabs').innerHTML = paqEdit.map((x,i) =>
    `<button class="tab${i===paqTab?' activo':''}" onclick="paqTab=${i};dibujarPaqueteria()">${escapa(x.nombre)} · ${fmtCosto(totalPaquete(x))}</button>`).join('');
  document.getElementById('paqNombre').value = p.nombre;
  document.getElementById('paqFilas').innerHTML = (p.elementos||[]).map((e,k) => `
    <tr>
      <td><input value="${escapaAttr(e.nombre)}" oninput="paqCampo(${k},'nombre',this.value)"></td>
      <td><input type="number" min="0" step="0.5" value="${e.costo_compra}"
                 oninput="paqCampo(${k},'costo_compra',this.value)"></td>
      <td><input type="number" min="0" step="1" value="${e.unidades}"
                 oninput="paqCampo(${k},'unidades',this.value)"></td>
      <td class="unit" id="paqUnit-${k}">${fmtCosto(costoUnidad(e))}</td>
      <td class="quita"><button class="btn del" title="Quitar elemento"
                                onclick="paqQuitar(${k})">🗑</button></td>
    </tr>`).join('') ||
    '<tr><td colspan="5" style="color:var(--muted);padding:10px 0">Este paquete no lleva nada todavía.</td></tr>';
  document.getElementById('paqTotal').textContent = fmtCosto(totalPaquete(p));
}

/* Al teclear solo se refresca el costo por unidad y el total: redibujar la
   tabla entera dejaría el cursor fuera del campo. */
function paqCampo(k, campo, valor){
  const e = paqEdit[paqTab].elementos[k];
  if(!e) return;
  e[campo] = campo === 'nombre' ? valor : num(valor);
  const celda = document.getElementById('paqUnit-'+k);
  if(celda) celda.textContent = fmtCosto(costoUnidad(e));
  document.getElementById('paqTotal').textContent = fmtCosto(totalPaquete(paqEdit[paqTab]));
}
function paqRenombrar(v){ paqEdit[paqTab].nombre = v; }
function paqAgregar(){
  paqEdit[paqTab].elementos.push({nombre:'Elemento nuevo', costo_compra:0, unidades:1});
  dibujarPaqueteria();
}
function paqQuitar(k){
  paqEdit[paqTab].elementos.splice(k, 1);
  dibujarPaqueteria();
}
async function paqGuardar(){
  config.paquetes = paqEdit;
  try{
    const r = await fetch('/api/config_set', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({config})});
    const res = await r.json();
    if(res.ok){
      if(res.config) config = res.config;
      pintarPaquetes();
      render();
      cerrarPaqueteria();
      toast('✓ Paquetería guardada');
    } else { toast('✗ No pude guardar la paquetería'); }
  }catch(e){ toast('✗ Error de conexión'); }
}

function render(){
  const grid = document.getElementById('grid');
  const empty = document.getElementById('empty');
  const disenos = listaVista = activos();
  cerrarMenu();          // su botón está a punto de desaparecer
  grid.innerHTML = '';
  if(!disenos.length){
    empty.style.display='block';
    const vacio = {
      cargados: filtro==='faltan' ? 'Todos los diseños de Cargados tienen sus datos completos.' :
                filtro==='completos' ? 'Ningún diseño de Cargados tiene todavía sus datos completos.' :
                'No hay diseños en Cargados.',
      prueba: 'No hay productos en prueba. Usa «↪ Mover a…» en una tarjeta para traer uno.',
      empresarial: 'No hay diseños empresariales. Van en la subcarpeta «Corporativo» de tu carpeta de diseños.',
      desahuciados: 'Aquí van los productos que dejaste de vender. Usa «↪ Mover a…» en una tarjeta; la carpeta Desahuciados se crea sola la primera vez.',
      descargas: 'No hay archivos .3mf en Descargas.'
    };
    empty.textContent = busqueda ? `Nada con «${busqueda}» en esta pestaña.`
                                 : (vacio[vista] || 'No se encontraron archivos .3mf.');
  }
  else empty.style.display='none';

  disenos.forEach((d, i) => {
    const marcado = selActual().has(d.archivo);

    const card = document.createElement('article');
    card.className = 'card' + (marcado ? ' sel' : '');

    const interior = d.miniatura
      ? `<img src="${d.miniatura}" alt="">`
      : `<span class="noimg">sin miniatura</span>`;
    const nombreAttr = escapaAttr(d.nombre);

    // ML y su precio, como insignia sobre la miniatura
    const insignia = esMio() && (d.ml_precio_venta != null || d.ml_link)
      ? `<span class="insignia">ML${d.ml_precio_venta != null ? ' ' + fmtEntero(d.ml_precio_venta) : ''}</span>`
      : '';

    // Casilla arriba a la izquierda y menú ⋯ arriba a la derecha; tocar la
    // imagen la abre en el laminador, como siempre.
    const thumb = `<div class="thumb" onclick="abrir(${i})" title="Abrir en ${APP_NOMBRE}">
        <label class="selbox" onclick="event.stopPropagation()">
          <input type="checkbox" aria-label="Seleccionar ${nombreAttr}" ${marcado ? 'checked' : ''}
                 onchange="alternarSel(${i}, this.checked)">
        </label>
        <button type="button" class="menu-btn" aria-label="Acciones de ${nombreAttr}"
                aria-haspopup="menu" aria-expanded="false"
                onclick="event.stopPropagation();abrirMenu(${i}, this)">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>
        </button>
        ${interior}<span class="abrir-capa" aria-hidden="true">▶ Abrir en ${APP_NOMBRE}</span>
        ${insignia}
      </div>`;

    // Renombrar desde el menú pone el nombre en edición aquí mismo.
    const titulo = esMio() && renombrando === d.archivo
      ? `<div class="renombre">
          <input id="renombre-${i}" value="${nombreAttr}" aria-label="Nombre nuevo de ${nombreAttr}"
                 onkeydown="if(event.key==='Enter'){guardar(${i})}">
          <button type="button" class="btn principal" onclick="guardar(${i})">Guardar</button>
          <button type="button" class="btn" onclick="cancelarRenombrar()" aria-label="Cancelar">✕</button>
        </div>`
      : `<span class="nom" title="${nombreAttr}">${escapa(d.nombre)}</span>`;
    const donde = dondeDe(d);

    card.innerHTML = thumb + `
      <div class="body">
        <div class="titulo-t">
          ${titulo}
          ${donde ? `<span class="donde">${escapa(donde)}</span>` : ''}
        </div>
        ${esMio() ? panelCostosHTML(d, i)
                  : `<div class="fila-plana" id="chips-${i}">${filaHTML(d)}</div>`}
      </div>`;
    grid.appendChild(card);
  });

  actualizarPestanas();
  actualizarBarra();
}

/* Cada etapa lleva su cuenta, y el filtro de Cargados la suya. */
function actualizarPestanas(){
  const n = {};
  ETAPAS_VISTA.forEach(e => n[e] = 0);
  disenosMios.forEach(d => { n[etapa(d)] = (n[etapa(d)] || 0) + 1; });
  ETAPAS_VISTA.forEach(e => { document.getElementById('n-' + e).textContent = n[e]; });
  document.getElementById('n-descargas').textContent =
    descargasCargadas ? disenosDescargas.length : '';
  const carg = deEtapa('cargados');
  const faltan = carg.filter(d => !tieneInfo(d)).length;
  const cuenta = {todos: carg.length, faltan, completos: carg.length - faltan};
  document.querySelectorAll('#filtro button').forEach(b => {
    b.textContent = b.dataset.et + ' ' + cuenta[b.dataset.f];
    b.setAttribute('aria-pressed', String(b.dataset.f === filtro));
  });
}

/* ---------- Renombrar en el lugar ---------- */
let renombrando = null;     // archivo cuyo nombre se está editando
function empezarRenombrar(i){
  const d = enVista(i);
  if(!d) return;
  renombrando = d.archivo;
  render();
  const input = document.getElementById('renombre-' + i);
  if(input){ input.focus(); input.select(); }
}
function cancelarRenombrar(){
  if(renombrando === null) return;
  renombrando = null;
  render();
}

async function guardar(i){
  const input = document.getElementById('renombre-' + i);
  const d = enVista(i);
  if(!input || !d) return;
  const nuevo = input.value.trim();
  if(!nuevo){ toast('El nombre está vacío'); return; }
  if(nuevo === d.nombre){ cancelarRenombrar(); return; }
  try{
    const r = await fetch('/api/rename', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({viejo: d.archivo, nuevo})
    });
    const res = await r.json();
    if(res.ok){
      // la ruta es la clave de la selección y del panel abierto: hay que
      // moverlas al nombre nuevo
      if(seleccion.mios.delete(d.archivo)) seleccion.mios.add(res.nombre_final);
      if(abiertos.delete(d.archivo)) abiertos.add(res.nombre_final);
      d.archivo = res.nombre_final;
      const base = res.nombre_final.split('/').pop();
      d.nombre = base.replace(/\\.3mf$/i,'');
      renombrando = null;
      render();
      toast('✓ Renombrado en disco');
    } else {
      toast('✗ '+res.mensaje);
    }
  }catch(e){ toast('✗ Error de conexión'); }
}

/* ---------- Menú ⋯ de la tarjeta ----------
   Uno solo para toda la galería: se llena con las acciones del diseño y
   flota junto al botón que lo abrió. */
let menuIdx = null, menuBoton = null;

function abrirMenu(i, boton){
  if(menuIdx === i){ cerrarMenu(true); return; }
  cerrarMenu();
  const d = enVista(i);
  if(!d) return;
  const item = (k, txt, clase) =>
    `<button type="button" role="menuitem"${clase ? ` class="${clase}"` : ''} onclick="accionMenu('${k}')">${txt}</button>`;
  let html = item('abrir', 'Abrir en ' + escapa(APP_NOMBRE));
  if(esMio()){
    html += item('renombrar', 'Renombrar') + item('mover', 'Mover a…')
          + item('ml', d.ml_link ? 'Editar vínculo de MercadoLibre' : 'Vincular con MercadoLibre');
    // solo enlaces web de verdad
    if(d.ml_link && /^https?:/i.test(d.ml_link)){
      html += `<a role="menuitem" href="${escapaAttr(d.ml_link)}" target="_blank" rel="noopener"
                  onclick="cerrarMenu()">Ver en MercadoLibre ↗</a>`;
    }
  } else {
    html += item('traer', 'Mover a mi carpeta');
  }
  html += '<div class="sep" role="separator"></div>'
        + item('eliminar', esMio() ? 'Eliminar archivo' : 'Eliminar de Descargas', 'peligro');

  const m = document.getElementById('menuTarjeta');
  m.innerHTML = html;
  m.classList.add('show');
  // pegado al botón; si no cabe abajo, se abre hacia arriba
  const r = boton.getBoundingClientRect();
  const w = m.offsetWidth, h = m.offsetHeight;
  const left = Math.max(8, Math.min(r.right - w, window.innerWidth - w - 8));
  let top = r.bottom + 6;
  if(top + h > window.innerHeight - 8) top = Math.max(8, r.top - h - 6);
  m.style.left = left + 'px';
  m.style.top = top + 'px';
  menuIdx = i;
  menuBoton = boton;
  menuDesde = performance.now();
  boton.setAttribute('aria-expanded', 'true');
  m.querySelector('[role=menuitem]').focus();
}

function cerrarMenu(devolverFoco){
  const m = document.getElementById('menuTarjeta');
  if(!m || !m.classList.contains('show')) return;
  m.classList.remove('show');
  if(menuBoton){
    menuBoton.setAttribute('aria-expanded', 'false');
    if(devolverFoco && document.body.contains(menuBoton)) menuBoton.focus();
  }
  menuIdx = null;
  menuBoton = null;
}

function accionMenu(k){
  const i = menuIdx;
  cerrarMenu();
  if(i === null) return;
  const acciones = {abrir, renombrar: empezarRenombrar, mover: abrirMoverUno,
                    ml: editarML, traer: mover, eliminar};
  if(acciones[k]) acciones[k](i);
}

/* Flechas para recorrerlo, Escape o Tab para salir. */
function teclaMenu(e){
  const items = [...document.querySelectorAll('#menuTarjeta [role=menuitem]')];
  const k = items.indexOf(document.activeElement);
  if(e.key === 'ArrowDown' || e.key === 'ArrowUp'){
    e.preventDefault();
    const paso = e.key === 'ArrowDown' ? 1 : -1;
    items[(k + paso + items.length) % items.length].focus();
  } else if(e.key === 'Escape'){
    e.stopPropagation();
    cerrarMenu(true);
  } else if(e.key === 'Tab'){
    cerrarMenu(true);
    e.preventDefault();
  }
}

document.addEventListener('click', e => {
  if(menuIdx !== null && !e.target.closest('#menuTarjeta')) cerrarMenu();
});
// al desplazarse el menú quedaría flotando lejos de su tarjeta; el
// desplazamiento que provoca el mismo clic que lo abrió no cuenta
let menuDesde = 0;
window.addEventListener('resize', () => cerrarMenu());
document.addEventListener('scroll', () => {
  if(performance.now() - menuDesde > 250) cerrarMenu();
}, {passive: true});

/* En pantallas angostas los ajustes de costo viven detrás del botón ⚙. */
function alternarAjustes(){
  const abierto = document.getElementById('lateral').classList.toggle('ajustes-abiertos');
  document.getElementById('btnAjustes').setAttribute('aria-expanded', String(abierto));
}

async function eliminar(i){
  const d = enVista(i);
  if(!d) return;
  const donde = vista==='descargas' ? 'de Descargas' : 'del disco';
  if(!confirm(`¿Eliminar «${d.nombre}» ${donde}? Esta acción no se puede deshacer.`)) return;
  try{
    const r = await fetch('/api/delete', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({archivo: d.archivo, origen: vista})
    });
    const res = await r.json();
    if(res.ok){
      selActual().delete(d.archivo);
      quitar(d.archivo);
      render();
      toast(`✓ Eliminado ${donde}`);
    } else {
      toast('✗ '+res.mensaje);
    }
  }catch(e){ toast('✗ Error de conexión'); }
}

async function abrir(i){
  const d = enVista(i);
  if(!d) return;
  toast(`Abriendo «${d.nombre}» en ${APP_NOMBRE}…`);
  try{
    const r = await fetch('/api/abrir', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({archivo: d.archivo, origen: vista})
    });
    const res = await r.json();
    if(!res.ok) toast('✗ '+res.mensaje);
  }catch(e){ toast('✗ Error de conexión'); }
}

async function mover(i){
  const d = enVista(i);
  if(!d) return;
  try{
    const r = await fetch('/api/mover', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({archivo: d.archivo})
    });
    const res = await r.json();
    if(res.ok){
      seleccion.descargas.delete(d.archivo);
      quitar(d.archivo);
      render();
      toast(`✓ Movido a Cargados (${res.nombre_final})`);
      cargarMios();
    } else {
      toast('✗ '+res.mensaje);
    }
  }catch(e){ toast('✗ Error de conexión'); }
}

/* ---------------- Mover a… ----------------
   Un solo diálogo para una tarjeta o para la selección: a otra etapa o a
   una subcarpeta de Cargados. El servidor se lleva los respaldos y no pisa
   nada; aquí solo se elige el destino y se ofrece Deshacer. */
let moverArchivos = [], moverDestino = null;

function disenoDe(archivo){ return disenosMios.find(d => d.archivo === archivo); }

function abrirMoverUno(i){
  const d = enVista(i);
  if(d) abrirMover([d.archivo]);
}
function abrirMoverSel(){
  const sel = selActual();
  abrirMover(listaVista.filter(d => sel.has(d.archivo)).map(d => d.archivo));
}

function abrirMover(archivos){
  if(!archivos.length) return;
  moverArchivos = archivos;
  moverDestino = null;
  const nombres = archivos.map(a => (disenoDe(a) || {nombre: a}).nombre);
  document.getElementById('moverTitulo').textContent =
    nombres.length === 1 ? `Mover «${nombres[0]}»` : `Mover ${nombres.length} diseños`;
  const lista = nombres.length > 1
    ? nombres.slice(0, 3).join(', ') + (nombres.length > 3 ? ` y ${nombres.length - 3} más` : '') + '. '
    : '';
  document.getElementById('moverHint').textContent = lista +
    (nombres.length === 1 ? 'Se lleva' : 'Se llevan') + ' sus respaldos .bak, su .png y su .stl.';
  dibujarDestinos();
  document.getElementById('modalMover').classList.add('show');
}

function cerrarMover(){ document.getElementById('modalMover').classList.remove('show'); }

function dibujarDestinos(){
  const ds = moverArchivos.map(disenoDe).filter(Boolean);
  const todos = f => ds.length > 0 && ds.every(f);
  const opcion = x => destinosLista.indexOf(x);

  document.getElementById('moverEtapas').innerHTML = destinosLista
    .filter(x => x.etapa !== 'cargados')
    .map(x => {
      // la etapa donde ya están todos no se ofrece
      const no = todos(d => etapa(d) === x.etapa);
      const el = moverDestino === x.ruta;
      const nota = x.etapa === 'desahuciados'
        ? '<span class="nota">Lo que dejaste de vender.' + (x.existe ? '' : ' La carpeta se crea ahora.') + '</span>'
        : '';
      return `<label class="dest${el ? ' elegido' : ''}${no ? ' no' : ''}">
          <input type="radio" name="destino" ${el ? 'checked' : ''} ${no ? 'disabled' : ''}
                 onchange="elegirDestino(${opcion(x)})">
          <span>${escapa(x.etiqueta)}${nota}</span>
          <span class="n">${no ? 'aquí están' : deEtapa(x.etapa).length}</span>
        </label>`;
    }).join('');

  document.getElementById('moverSub').innerHTML = destinosLista
    .filter(x => x.etapa === 'cargados')
    .map(x => {
      const no = todos(d => d.subcarpeta === x.ruta);
      const el = moverDestino === x.ruta;
      return `<button type="button" class="chip-dest${el ? ' elegido' : ''}" ${no ? 'disabled' : ''}
                onclick="elegirDestino(${opcion(x)})">${escapa(x.ruta || 'Raíz')}${no ? ' · aquí están' : ''}</button>`;
    }).join('') +
    '<button type="button" class="chip-dest nueva" onclick="nuevaSubcarpeta()">+ Nueva subcarpeta</button>';

  const ok = document.getElementById('moverOk');
  const x = destinosLista.find(y => y.ruta === moverDestino);
  ok.disabled = !x;
  ok.textContent = x ? 'Mover a ' + x.etiqueta : 'Mover';
}

function elegirDestino(k){
  const x = destinosLista[k];
  if(!x) return;
  moverDestino = x.ruta;
  dibujarDestinos();
}

async function nuevaSubcarpeta(){
  const nombre = prompt('Nombre de la subcarpeta nueva dentro de Cargados:');
  if(nombre === null || !nombre.trim()) return;
  try{
    const r = await fetch('/api/carpeta_nueva', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({nombre})
    });
    const res = await r.json();
    if(!res.ok){ toast('✗ ' + res.mensaje); return; }
    // entra al final de las subcarpetas de Cargados, antes de las etapas
    const k = destinosLista.findIndex(y => y.etapa !== 'cargados');
    const nueva = {ruta: res.ruta, etiqueta: 'Cargados › ' + res.ruta, etapa: 'cargados', existe: true};
    destinosLista.splice(k < 0 ? destinosLista.length : k, 0, nueva);
    moverDestino = res.ruta;
    dibujarDestinos();
    toast('✓ ' + res.mensaje);
  }catch(e){ toast('✗ Error de conexión'); }
}

async function confirmarMover(){
  const x = destinosLista.find(y => y.ruta === moverDestino);
  if(!x) return;
  const ok = document.getElementById('moverOk');
  ok.disabled = true;
  try{
    const r = await fetch('/api/mover_a', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({archivos: moverArchivos, destino: x.ruta})
    });
    const res = await r.json();
    if(!res.ok || !res.resultados){
      toast('✗ ' + (res.mensaje || 'No se pudo mover'));
      ok.disabled = false;
      return;
    }
    cerrarMover();
    const hechos = res.resultados.filter(y => y.ok);
    const fallos = res.resultados.filter(y => !y.ok);
    // los que fallaron siguen seleccionados para volver a intentarlo
    hechos.forEach(y => selActual().delete(y.archivo));
    const movidos = hechos.flatMap(y => y.movidos || []);
    let msg;
    if(!fallos.length){
      msg = hechos.length === 1
        ? `✓ «${(disenoDe(hechos[0].archivo) || {nombre: ''}).nombre}» movido a ${x.etiqueta}`
        : `✓ ${hechos.length} movidos a ${x.etiqueta}`;
    } else {
      msg = (hechos.length ? `✓ Se movieron ${hechos.length} · ` : '✗ ') +
            `${fallos.length} no: ${fallos[0].mensaje}`;
    }
    await cargarMios();
    if(movidos.length) toast(msg, {etiqueta: 'Deshacer', fn: () => deshacerMover(movidos)}, 8000);
    else toast(msg, null, 5000);
  }catch(e){
    toast('✗ Error de conexión');
    ok.disabled = false;
  }
}

async function deshacerMover(movidos){
  try{
    const r = await fetch('/api/deshacer_mover', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({movidos})
    });
    const res = await r.json();
    const resultados = res.resultados || [];
    const disenos = resultados.filter(y => y.archivo.toLowerCase().endsWith('.3mf'));
    const bien = disenos.filter(y => y.ok).length;
    const mal = resultados.filter(y => !y.ok);
    if(mal.length) toast(`↩ ${bien} regresaron · ${mal.length} no: ${mal[0].mensaje}`, null, 6000);
    else toast(bien === 1 ? '↩ Regresó a donde estaba' : `↩ ${bien} regresaron a donde estaban`);
    cargarMios();
  }catch(e){ toast('✗ Error de conexión'); }
}

async function editarML(i){
  const d = enVista(i);
  if(!d) return;
  const link = prompt('Link de la publicación en MercadoLibre:', d.ml_link || '');
  if(link === null) return;
  const precioTxt = prompt('Precio de venta en MercadoLibre (MXN):',
                            d.ml_precio_venta!=null ? d.ml_precio_venta : '');
  if(precioTxt === null) return;
  try{
    const r = await fetch('/api/datos_set', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({archivo: d.archivo,
                            campos: {link, precio_venta: precioTxt}})
    });
    const res = await r.json();
    if(res.ok){
      d.ml_link = res.datos.link || null;
      d.ml_precio_venta = res.datos.precio_venta != null ? res.datos.precio_venta : null;
      render();
      toast('✓ Guardado');
    } else {
      toast('✗ '+(res.mensaje||'No se pudo guardar'));
    }
  }catch(e){ toast('✗ Error de conexión'); }
}

async function eliminarSeleccionados(){
  const sel = selActual();
  const archivos = listaVista.filter(d => sel.has(d.archivo)).map(d => d.archivo);
  if(!archivos.length) return;
  const donde = vista==='descargas' ? 'de Descargas' : 'del disco';
  if(!confirm(`¿Eliminar ${archivos.length} archivo(s) ${donde}? Esta acción no se puede deshacer.`)) return;
  try{
    const r = await fetch('/api/delete_multi', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({archivos, origen: vista})
    });
    const res = await r.json();
    aplicarResultados(res.resultados, `Eliminados ${donde}`);
  }catch(e){ toast('✗ Error de conexión'); }
}

async function moverSeleccionados(){
  const sel = selActual();
  const archivos = disenosDescargas.filter(d => sel.has(d.archivo)).map(d => d.archivo);
  if(!archivos.length) return;
  try{
    const r = await fetch('/api/mover_multi', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({archivos})
    });
    const res = await r.json();
    aplicarResultados(res.resultados, 'Movidos a Cargados');
    cargarMios();
  }catch(e){ toast('✗ Error de conexión'); }
}

/* Quita de la galería solo los que sí se procesaron y avisa de los que fallaron. */
function aplicarResultados(resultados, etiqueta){
  if(!resultados){ toast('✗ Respuesta inesperada del servidor'); return; }
  const hechos = new Set(resultados.filter(r => r.ok).map(r => r.archivo));
  const fallos = resultados.filter(r => !r.ok);
  hechos.forEach(a => { quitar(a); selActual().delete(a); });
  render();
  if(fallos.length){
    toast(`✓ ${hechos.size} ${etiqueta} · ✗ ${fallos.length} con error: ${fallos[0].mensaje}`);
  } else {
    toast(`✓ ${hechos.size} ${etiqueta}`);
  }
}

let toastT;
/* accion = {etiqueta, fn}: un botón dentro del aviso, como «Deshacer». */
function toast(msg, accion, ms){
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.toggle('conaccion', !!accion);
  if(accion){
    const b = document.createElement('button');
    b.className = 'accion';
    b.textContent = accion.etiqueta;
    b.onclick = () => { clearTimeout(toastT); t.classList.remove('show'); accion.fn(); };
    t.appendChild(b);
  }
  t.classList.add('show');
  clearTimeout(toastT);
  toastT = setTimeout(()=>t.classList.remove('show'), ms || 2200);
}

let carpetaMiosTexto = '';
let carpetaDescargasTexto = '';

async function cargarMios(){
  const r = await fetch('/api/designs');
  const data = await r.json();
  disenosMios = data.disenos;
  destinosLista = data.destinos || [];
  purgarSeleccion('mios', disenosMios);
  carpetaMiosTexto = data.carpeta;
  if(data.config) config = data.config;
  // el precio guardado manda; si nunca se tocó, el que traen los .3mf
  document.getElementById('precio').value =
    config.precio_kg != null ? config.precio_kg : (data.precio_sugerido || precioKg());
  pintarPaquetes();
  actualizarPestanas();
  if(esMio()){
    document.getElementById('carpeta').textContent = carpetaMiosTexto;
    render();
  }
}

async function cargarDescargas(){
  const r = await fetch('/api/downloads');
  const data = await r.json();
  disenosDescargas = data.disenos;
  purgarSeleccion('descargas', disenosDescargas);
  descargasCargadas = true;
  carpetaDescargasTexto = data.carpeta;
  actualizarPestanas();
  if(vista==='descargas'){
    document.getElementById('carpeta').textContent = carpetaDescargasTexto;
    render();
  }
}

/* Grupo, título y una línea de qué hay en cada vista. */
const CABEZAS = {
  cargados:     ['Catálogo', 'Cargados', 'Lo que está en venta: la raíz y las carpetas de producto.'],
  prueba:       ['Catálogo', 'En prueba', 'Productos que todavía se están probando antes de publicarlos.'],
  empresarial:  ['Catálogo', 'Empresarial', 'Diseños para empresas: regalos y pedidos corporativos.'],
  desahuciados: ['Catálogo', 'Desahuciados', 'Lo que dejaste de vender. Sigue aquí por si vuelve.'],
  crear:        ['Taller', 'Crear', 'Recipientes paramétricos con el motor de generadores.'],
  descargas:    ['Taller', 'Descargas', 'Los .3mf que bajaste; tráelos a tu carpeta para trabajarlos.'],
  negocio:      ['Negocio', 'Mi negocio', 'El cierre del mes: ventas, gastos y precios.'],
  finanzas:     ['Negocio', 'Finanzas', 'Todo lo que compras para el negocio, mes a mes.'],
};

function cambiarVista(v){
  vista = VISTAS.includes(v) ? v : 'cargados';
  v = vista;
  guardarLocal('galeria.vista', v);
  VISTAS.forEach(k => {
    const b = document.getElementById('tab-'+k);
    b.classList.toggle('activo', v===k);
    if(v===k) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
  const [sobre, titulo, desc] = CABEZAS[v];
  document.getElementById('sobre').textContent = sobre;
  document.getElementById('titulo').textContent = titulo;
  document.getElementById('desc').textContent = desc;
  document.title = titulo + ' · Savia Raíz';
  document.getElementById('buscar').setAttribute('aria-label', 'Buscar en ' + titulo);
  // una edición de nombre a medias no sigue a otra pestaña
  renombrando = null;
  cerrarMenu();
  // la búsqueda es dentro de la etapa: al cambiar de pestaña empieza limpia
  busqueda = '';
  document.getElementById('buscar').value = '';
  document.getElementById('vistabar').style.display = hayTarjetas() ? '' : 'none';
  document.getElementById('filtro').style.display = v==='cargados' ? '' : 'none';

  const esCrear = v==='crear', esNegocio = v==='negocio', esFinanzas = v==='finanzas';
  document.getElementById('panelCrear').style.display = esCrear ? '' : 'none';
  document.getElementById('panelNegocio').style.display = esNegocio ? '' : 'none';
  document.getElementById('panelFinanzas').style.display = esFinanzas ? '' : 'none';
  document.getElementById('grid').style.display = hayTarjetas() ? '' : 'none';
  document.getElementById('btnTodo').style.display = hayTarjetas() ? '' : 'none';
  if(!hayTarjetas()){
    document.getElementById('empty').style.display = 'none';
    document.getElementById('carpeta').textContent = carpetaMiosTexto;
    actualizarBarra();      // esconde la barra flotante de selección
    if(esCrear) cargarCrear(); else if(esFinanzas) cargarFinanzas(); else cargarNegocio();
    return;
  }

  document.getElementById('carpeta').textContent =
    v==='descargas' ? carpetaDescargasTexto : carpetaMiosTexto;
  if(v==='descargas' && !descargasCargadas){
    cargarDescargas();
  } else {
    render();
    // lo seleccionado que esta pestaña no enseña deja de contar: si no, la
    // barra ofrecería borrar tarjetas que no están a la vista
    purgarSeleccion(claveSel(), listaVista);
    actualizarBarra();
  }
}

async function cargar(){
  if(vista==='crear'){
    pedirVista();
  } else if(vista==='negocio'){
    negCargado = false;
    await cargarNegocio();
  } else if(vista==='finanzas'){
    await cargarFinanzas();
  } else if(esMio()){
    await cargarMios();
  } else {
    await cargarDescargas();
  }
}

/* ---------------- Pestaña Finanzas ----------------
   Cada compra del negocio, con su comprobante. El registro vive en
   ~/.catalogo3d/finanzas (finanzas.py); aquí solo se captura y se ve. */
let fin = {compras: [], catalogos: null}, finMes = mesDeHoy(), finCargado = false;
let finEditando = null, finArchivoNuevo = null;
let finSel = {proveedor: 'MercadoLibre', categoria: 'Filamento', credito: false};
const FIN_MAX_COMPROBANTE = 10 * 1024 * 1024;
const FIN_EXT = ['pdf', 'jpg', 'jpeg', 'png', 'heic'];
const FIN_CAMPOS = {fecha: 'finFecha', concepto: 'finConcepto', monto: 'finMonto',
                    cantidad: 'finCantidad', nota: 'finNota', meses: 'finMeses'};
const ICONO_CLIP = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 11l-8.5 8.5a5 5 0 0 1-7-7L14 4a3.5 3.5 0 0 1 5 5l-8.5 8.5a2 2 0 0 1-3-3L15 7"/></svg>';

function hoyISO(){
  const f = new Date();
  return f.getFullYear() + '-' + String(f.getMonth()+1).padStart(2, '0') + '-' +
         String(f.getDate()).padStart(2, '0');
}
function numTxt(t){
  const n = parseFloat(String(t == null ? '' : t).replace(/[$, ]/g, ''));
  return isFinite(n) ? n : null;
}
function fmtNum(n){ return new Intl.NumberFormat('es-MX', {maximumFractionDigits: 3}).format(n); }

async function finPost(ruta, cuerpo){
  const r = await fetch(ruta, {method: 'POST', headers: {'Content-Type': 'application/json'},
                               body: JSON.stringify(cuerpo)});
  return r.json();
}

async function cargarFinanzas(intentar = true){
  let r;
  try{ r = await (await fetch('/api/finanzas')).json(); }
  catch(e){ toast('✗ No pude leer las compras'); return; }
  const falta = document.getElementById('finFalta');
  const si = document.getElementById('finSi');
  if(!r.ok){
    // sin módulo o con el registro dañado no se ofrece capturar: no se pisa nada
    falta.textContent = r.mensaje || 'No pude leer las compras.';
    falta.style.display = '';
    si.style.display = 'none';
    return;
  }
  falta.style.display = 'none';
  si.style.display = '';
  fin = r;
  if(!finCargado){ finCargado = true; finLimpiar(); }
  dibujarFinanzas();
  if(intentar && fin.conectado && fin.pendiente) finSincronizar('auto');
}

/* La más reciente arriba. El servidor ya las manda en el orden en que se
   capturaron, así que dentro del mismo día manda la posición. */
function finDelMes(){
  return fin.compras.map((c, k) => [c, k])
    .filter(([c]) => String(c.fecha).slice(0, 7) === finMes)
    .sort((a, b) => b[0].fecha.localeCompare(a[0].fecha) || b[1] - a[1])
    .map(([c]) => c);
}

function finCambiarMes(paso){
  finMes = mesVecino(finMes, paso);
  dibujarFinanzas();
}

function porKgDe(c){
  return c.categoria === 'Filamento' && c.unidad === 'kg' && c.cantidad > 0
    ? c.monto / c.cantidad : null;
}

function dibujarFinanzas(){
  facProgramar();
  const lista = finDelMes();
  finPendIds = new Set(finSinSync().map(c => c.id));
  pintarEstadoSheets();
  dibujarTarjetaDeuda();
  const enDeuda = finVista === 'deuda';
  document.getElementById('finVistaCompras').style.display = enDeuda ? 'none' : '';
  document.getElementById('finVistaDeuda').style.display = enDeuda ? '' : 'none';
  document.getElementById('finMesNav').style.display = enDeuda ? 'none' : '';
  document.getElementById('finVerCompras').setAttribute('aria-pressed', String(!enDeuda));
  document.getElementById('finVerDeuda').setAttribute('aria-pressed', String(enDeuda));
  if(enDeuda) dibujarDeuda();
  const nombre = nombreMes(finMes);
  document.getElementById('finMesNombre').textContent = nombre;
  document.getElementById('finTotalEt').textContent = 'Compras de ' + nombre.split(' ')[0];
  const total = lista.reduce((s, c) => s + c.monto, 0);
  const conFactura = lista.filter(c => c.factura).length;
  document.getElementById('finTotal').textContent = fmtCosto(total);
  document.getElementById('finTotalPie').textContent = lista.length
    ? `${lista.length} ${lista.length === 1 ? 'compra' : 'compras'} · ${conFactura} con factura`
    : 'Sin compras todavía';

  // filamento: solo lo comprado en kg sirve para el promedio
  const fil = lista.filter(c => porKgDe(c) != null);
  const kg = fil.reduce((s, c) => s + c.cantidad, 0);
  const pagado = fil.reduce((s, c) => s + c.monto, 0);
  document.getElementById('finKg').textContent = fmtNum(kg) + ' kg';
  document.getElementById('finKgPie').textContent = kg
    ? 'promedio ' + fmtCosto(pagado / kg) + ' por kg' : 'Sin compras de filamento en kg';

  const porCat = {};
  lista.forEach(c => { porCat[c.categoria] = (porCat[c.categoria] || 0) + c.monto; });
  const cats = (fin.catalogos ? fin.catalogos.categorias : Object.keys(porCat))
    .filter(k => porCat[k]);
  const max = Math.max(1, ...cats.map(k => porCat[k]));
  document.getElementById('finBarras').innerHTML = cats.length
    ? cats.map(k => `<div class="barra-cat"><span class="nom">${escapa(k)}</span>
        <span class="riel"><i style="width:${Math.max(2, porCat[k] / max * 100).toFixed(1)}%"></i></span>
        <b>${fmtCosto(porCat[k])}</b></div>`).join('')
    : '<span class="pie">Nada todavía este mes.</span>';

  document.getElementById('finLista').innerHTML = lista.length
    ? lista.map(filaCompraHTML).join('')
    : `<div class="fin-vacia">Todavía no hay compras en ${escapa(nombre)}.</div>`;
}

function filaCompraHTML(c){
  const p = c.fecha.split('-').map(Number);
  const mes = new Date(p[0], p[1]-1, p[2]).toLocaleDateString('es-MX', {month: 'short'}).replace('.', '');
  const detalle = [c.proveedor, c.categoria];
  if(c.cantidad != null){
    const plural = c.cantidad !== 1 && (c.unidad === 'pieza' || c.unidad === 'paquete');
    detalle.push(fmtNum(c.cantidad) + (c.unidad ? ' ' + c.unidad + (plural ? 's' : '') : ''));
  }
  const kg = porKgDe(c);
  if(kg != null) detalle.push(fmtEntero(kg) + '/kg');
  const concepto = escapa(c.concepto);
  return `<div class="compra${finEditando === c.id ? ' editando' : ''}">
      <div class="dia"><b>${String(p[2]).padStart(2, '0')}</b><span>${mes}</span></div>
      <div class="que"><b title="${escapaAttr(c.concepto)}">${concepto}</b>
        <span${c.nota ? ` title="${escapaAttr(c.nota)}"` : ''}>${escapa(detalle.join(' · '))}${c.nota ? ' · 📝' : ''}</span></div>
      <div class="cuanto">${finSaldo.get(c.id) > 0.004 ? `<span class="etq-debe">debe ${fmtCosto(finSaldo.get(c.id))}</span>` : ''}${finPendIds.has(c.id) ? '<span class="etq-pend">sin sincronizar</span>' : ''}${c.factura ? '<span class="etq-factura">factura</span>' : ''}<b>${fmtCosto(c.monto)}</b></div>
      <div class="acc">
        ${c.comprobante
          ? `<a href="/api/finanzas/comprobante?id=${c.id}" target="_blank" rel="noopener"
                aria-label="Ver comprobante de ${escapaAttr(c.concepto)}" title="Ver comprobante">${ICONO_CLIP}</a>`
          : '<span class="hueco"></span>'}
        <button type="button" onclick="finEditar('${c.id}')" aria-label="Editar ${escapaAttr(c.concepto)}"
                title="Editar"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/></svg></button>
        <button type="button" class="borrar" onclick="finBorrar('${c.id}')"
                aria-label="Borrar ${escapaAttr(c.concepto)}" title="Borrar"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16"/><path d="M9 7V4h6v3"/><path d="M6 7l1 13h10l1-13"/></svg></button>
      </div>
    </div>`;
}

/* ---------- Formulario ---------- */
function finPintarChips(){
  const cat = fin.catalogos || {proveedores: [], categorias: []};
  const chips = (lista, campo) => lista.map((x, k) =>
    `<button type="button" aria-pressed="${finSel[campo] === x}"
             onclick="finElegir('${campo}', ${k})">${escapa(x)}</button>`).join('');
  document.getElementById('finProveedores').innerHTML = chips(cat.proveedores, 'proveedor');
  document.getElementById('finCategorias').innerHTML = chips(cat.categorias, 'categoria');
  document.getElementById('finPago').innerHTML = [['Pagada', false], ['Pendiente', true]].map(([txt, v]) =>
    `<button type="button" aria-pressed="${!!finSel.credito === v}" onclick="finElegirPago(${v})">${txt}</button>`).join('');
  document.getElementById('finMesesCampo').style.display = finSel.credito ? '' : 'none';
}

/* Pendiente = la compra quedó a deber (tarjeta o a meses): entra a la deuda. */
function finElegirPago(credito){
  finSel.credito = credito;
  finQuitarError('credito');
  if(!credito) finQuitarError('meses');
  finPintarChips();
}

function finElegir(campo, k){
  const lista = campo === 'proveedor' ? fin.catalogos.proveedores : fin.catalogos.categorias;
  finSel[campo] = lista[k];
  // el filamento se compra por kilo
  const unidad = document.getElementById('finUnidad');
  if(campo === 'categoria' && finSel.categoria === 'Filamento' && !unidad.value) unidad.value = 'kg';
  finPintarChips();
  finPorKg();
}

function finPorKg(){
  const cant = numTxt(document.getElementById('finCantidad').value);
  const monto = numTxt(document.getElementById('finMonto').value);
  const ok = finSel.categoria === 'Filamento' && document.getElementById('finUnidad').value === 'kg'
             && cant > 0 && monto > 0;
  document.getElementById('finPorKg').style.display = ok ? '' : 'none';
  if(ok) document.getElementById('finPorKgN').textContent = fmtCosto(monto / cant) + ' por kg';
}

function finQuitarError(campo){
  const err = document.getElementById('finErr-' + campo);
  if(err) err.textContent = '';
  const input = document.getElementById(FIN_CAMPOS[campo]);
  if(input) input.removeAttribute('aria-invalid');
}

function finMostrarErrores(errores){
  let primero = null;
  const sueltos = [];
  Object.keys(errores).forEach(campo => {
    const input = document.getElementById(FIN_CAMPOS[campo]);
    if(input){
      document.getElementById('finErr-' + campo).textContent = errores[campo];
      input.setAttribute('aria-invalid', 'true');
      if(!primero) primero = input;
    } else {
      const err = document.getElementById('finErr-' + campo);
      if(err) err.textContent = errores[campo];
      sueltos.push(errores[campo]);
    }
  });
  if(primero) primero.focus();
  toast('✗ ' + (sueltos[0] || 'Revisa los campos marcados'), null, 4000);
}

function finPintarAdjunto(){
  const z = document.getElementById('finAdjuntar');
  const actual = finEditando && (fin.compras.find(c => c.id === finEditando) || {}).comprobante;
  z.classList.toggle('lleno', !!(finArchivoNuevo || actual));
  if(finArchivoNuevo){
    z.innerHTML = ICONO_CLIP + `<span class="arch">${escapa(finArchivoNuevo.name)}</span>` +
      `<button type="button" class="quitar" aria-label="Quitar el comprobante"
               onclick="event.stopPropagation(); finArchivoNuevo = null; finPintarAdjunto()">✕</button>`;
  } else if(actual){
    z.innerHTML = ICONO_CLIP + '<span class="arch">Comprobante adjunto · toca para cambiarlo</span>';
  } else {
    z.innerHTML = ICONO_CLIP + '<span>Adjuntar comprobante (PDF o foto)</span>';
  }
}

function finElegirArchivo(f){
  if(!f) return;
  const ext = (f.name.split('.').pop() || '').toLowerCase();
  if(!FIN_EXT.includes(ext) || f.size > FIN_MAX_COMPROBANTE || !f.size){
    toast('✗ Solo PDF o foto de hasta 10 MB', null, 4000);
    return;
  }
  finArchivoNuevo = f;
  finPintarAdjunto();
}

function finLeerArchivo(f){
  return new Promise((ok, mal) => {
    const lector = new FileReader();
    lector.onload = () => ok(lector.result);
    lector.onerror = () => mal(lector.error);
    lector.readAsDataURL(f);
  });
}

function finLimpiar(){
  finEditando = null;
  finArchivoNuevo = null;
  ['finConcepto', 'finCantidad', 'finMonto', 'finNota'].forEach(id => document.getElementById(id).value = '');
  document.getElementById('finFecha').value = hoyISO();
  document.getElementById('finFactura').checked = false;
  finSel.credito = false;
  document.getElementById('finMeses').value = '';
  document.getElementById('finUnidad').value = finSel.categoria === 'Filamento' ? 'kg' : '';
  Object.keys(FIN_CAMPOS).forEach(finQuitarError);
  document.getElementById('finFormTitulo').textContent = 'Registrar compra';
  document.getElementById('finGuardarBtn').textContent = 'Guardar compra';
  document.getElementById('finCancelar').style.display = 'none';
  document.getElementById('finForm').classList.remove('editando');
  document.querySelectorAll('.compra.editando').forEach(x => x.classList.remove('editando'));
  finPintarChips();
  finPintarAdjunto();
  finPorKg();
}

function finEditar(id){
  const c = fin.compras.find(x => x.id === id);
  if(!c) return;
  finLimpiar();
  finEditando = id;
  finSel = {proveedor: c.proveedor, categoria: c.categoria, credito: !!c.credito};
  document.getElementById('finConcepto').value = c.concepto;
  document.getElementById('finFecha').value = c.fecha;
  document.getElementById('finCantidad').value = c.cantidad != null ? c.cantidad : '';
  document.getElementById('finUnidad').value = c.unidad || '';
  document.getElementById('finMonto').value = c.monto;
  document.getElementById('finFactura').checked = !!c.factura;
  document.getElementById('finNota').value = c.nota || '';
  document.getElementById('finMeses').value = c.meses || '';
  document.getElementById('finFormTitulo').textContent = 'Editar compra';
  document.getElementById('finGuardarBtn').textContent = 'Guardar cambios';
  document.getElementById('finCancelar').style.display = '';
  const form = document.getElementById('finForm');
  form.classList.add('editando');
  finPintarChips();
  finPintarAdjunto();
  finPorKg();
  dibujarFinanzas();          // marca la fila que se está editando
  form.scrollIntoView({behavior: 'smooth', block: 'start'});
  document.getElementById('finConcepto').focus({preventScroll: true});
}

async function finGuardar(){
  const btn = document.getElementById('finGuardarBtn');
  const editando = finEditando;
  const compra = {
    id: editando,
    fecha: document.getElementById('finFecha').value,
    proveedor: finSel.proveedor,
    categoria: finSel.categoria,
    concepto: document.getElementById('finConcepto').value,
    cantidad: document.getElementById('finCantidad').value,
    unidad: document.getElementById('finUnidad').value,
    monto: document.getElementById('finMonto').value,
    factura: document.getElementById('finFactura').checked,
    nota: document.getElementById('finNota').value,
    credito: !!finSel.credito,
    meses: finSel.credito ? document.getElementById('finMeses').value : '',
  };
  btn.disabled = true;
  try{
    const r = await finPost('/api/finanzas/guardar', {compra});
    if(!r.ok){
      if(r.errores) finMostrarErrores(r.errores);
      else toast('✗ ' + (r.mensaje || 'No se pudo guardar'), null, 5000);
      return;
    }
    let aviso = editando ? '✓ Compra actualizada' : '✓ Compra guardada';
    if(finArchivoNuevo){
      // la compra ya quedó; si el comprobante falla, se dice y no se pierde nada
      let sub;
      try{
        sub = await finPost('/api/finanzas/comprobante', {id: r.compra.id,
          nombre: finArchivoNuevo.name, base64: await finLeerArchivo(finArchivoNuevo)});
      }catch(e){ sub = {ok: false, mensaje: 'no se pudo leer el archivo'}; }
      if(!sub.ok) aviso = '✓ Compra guardada, pero sin comprobante: ' + sub.mensaje;
    }
    finMes = r.compra.fecha.slice(0, 7);
    finLimpiar();
    await cargarFinanzas(false);
    toast(aviso, null, aviso.length > 30 ? 6000 : 2500);
    finSincronizar('auto');
  }catch(e){
    toast('✗ Error de conexión');
  }finally{
    btn.disabled = false;
  }
}

async function finBorrar(id){
  const c = fin.compras.find(x => x.id === id);
  if(!c) return;
  let extra = c.comprobante ? ' También se borra su comprobante.' : '';
  const abonado = (fin.abonos || []).reduce((s, a) =>
    s + a.partes.filter(p => p.compra === id).reduce((t, p) => t + p.monto, 0), 0);
  if(abonado > 0.004) extra += ` Se quitan también los ${fmtCosto(abonado)} que le abonaste.`;
  if(!confirm(`¿Borrar «${c.concepto}» (${fmtCosto(c.monto)})?${extra}`)) return;
  try{
    const r = await finPost('/api/finanzas/borrar', {id});
    if(!r.ok){ toast('✗ ' + (r.mensaje || 'No se pudo borrar')); return; }
    if(finEditando === id) finLimpiar();
    await cargarFinanzas(false);
    toast('✓ Compra borrada');
    finSincronizar('auto');
  }catch(e){ toast('✗ Error de conexión'); }
}

/* ---------- Deuda ----------
   Una compra puede quedar pendiente (tarjeta o a meses). El abono del día
   se reparte en la fila de pago: termina la que se está pagando y lo que
   sobra empieza la siguiente. Todo lo calcula finanzas.py; aquí se pinta. */
let finVista = 'compras', abonoCompra = null, abonoTimer = null, abonoPedido = 0;
let finSaldo = new Map();

function fechaCorta(iso){
  const p = String(iso || '').split('-').map(Number);
  if(p.length < 3 || !p[0]) return '';
  return p[2] + ' ' + new Date(p[0], p[1]-1, p[2]).toLocaleDateString('es-MX', {month: 'short'}).replace('.', '');
}
function mesCorto(m){
  const p = m.split('-').map(Number);
  return new Date(p[0], p[1]-1, 1).toLocaleDateString('es-MX', {month: 'short'}).replace('.', '');
}

function finVer(v){
  finVista = v;
  dibujarFinanzas();
}

function dibujarTarjetaDeuda(){
  const d = fin.deuda;
  finSaldo = new Map();
  if(!d){ return; }
  d.fila.concat(d.a_meses).forEach(c => finSaldo.set(c.id, c.saldo));
  document.getElementById('finDeudaTotal').textContent = fmtEntero(d.total);
  let pie;
  if(d.terminando) pie = `Terminando: ${d.terminando.concepto} · faltan ${fmtCosto(d.terminando.saldo)}`;
  else if(d.a_meses.length) pie = 'Solo compras a meses';
  else pie = 'No debes nada';
  document.getElementById('finDeudaPie').textContent = pie;
  document.getElementById('finAbonarBtn').disabled = !d.fila.length;
  document.getElementById('finOrdenBtn').style.display = d.fila.length > 1 ? '' : 'none';
}

function filaPendHTML(c, k, aMeses){
  const pct = c.monto ? Math.min(100, c.abonado / c.monto * 100) : 0;
  const detalle = aMeses
    ? `${fmtCosto(c.mensualidad)} al mes · van ${c.van} de ${c.meses}`
    : [fechaCorta(c.fecha), c.categoria, c.abonado ? 'abonado ' + fmtCosto(c.abonado) + ' de ' + fmtCosto(c.monto) : ''].filter(Boolean).join(' · ');
  const nombre = escapaAttr(c.concepto);
  const botones = aMeses
    ? `<button type="button" class="btn" onclick="abrirAbono('${c.id}')">Pagar mensualidad</button>`
    : (k > 0 ? `<button type="button" class="btn" onclick="finPrimero('${c.id}')" title="Que el abono del día empiece por esta">Primero</button>` : '') +
      `<button type="button" class="btn" onclick="abrirAbono('${c.id}')" aria-label="Abonar directo a ${nombre}">Abonar</button>`;
  return `<div class="pend">
      <span class="n${aMeses ? ' chica' : (k === 0 ? ' primera' : '')}">${aMeses ? c.van + '/' + c.meses : k + 1}</span>
      <div class="que"><b title="${nombre}">${escapa(c.concepto)}</b><span>${escapa(detalle)}</span>
        <div class="avance" aria-hidden="true"><i style="width:${pct.toFixed(1)}%"></i></div></div>
      <div class="lado"><b>debe ${fmtCosto(c.saldo)}</b><span class="botones">${botones}</span></div>
    </div>`;
}

function abonoHTML(a){
  const p = a.fecha.split('-').map(Number);
  const mes = new Date(p[0], p[1]-1, p[2]).toLocaleDateString('es-MX', {month: 'short'}).replace('.', '');
  const reparto = a.partes.map(x => `${x.concepto} ${fechaCorta(x.fecha)} ${fmtCosto(x.monto)}`).join(' · ');
  return `<div class="abono">
      <div class="dia"><b>${String(p[2]).padStart(2, '0')}</b><span>${mes}</span></div>
      <div class="que"><b>${fmtCosto(a.monto)}</b><span>${escapa((a.nota ? a.nota + ' · ' : '') + reparto)}</span></div>
      <span></span>
      <div class="acc"><button type="button" class="borrar" onclick="finBorrarAbono('${a.id}')"
          aria-label="Borrar el abono de ${fmtCosto(a.monto)} del ${fechaCorta(a.fecha)}" title="Borrar abono"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16"/><path d="M9 7V4h6v3"/><path d="M6 7l1 13h10l1-13"/></svg></button></div>
    </div>`;
}

function dibujarDeuda(){
  const d = fin.deuda;
  if(!d) return;
  const pendientes = d.fila.length + d.a_meses.length;
  document.getElementById('finDDebes').textContent = fmtEntero(d.total);
  document.getElementById('finDDebesPie').textContent = pendientes
    ? `${pendientes} ${pendientes === 1 ? 'compra pendiente' : 'compras pendientes'}` : 'No debes nada';
  document.getElementById('finDAbonarBtn').disabled = !d.fila.length;
  document.getElementById('finDOrdenBtn').style.display = d.fila.length > 1 ? '' : 'none';
  document.getElementById('finDTerm').textContent = d.terminando ? fmtEntero(d.terminando.saldo) : '—';
  document.getElementById('finDTermPie').textContent = d.terminando
    ? `le falta a ${d.terminando.concepto} (${fechaCorta(d.terminando.fecha)})` : 'Nada en la fila';
  const hoy = mesDeHoy();
  const esteMes = d.por_mes.find(m => m.mes === hoy) || {abonado: 0, entro: 0};
  const nAb = d.abonos.filter(a => a.fecha.slice(0, 7) === hoy).length;
  document.getElementById('finDMesEt').textContent = 'Abonado en ' + nombreMes(hoy).split(' ')[0];
  document.getElementById('finDMes').textContent = fmtEntero(esteMes.abonado);
  document.getElementById('finDMesPie').textContent =
    `${nAb} ${nAb === 1 ? 'abono' : 'abonos'} · entraron ${fmtCosto(esteMes.entro)} a la deuda`;

  const meses = d.por_mes.slice(-12);
  const max = Math.max(1, ...meses.map(m => m.cierre));
  document.getElementById('finCierres').innerHTML = meses.length
    ? meses.map(m => {
        const mov = [m.entro ? '+' + fmtEntero(m.entro) : '', m.abonado ? '−' + fmtEntero(m.abonado) : ''].filter(Boolean).join(' ');
        return `<div class="cierre${m.mes === hoy ? ' actual' : ''}" title="${escapaAttr(nombreMes(m.mes) + ': entró ' + fmtCosto(m.entro) + ', abonaste ' + fmtCosto(m.abonado) + ', cerró en ' + fmtCosto(m.cierre))}">
          <span class="v">${fmtEntero(m.cierre)}</span>
          <span class="col" style="height:${Math.max(2, m.cierre / max * 140).toFixed(0)}px"></span>
          <span class="m">${mesCorto(m.mes)}</span>
          <span class="mov">${mov || '&nbsp;'}</span></div>`;
      }).join('')
    : '<span class="pie">Todavía no hay deuda. Al registrar una compra, márcala «Pendiente» si no la pagaste completa.</span>';

  document.getElementById('finFila').innerHTML = d.fila.length
    ? d.fila.map((c, k) => filaPendHTML(c, k, false)).join('')
    : '<div class="fin-vacia">No hay compras pendientes en la fila.</div>';
  document.getElementById('finAMesesCaja').style.display = d.a_meses.length ? '' : 'none';
  document.getElementById('finAMeses').innerHTML = d.a_meses.map((c, k) => filaPendHTML(c, k, true)).join('');
  document.getElementById('finAbonos').innerHTML = d.abonos.length
    ? d.abonos.map(abonoHTML).join('')
    : '<div class="fin-vacia">Todavía no hay abonos.</div>';
}

/* Cambiar orden: la fila de pago con «Hacer principal», «Subir» y «Bajar».
   Cada cambio se guarda al momento; la hoja se actualiza al cerrar. */
let ordenCambio = false, ordenOcupado = false;

function abrirOrden(){
  ordenCambio = false;
  ordenPintar();
  document.getElementById('modalOrden').classList.add('show');
}

function cerrarOrden(){
  const m = document.getElementById('modalOrden');
  if(!m.classList.contains('show')) return;
  m.classList.remove('show');
  if(ordenCambio) finSincronizar('auto');
}

function ordenPintar(){
  const fila = (fin.deuda && fin.deuda.fila) || [];
  const n = fila.length;
  document.getElementById('ordenLista').innerHTML = fila.map((c, k) => {
    const nombre = escapaAttr(c.concepto);
    const acc = k === 0 ? '' :
      `<button type="button" class="btn" onclick="ordenMover('${c.id}','principal')" aria-label="Hacer principal ${nombre}">Hacer principal</button>
       <button type="button" class="btn" onclick="ordenMover('${c.id}','subir')" aria-label="Subir ${nombre}">Subir</button>`;
    const bajar = k < n - 1
      ? `<button type="button" class="btn" onclick="ordenMover('${c.id}','bajar')" aria-label="Bajar ${nombre}">Bajar</button>` : '';
    const detalle = (k === 0 ? '<span class="etq">Principal · </span>' : '') +
      escapa(fechaCorta(c.fecha) + ' · faltan ' + fmtCosto(c.saldo));
    return `<li class="${k === 0 ? 'principal' : ''}"><span class="n">${k + 1}</span>
      <div class="que"><b title="${nombre}">${escapa(c.concepto)}</b><span>${detalle}</span></div>
      <div class="mover">${acc}${bajar}</div></li>`;
  }).join('') || '<li>No hay compras pendientes en la fila.</li>';
}

async function ordenMover(id, como){
  if(ordenOcupado) return;
  const ids = fin.deuda.fila.map(c => c.id);
  const i = ids.indexOf(id);
  if(i < 0) return;
  ids.splice(i, 1);
  const destino = como === 'principal' ? 0 : como === 'subir' ? i - 1 : i + 1;
  ids.splice(Math.max(0, Math.min(destino, ids.length)), 0, id);
  ordenOcupado = true;
  try{
    const r = await finPost('/api/finanzas/orden', {ids});
    if(!r.ok){ toast('✗ ' + r.mensaje); return; }
    ordenCambio = true;
    await cargarFinanzas(false);
    ordenPintar();
    if(como === 'principal'){
      const c = fin.deuda.fila[0];
      toast('✓ El próximo abono empieza por ' + c.concepto);
    }
  }catch(e){ toast('✗ Error de conexión'); }
  finally{ ordenOcupado = false; }
}

async function finPrimero(id){
  try{
    const r = await finPost('/api/finanzas/primero', {id});
    if(!r.ok){ toast('✗ ' + r.mensaje); return; }
    await cargarFinanzas(false);
    toast('✓ El próximo abono empieza por esa compra');
    finSincronizar('auto');
  }catch(e){ toast('✗ Error de conexión'); }
}

async function finBorrarAbono(id){
  const a = fin.deuda && fin.deuda.abonos.find(x => x.id === id);
  if(!a) return;
  if(!confirm(`¿Borrar el abono de ${fmtCosto(a.monto)} del ${fechaCorta(a.fecha)}? Lo que pagó vuelve a deberse.`)) return;
  try{
    const r = await finPost('/api/finanzas/abono/borrar', {id});
    if(!r.ok){ toast('✗ ' + r.mensaje); return; }
    await cargarFinanzas(false);
    toast('✓ Abono borrado');
    finSincronizar('auto');
  }catch(e){ toast('✗ Error de conexión'); }
}

/* ---------- Diálogo Abonar ----------
   Sin compra: abono del día, en cascada. Con compra: directo a esa (así se
   paga la mensualidad de algo a meses). */
function abrirAbono(compraId){
  const d = fin.deuda;
  if(!d) return;
  abonoCompra = compraId || null;
  const c = abonoCompra ? d.fila.concat(d.a_meses).find(x => x.id === abonoCompra) : null;
  if(abonoCompra && !c) return;
  document.getElementById('abonoTitulo').textContent = c ? 'Abonar a ' + c.concepto : 'Abono del día';
  document.getElementById('abonoHint').textContent = c
    ? `Debe ${fmtCosto(c.saldo)}. El abono va directo a esta compra, fuera de la fila.`
    : 'Se reparte en la fila de pago: termina la compra que estás pagando y lo que sobra empieza la siguiente.';
  const monto = c && c.mensualidad ? Math.min(c.mensualidad, c.saldo) : '';
  document.getElementById('abonoMonto').value = monto ? String(Math.round(monto * 100) / 100) : '';
  document.getElementById('abonoFecha').value = hoyISO();
  document.getElementById('abonoNota').value = '';
  abonoPintar([], 0);
  abonoErrores({});
  document.getElementById('modalAbono').classList.add('show');
  document.getElementById('abonoMonto').focus();
  if(monto) abonoPedirVista();
}

function cerrarAbono(){
  clearTimeout(abonoTimer);
  abonoPedido++;
  document.getElementById('modalAbono').classList.remove('show');
}

function abonoErrores(errores){
  ['monto', 'fecha', 'nota'].forEach(k => {
    document.getElementById('abonoErr-' + k).textContent = errores[k] || '';
    const input = document.getElementById('abono' + k.charAt(0).toUpperCase() + k.slice(1));
    if(errores[k]) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid');
  });
  if(errores.compra) toast('✗ ' + errores.compra, null, 4000);
}

function abonoPintar(partes, sobrante){
  document.getElementById('abonoRepartoEt').style.display = partes.length ? '' : 'none';
  document.getElementById('abonoReparto').innerHTML = partes.map(p => {
    const queda = Math.round((p.saldo_antes - p.monto) * 100) / 100;
    const verbo = p.termina ? 'termina' : (p.empieza ? 'empieza' : 'abona a');
    return `<li><b class="m">${fmtCosto(p.monto)}</b>
      <span class="que">${verbo} <b>${escapa(p.concepto)}</b> <span>${fechaCorta(p.fecha)}</span></span>
      ${p.termina ? '<span class="etq-termina">queda pagada</span>' : `<span class="etq-queda">le quedan ${fmtCosto(queda)}</span>`}</li>`;
  }).join('');
  const sobra = document.getElementById('abonoSobra');
  sobra.style.display = sobrante > 0.004 ? '' : 'none';
  sobra.textContent = `Sobran ${fmtCosto(sobrante)}: ya no hay más compras en la fila. Esa parte no se guarda.`;
}

function abonoVista(){
  abonoErrores({});
  clearTimeout(abonoTimer);
  abonoTimer = setTimeout(abonoPedirVista, 250);
}

async function abonoPedirVista(){
  const n = numTxt(document.getElementById('abonoMonto').value);
  const pedido = ++abonoPedido;
  if(!(n > 0)){ abonoPintar([], 0); return; }
  let r;
  try{
    r = await finPost('/api/finanzas/abono', {monto: n, fecha: document.getElementById('abonoFecha').value,
                                              compra: abonoCompra, vista_previa: true});
  }catch(e){ return; }
  if(pedido !== abonoPedido) return;          // ya se escribió otra cosa
  if(!r.ok){ abonoPintar([], 0); abonoErrores(r.errores || {}); return; }
  abonoPintar(r.partes, r.sobrante);
}

async function abonoGuardar(){
  const btn = document.getElementById('abonoGuardarBtn');
  clearTimeout(abonoTimer);
  abonoPedido++;
  btn.disabled = true;
  try{
    const r = await finPost('/api/finanzas/abono', {
      monto: document.getElementById('abonoMonto').value,
      fecha: document.getElementById('abonoFecha').value,
      nota: document.getElementById('abonoNota').value,
      compra: abonoCompra});
    if(!r.ok){ abonoErrores(r.errores || {}); return; }
    cerrarAbono();
    await cargarFinanzas(false);
    const total = r.partes.reduce((s, p) => s + p.monto, 0);
    const terminadas = r.partes.filter(p => p.termina).length;
    let aviso = `✓ Abono de ${fmtCosto(total)} guardado`;
    if(terminadas) aviso += ` · ${terminadas === 1 ? 'terminaste 1 compra' : 'terminaste ' + terminadas + ' compras'}`;
    if(r.sobrante > 0.004) aviso += ` · sobraron ${fmtCosto(r.sobrante)}`;
    toast(aviso, null, 5000);
    finSincronizar('auto');
  }catch(e){
    toast('✗ Error de conexión');
  }finally{
    btn.disabled = false;
  }
}

/* ---------- Google Sheets ----------
   La hoja es un reflejo del registro. Se sincroniza sola al guardar, al
   borrar y al abrir la pestaña si quedó algo pendiente; si no hay internet,
   la compra ya está a salvo y se manda la siguiente vez. */
let finSincronizando = false, finPendIds = new Set(), finScript = '', finScriptViejo = false;
const ICONO_HOJA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M4 9h16"/><path d="M4 15h16"/><path d="M10 9v12"/></svg>';

/* Lo creado o editado después de la última vez que se mandó a la hoja. */
function finSinSync(){
  if(!fin.conectado || !fin.pendiente) return [];
  return fin.compras.filter(c => !fin.ultima_sync || (c.editada || c.creada || '') > fin.ultima_sync);
}

function pintarEstadoSheets(){
  const z = document.getElementById('finSheets');
  document.getElementById('finTraer').style.display = fin.conectado ? '' : 'none';
  document.getElementById('finHistorialBtn').style.display = fin.conectado ? '' : 'none';
  if(!fin.conectado){
    z.innerHTML = `<button type="button" class="sheets-btn" onclick="abrirSheets()">${ICONO_HOJA}Conectar Google Sheets</button>`;
  } else if(finSincronizando){
    z.innerHTML = '<div class="sheets-chip"><span class="punto gris"></span><span>Sincronizando con Google Sheets…</span></div>';
  } else if(finScriptViejo){
    z.innerHTML = `<div class="sheets-chip ambar"><span class="punto"></span><span>El script de la hoja es viejo</span>
      <button type="button" class="mini" onclick="abrirSheets()">Actualizar</button></div>`;
  } else if(fin.pendiente){
    const n = finSinSync().length;
    const txt = n ? `${n} sin sincronizar con Google Sheets` : 'Cambios sin sincronizar con Google Sheets';
    z.innerHTML = `<div class="sheets-chip ambar"><span class="punto"></span><span>${txt}</span>
      <button type="button" class="mini" onclick="finSincronizar('manual')">Sincronizar</button></div>`;
  } else {
    z.innerHTML = `<button type="button" class="sheets-chip verde" onclick="abrirSheets()"
      title="Ver o cambiar la conexión">${ICONO_HOJA}Sincronizado con Google Sheets</button>`;
  }
}

/* modo: 'auto' avisa solo si entró algo o falló algo que no es la red;
   'manual' siempre avisa; 'traer' lo dice en el idioma de «Traer de la hoja». */
async function finSincronizar(modo){
  if(!fin.conectado || finSincronizando) return null;
  finSincronizando = true;
  pintarEstadoSheets();
  let r;
  try{ r = await finPost('/api/finanzas/sincronizar', {}); }
  catch(e){ r = {ok: false, mensaje: 'Se perdió la conexión con la galería'}; }
  finSincronizando = false;
  finScriptViejo = !!r.viejo;
  await cargarFinanzas(false);
  if(r.ok){
    if(modo === 'traer'){
      let m = `✓ De la hoja: ${r.entraron} ${r.entraron === 1 ? 'entró' : 'entraron'} · ` +
              `${r.saltadas} ya ${r.saltadas === 1 ? 'estaba' : 'estaban'}`;
      if(r.por_revisar) m += ` · ${r.por_revisar} por revisar en la pestaña «Por revisar» de la hoja`;
      toast(m, null, 6000);
    } else if(modo === 'manual' || r.entraron || r.por_revisar){
      toast('✓ ' + r.mensaje, null, 5000);
    }
  } else if(r.viejo){
    if(modo !== 'auto') abrirSheets();
    else toast('✗ ' + r.mensaje, null, 6000);
  } else if(modo !== 'auto' || !r.sin_red){
    toast('✗ ' + r.mensaje, null, 6000);
  }
  return r;
}

function finTraer(){ return finSincronizar('traer'); }

/* Traer historial: lee una pestaña del usuario («Salvia gastos») sin
   cambiarla, enseña por mes lo que entraría con su categoría propuesta y el
   cuadre contra «Total Deuda General», y solo al confirmar lo guarda. */
let histDatos = null, histLeyendo = false;

function abrirHistorial(){
  histDatos = null;
  document.getElementById('histCuerpo').innerHTML = '';
  histBoton();
  document.getElementById('modalHistorial').classList.add('show');
  histLeer();
}
function cerrarHistorial(){ document.getElementById('modalHistorial').classList.remove('show'); }

function histBoton(){
  const b = document.getElementById('histImportarBtn');
  const n = histDatos ? histDatos.nuevas : 0;
  b.disabled = !n;
  b.textContent = n ? `Importar ${n} ${n === 1 ? 'compra' : 'compras'}` : 'Importar';
}

function mesLargo(m){
  const p = m.split('-').map(Number);
  return new Date(p[0], p[1]-1, 1).toLocaleDateString('es-MX', {month: 'long', year: 'numeric'});
}

function histFilaHTML(c, cats){
  const estado = c.duplicada ? '<span class="etq-ya">Ya está</span>'
    : c.credito ? (c.saldo > 0 ? `<span class="etq-debe">debe ${fmtEntero(c.saldo)}</span>`
                               : '<span class="etq-pagada">Pagada con abonos</span>')
    : '<span class="etq-pagada">Pagada</span>';
  const opciones = cats.map(k => `<option${k === c.categoria ? ' selected' : ''}>${escapa(k)}</option>`).join('');
  return `<tr class="${c.duplicada ? 'ya' : ''}">
    <td class="f">${fechaCorta(c.fecha)}${c.sin_fecha ? '<span class="sin">sin fecha</span>' : ''}</td>
    <td>${escapa(c.concepto)}</td>
    <td class="n">${fmtEntero(c.monto)}</td>
    <td>${estado}</td>
    <td><select data-fila="${c.fila}" aria-label="Categoría de ${escapaAttr(c.concepto)}"
         ${c.duplicada ? 'disabled' : ''}>${opciones}</select></td></tr>`;
}

function histPintar(){
  const r = histDatos, z = document.getElementById('histCuerpo');
  const cats = (fin.catalogos && fin.catalogos.categorias) || [];
  const lista = xs => '<ul>' + xs.map(x =>
    `<li>Fila ${x.fila} · ${escapa(x.concepto)}: ${escapa(x.motivo)}</li>`).join('') + '</ul>';
  let h = `<div class="hist-nums">
      <div><span class="e">Compras que entrarían</span><span class="v">${r.nuevas}</span></div>
      <div><span class="e">Suman</span><span class="v">${fmtEntero(r.total_nuevas)}</span></div>
      <div><span class="e">Deuda que entraría</span><span class="v debe">${fmtEntero(r.deuda_nuevas)}</span></div>
    </div>`;
  h += `<div class="hist-cuadre ${r.cuadra ? '' : 'ambar'}">${escapa(r.frase)}` +
       (r.causas.length ? lista(r.causas) : '') + '</div>';
  if(r.duplicadas) h += `<p class="hint">${r.duplicadas} ya ${r.duplicadas === 1 ? 'estaba' : 'estaban'} en la galería: no se vuelven a importar.</p>`;
  if(r.avisos.length) h += `<div class="hist-cuadre ambar">No entran:${lista(r.avisos)}</div>`;
  r.meses.forEach(m => {
    const filas = r.compras.filter(c => c.fecha.slice(0, 7) === m.mes);
    h += `<section class="hist-mes"><h3>${mesLargo(m.mes)}
      <span class="d">${m.n} ${m.n === 1 ? 'compra' : 'compras'} · ${fmtEntero(m.total)}${m.deuda > 0 ? ' · quedan ' + fmtEntero(m.deuda) + ' por pagar' : ''}</span></h3>
      <div class="hist-tabla"><table class="hist"><thead><tr>
        <th>Fecha</th><th>Compra</th><th style="text-align:right">Monto</th><th>Estado</th><th>Categoría</th>
      </tr></thead><tbody>${filas.map(c => histFilaHTML(c, cats)).join('')}</tbody></table></div></section>`;
  });
  z.innerHTML = h;
  histBoton();
}

async function histLeer(){
  if(histLeyendo) return;
  histLeyendo = true;
  const btn = document.getElementById('histLeerBtn'), z = document.getElementById('histCuerpo');
  btn.disabled = true;
  btn.textContent = 'Leyendo…';
  z.innerHTML = '<p class="hint">Leyendo tu hoja…</p>';
  histDatos = null;
  histBoton();
  let r;
  try{ r = await finPost('/api/finanzas/historial', {accion: 'ver', hoja: document.getElementById('histHoja').value}); }
  catch(e){ r = {ok: false, mensaje: 'Se perdió la conexión con la galería'}; }
  histLeyendo = false;
  btn.disabled = false;
  btn.textContent = 'Leer';
  if(!r.ok || !r.n){
    z.innerHTML = `<div class="hist-cuadre ambar">${escapa(r.mensaje || 'No pude leer la pestaña')}</div>`;
    if(r.viejo){ finScriptViejo = true; pintarEstadoSheets(); }
    return;
  }
  histDatos = r;
  histPintar();
}

async function histImportar(){
  if(!histDatos || !histDatos.nuevas) return;
  const categorias = {};
  document.querySelectorAll('#histCuerpo select[data-fila]').forEach(s => {
    if(!s.disabled) categorias[s.dataset.fila] = s.value;
  });
  const b = document.getElementById('histImportarBtn');
  b.disabled = true;
  b.textContent = 'Importando…';
  let r;
  try{ r = await finPost('/api/finanzas/historial', {accion: 'importar', hoja: histDatos.hoja, categorias}); }
  catch(e){ r = {ok: false, mensaje: 'Se perdió la conexión con la galería'}; }
  if(!r.ok){
    toast('✗ ' + (r.mensaje || 'No se pudo importar'), null, 6000);
    histBoton();
    return;
  }
  cerrarHistorial();
  await cargarFinanzas(false);
  toast('✓ ' + r.mensaje, null, 6000);
}

async function abrirSheets(){
  let r;
  try{ r = await (await fetch('/api/finanzas/conexion')).json(); }
  catch(e){ toast('✗ Error de conexión'); return; }
  if(!r.ok){ toast('✗ ' + (r.mensaje || 'No pude preparar el script')); return; }
  finScript = r.script;
  // la vista enseña el principio del script con la clave tapada
  const NL = String.fromCharCode(10);
  const vista = finScript.split(NL).filter(l => !/^ ?[/*]/.test(l) && l.trim()).slice(0, 7).join(NL)
    .replace(/const SECRETO = '[^']*'/, "const SECRETO = '••••••••••••••••'") + NL + '…';
  document.getElementById('sheetsVista').textContent = vista;
  document.getElementById('sheetsCopiado').textContent = '';
  document.getElementById('sheetsUrl').value = r.url || '';
  const res = document.getElementById('sheetsResultado');
  if(finScriptViejo){
    res.className = 'resultado mal';
    res.textContent = 'El script que tiene tu hoja es de una versión anterior. Cópialo otra vez, ' +
      'pégalo encima del anterior y publica una versión nueva (paso 4). La URL no cambia.';
  } else {
    res.className = 'resultado' + (r.conectado ? ' bien' : '');
    res.textContent = r.conectado ? 'Ya está conectada. Puedes pegar otra URL si cambiaste la implementación.' : '';
  }
  document.getElementById('sheetsTitulo').textContent =
    r.conectado ? 'Conexión con Google Sheets' : 'Conectar Google Sheets';
  document.getElementById('modalSheets').classList.add('show');
  document.getElementById('sheetsUrl').focus();
}

function cerrarSheets(){ document.getElementById('modalSheets').classList.remove('show'); }

async function copiarScript(){
  const aviso = document.getElementById('sheetsCopiado');
  try{
    await navigator.clipboard.writeText(finScript);
  }catch(e){
    // sin permiso del portapapeles: a la antigua
    const area = document.createElement('textarea');
    area.value = finScript;
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    if(!ok){ aviso.textContent = 'No pude copiarlo; selecciónalo a mano'; return; }
  }
  aviso.textContent = '✓ Copiado';
}

async function probarSheets(){
  const btn = document.getElementById('sheetsProbar');
  const res = document.getElementById('sheetsResultado');
  btn.disabled = true;
  btn.textContent = 'Probando…';
  res.className = 'resultado';
  res.textContent = '';
  try{
    const r = await finPost('/api/finanzas/conexion', {url: document.getElementById('sheetsUrl').value});
    res.className = 'resultado ' + (r.ok ? 'bien' : 'mal');
    res.textContent = (r.ok ? '✓ ' : '✗ ') + r.mensaje;
    if(r.ok){
      finScriptViejo = false;
      await cargarFinanzas(false);
    }
  }catch(e){
    res.className = 'resultado mal';
    res.textContent = '✗ Se perdió la conexión con la galería';
  }finally{
    btn.disabled = false;
    btn.textContent = 'Probar y conectar';
  }
}

/* El comprobante también se puede soltar encima del formulario. */
(function(){
  const form = document.getElementById('finForm');
  let dentro = 0;
  form.addEventListener('dragenter', e => { e.preventDefault(); dentro++; form.classList.add('encima'); });
  form.addEventListener('dragover', e => e.preventDefault());
  form.addEventListener('dragleave', () => { if(--dentro <= 0){ dentro = 0; form.classList.remove('encima'); } });
  form.addEventListener('drop', e => {
    e.preventDefault();
    dentro = 0;
    form.classList.remove('encima');
    finElegirArchivo(e.dataTransfer.files[0]);
  });
})();

/* ---------------- Facturas del mes (Finanzas) ---------------- */
/* Las facturas se separan por mes (el de la fecha de la factura) para el
   contador. facturas.py lee el XML, junta PDF y XML, no repite folios y
   arma el paquete. */
let fac = {facturas: [], faltan: []}, facReloj = null, facCola = [], facActual = null;
const FAC_EXT = ['pdf', 'xml', 'jpg', 'jpeg', 'png'];

function facProgramar(){
  clearTimeout(facReloj);
  facReloj = setTimeout(facCargar, 120);
}

async function facCargar(){
  let r;
  try{ r = await (await fetch('/api/facturas?mes=' + finMes)).json(); }catch(e){ return; }
  const seccion = document.getElementById('facSeccion');
  if(!r.ok){
    seccion.style.display = r.falta ? 'none' : '';
    if(!r.falta) document.getElementById('facPie').textContent = r.mensaje || '';
    return;
  }
  seccion.style.display = '';
  fac = r;
  facPintar();
}

function facPintar(){
  const nombre = nombreMes(finMes);
  document.getElementById('facTitulo').textContent = 'Facturas de ' + nombre.split(' ')[0];
  let pie = fac.cuantas
    ? `${fac.cuantas} ${fac.cuantas === 1 ? 'factura' : 'facturas'} · suman ${fmtCosto(fac.suma)}`
    : 'Sin facturas este mes todavía';
  if(fac.hay_savia) pie += ' · se copian a SAVIA RAIZ/Facturas';
  else pie += ' · no encontré SAVIA RAIZ en el Escritorio: quedan solo aquí';
  document.getElementById('facPie').textContent = pie;
  const compras = finDelMes();
  const lista = document.getElementById('facLista');
  if(!fac.facturas.length){
    lista.innerHTML = '<p class="fac-vacio">Cuando subas una factura aparece aquí, en el mes de su fecha.</p>';
  }else{
    lista.innerHTML = fac.facturas.map(f => {
      const arch = f.de_compra
        ? `<a href="/api/finanzas/comprobante?id=${encodeURIComponent(f.compra)}" target="_blank" rel="noopener">Comprobante</a>`
        : f.archivos.map((a, i) => `<a href="/api/facturas/archivo?id=${f.id}&n=${i}" target="_blank" rel="noopener"
             title="${escapaAttr(a)}">${escapa((a.split('.').pop() || '').toUpperCase())}</a>`).join('');
      const avisos = (f.a_tu_nombre === false ? ' <span class="etq ambar">No viene a tu RFC</span>' : '') +
                     (f.origen === 'ml' ? ' <span class="etq">MercadoLibre</span>' : '');
      let liga;
      if(f.de_compra) liga = `<span class="sub">De la compra «${escapa(f.concepto)}»</span>`;
      else{
        liga = `<select aria-label="Compra ligada a la factura de ${escapaAttr(f.emisor)}" onchange="facLigar('${f.id}', this.value)">` +
          '<option value="">Sin compra ligada</option>' +
          compras.map(c => `<option value="${c.id}" ${c.id === f.compra ? 'selected' : ''}>${escapa(fechaCorta(c.fecha) + ' · ' + c.concepto + ' · ' + fmtCosto(c.monto))}</option>`).join('') +
          (f.compra && !compras.some(c => c.id === f.compra) ? `<option value="${f.compra}" selected>Compra de otro mes</option>` : '') +
          '</select>';
      }
      const menu = f.de_compra ? '<span></span>' : `<details class="fac-menu"><summary aria-label="Más opciones">⋯</summary>
          <div class="menu-caja">
            <label>Cambiar de mes<input type="month" value="${f.mes}" onchange="facMes('${f.id}', this.value)"></label>
            <label class="btn">Agregar PDF<input type="file" accept=".pdf,.jpg,.jpeg,.png" style="display:none"
                   onchange="facAgregar('${f.id}', this.files[0]); this.value=''"></label>
            <button type="button" class="btn" onclick="facBorrar('${f.id}')">Borrar</button>
          </div></details>`;
      return `<div class="fac-fila"><span class="fecha">${fechaCorta(f.fecha)}</span>
        <span class="emisor">${escapa(f.emisor)}${avisos}${f.rfc_emisor ? `<small>${escapa(f.rfc_emisor)}</small>` : ''}</span>
        <span class="total">${f.total == null ? '—' : fmtCosto(f.total)}</span>
        <span class="liga">${liga}</span>
        <span class="arch">${arch}${menu}</span></div>`;
    }).join('');
  }
  const det = document.getElementById('facFaltan');
  det.style.display = fac.faltan.length ? '' : 'none';
  document.getElementById('facFaltanTit').textContent =
    `Faltan ${fac.faltan.length} ${fac.faltan.length === 1 ? 'factura' : 'facturas'}`;
  document.getElementById('facFaltanLista').innerHTML = fac.faltan.map(x =>
    `<li>${fechaCorta(x.fecha)} · ${escapa(x.concepto || '')}${x.monto ? ' · ' + fmtCosto(x.monto) : ''} — <span class="sub">${escapa(x.motivo)}</span></li>`).join('');
}

async function facSubirHoja(){
  if(fin.conectado) try{ await finPost('/api/facturas/hoja', {}); }catch(e){}
}

async function facElegidos(lista){
  const archivos = Array.from(lista || []);
  if(!archivos.length) return;
  // los XML primero: así su PDF se junta con ellos
  archivos.sort((a, b) => (b.name.toLowerCase().endsWith('.xml') ? 1 : 0) - (a.name.toLowerCase().endsWith('.xml') ? 1 : 0));
  let nuevas = 0, juntadas = 0, repetidas = 0, otroMes = new Set();
  const problemas = [];
  facCola = [];
  for(const f of archivos){
    const ext = (f.name.split('.').pop() || '').toLowerCase();
    if(!FAC_EXT.includes(ext) || f.size > FIN_MAX_COMPROBANTE){
      problemas.push(f.name + ': solo PDF, XML o foto de hasta 10 MB');
      continue;
    }
    let b64;
    try{ b64 = await finLeerArchivo(f); }catch(e){ problemas.push(f.name + ': no lo pude leer'); continue; }
    let r;
    try{ r = await finPost('/api/facturas/subir', {nombre: f.name, base64: b64, mes: finMes}); }
    catch(e){ problemas.push(f.name + ': no llegó a la galería'); continue; }
    if(r.ok){
      if(r.juntada) juntadas++; else nuevas++;
      if(r.mes && r.mes !== finMes) otroMes.add(r.mes);
      if(r.copia && !r.copia.ok) problemas.push(r.copia.mensaje);
    }else if(r.repetida) repetidas++;
    else if(r.pide_datos) facCola.push({nombre: f.name, base64: b64});
    else problemas.push(f.name + ': ' + r.mensaje);
  }
  const partes = [];
  if(nuevas) partes.push(`${nuevas} ${nuevas === 1 ? 'factura nueva' : 'facturas nuevas'}`);
  if(juntadas) partes.push(`${juntadas} ${juntadas === 1 ? 'PDF junto a su XML' : 'PDF juntos a su XML'}`);
  if(repetidas) partes.push(`${repetidas} ya ${repetidas === 1 ? 'estaba' : 'estaban'}`);
  if(otroMes.size) partes.push('quedaron en ' + Array.from(otroMes).map(m => nombreMes(m)).join(', '));
  if(partes.length) toast('✓ ' + partes.join(' · '));
  if(problemas.length) toast('✗ ' + problemas.slice(0, 3).join(' · '), null, 7000);
  await facCargar();
  if(facCola.length) facPedirDatos();
  else facSubirHoja();
}

function facPedirDatos(){
  facActual = facCola.shift();
  if(!facActual){ cerrarFacDatos(); facCargar(); facSubirHoja(); return; }
  document.getElementById('facDatosHint').textContent =
    `«${facActual.nombre}» no trae datos que pueda leer. Dime fecha, emisor y total.`;
  document.getElementById('facDFecha').value = finMes + '-01';
  document.getElementById('facDEmisor').value = '';
  document.getElementById('facDTotal').value = '';
  ['fecha', 'emisor', 'total'].forEach(k => document.getElementById('facDErr-' + k).textContent = '');
  document.getElementById('modalFacDatos').classList.add('show');
  setTimeout(() => document.getElementById('facDEmisor').focus(), 50);
}

async function facGuardarDatos(){
  if(!facActual) return;
  const datos = {fecha: document.getElementById('facDFecha').value,
                 emisor: document.getElementById('facDEmisor').value,
                 total: numTxt(document.getElementById('facDTotal').value)};
  const r = await finPost('/api/facturas/subir', {nombre: facActual.nombre, base64: facActual.base64,
                                                  mes: finMes, datos});
  if(!r.ok){
    const e = r.errores || {};
    ['fecha', 'emisor', 'total'].forEach(k => document.getElementById('facDErr-' + k).textContent = e[k] || '');
    if(!r.errores) toast('✗ ' + r.mensaje);
    return;
  }
  toast('✓ Factura guardada' + (r.mes !== finMes ? ' en ' + nombreMes(r.mes) : ''));
  facPedirDatos();
}

function facSaltarDatos(){ facPedirDatos(); }
function cerrarFacDatos(){
  document.getElementById('modalFacDatos').classList.remove('show');
  facCola = []; facActual = null;
}

async function facLigar(id, compra){
  const r = await finPost('/api/facturas/editar', {id, cambios: {compra: compra || null}});
  toast(r.ok ? (compra ? '✓ Ligada a la compra' : '✓ Sin compra ligada') : '✗ ' + r.mensaje);
  await facCargar();
  facSubirHoja();
}

async function facMes(id, mes){
  if(!mes) return;
  const r = await finPost('/api/facturas/editar', {id, cambios: {mes}});
  toast(r.ok ? '✓ Pasó a ' + nombreMes(r.mes) : '✗ ' + r.mensaje);
  await facCargar();
  facSubirHoja();
}

async function facAgregar(id, archivo){
  if(!archivo) return;
  if(archivo.size > FIN_MAX_COMPROBANTE){ toast('✗ Solo PDF o foto de hasta 10 MB'); return; }
  const r = await finPost('/api/facturas/agregar', {id, nombre: archivo.name, base64: await finLeerArchivo(archivo)});
  toast(r.ok ? '✓ Archivo agregado' : '✗ ' + r.mensaje);
  facCargar();
}

async function facBorrar(id){
  const f = fac.facturas.find(x => x.id === id);
  if(!f || !confirm(`¿Borrar la factura de ${f.emisor} (${f.total == null ? '' : fmtCosto(f.total)})? También se quita su copia en SAVIA RAIZ.`)) return;
  const r = await finPost('/api/facturas/borrar', {id});
  toast(r.ok ? '✓ Factura borrada' : '✗ ' + r.mensaje);
  await facCargar();
  facSubirHoja();
}

let facDespuesRfc = null;
function abrirRfc(luego){
  facDespuesRfc = luego || null;
  document.getElementById('rfcValor').value = fac.rfc || '';
  document.getElementById('rfcErr').textContent = '';
  document.getElementById('modalRfc').classList.add('show');
  setTimeout(() => document.getElementById('rfcValor').focus(), 50);
}
function cerrarRfc(){ document.getElementById('modalRfc').classList.remove('show'); }
async function guardarRfc(){
  const r = await finPost('/api/facturas/rfc', {rfc: document.getElementById('rfcValor').value});
  if(!r.ok){ document.getElementById('rfcErr').textContent = r.mensaje; return; }
  fac.rfc = r.rfc;
  cerrarRfc();
  toast('✓ RFC guardado');
  const luego = facDespuesRfc;
  facDespuesRfc = null;
  if(luego) luego(); else facCargar();
}

async function facTraerML(){
  if(!fac.rfc){ abrirRfc(facTraerML); return; }
  const b = document.getElementById('facMLBtn');
  b.disabled = true;
  b.innerHTML = '<span class="girando" aria-hidden="true"></span> Trayendo…';
  let r;
  try{ r = await finPost('/api/facturas/traer_ml', {mes: finMes}); }
  catch(e){ r = {ok: false, mensaje: 'No llegó a la galería'}; }
  b.disabled = false;
  b.textContent = 'Traer de MercadoLibre';
  if(r.pide_rfc){ abrirRfc(facTraerML); return; }
  toast((r.ok ? '✓ ' : '✗ ') + r.mensaje, null, 6000);
  await facCargar();
  facSubirHoja();
}

function facPaquete(){
  if(fac.faltan.length && !confirm(`Faltan ${fac.faltan.length} ${fac.faltan.length === 1 ? 'factura' : 'facturas'} de ${nombreMes(finMes)} (están en la lista «Faltan»). ¿Lo armo así?`)) return;
  const a = document.createElement('a');
  a.href = '/api/facturas/paquete?mes=' + finMes;
  a.download = 'Facturas ' + finMes + '.zip';
  document.body.appendChild(a);
  a.click();
  a.remove();
}

/* Soltar varias facturas sobre la zona. */
(function(){
  const zona = document.getElementById('facZona');
  let dentro = 0;
  zona.addEventListener('dragenter', e => { e.preventDefault(); dentro++; zona.classList.add('encima'); });
  zona.addEventListener('dragover', e => e.preventDefault());
  zona.addEventListener('dragleave', () => { if(--dentro <= 0){ dentro = 0; zona.classList.remove('encima'); } });
  zona.addEventListener('drop', e => {
    e.preventDefault();
    dentro = 0;
    zona.classList.remove('encima');
    facElegidos(e.dataTransfer.files);
  });
})();

/* ---------------- La semana (Mi negocio) ---------------- */
/* Lo que se vendió, lo que costó la publicidad y las opiniones de la semana,
   traído de MercadoLibre por semana_ml.py. El reloj de la galería la trae
   sola los domingos a las 20:00; aquí se pinta y se puede pedir a mano. */
let sem = {semana: null, semanas: [], estado: {}}, semClave = null, semVigia = null;

async function cargarSemana(){
  let r;
  try{
    r = await (await fetch('/api/semana' + (semClave ? '?clave=' + encodeURIComponent(semClave) : ''))).json();
  }catch(e){ return; }
  if(!r.ok){
    semPintarAviso(r.mensaje || 'No pude leer la semana');
    return;
  }
  sem = r;
  if(r.semana) semClave = r.semana.clave;
  pintarSemana();
  if(r.estado && r.estado.trabajando) semVigilar();
}

function semMover(paso){
  const lista = sem.semanas || [];
  const i = lista.findIndex(s => s.clave === semClave);
  const j = i + paso;
  if(i < 0 || j < 0 || j >= lista.length) return;
  semClave = lista[j].clave;
  cargarSemana();
}

async function semTraer(){
  const r = await finPost('/api/semana/traer', {});
  if(!r.ok && !r.ocupado){ semPintarAviso(r.mensaje); return; }
  semVigilar();
}

function semBoton(trabajando){
  const b = document.getElementById('semTraerBtn');
  b.disabled = trabajando;
  b.innerHTML = trabajando ? '<span class="girando" aria-hidden="true"></span>Trayendo…' : 'Traer la semana';
}

function semVigilar(){
  semBoton(true);
  clearInterval(semVigia);
  semVigia = setInterval(async () => {
    let e;
    try{ e = await (await fetch('/api/semana/estado')).json(); }catch(err){ return; }
    if(e.trabajando) return;
    clearInterval(semVigia);
    semVigia = null;
    semBoton(false);
    semClave = null;
    await cargarSemana();
    if(e.error) semPintarAviso(e.error);
    else toast('✓ Semana al día');
  }, 2000);
}

function semPintarAviso(texto){
  const a = document.getElementById('semAviso');
  a.textContent = texto || '';
  a.style.display = texto ? '' : 'none';
}

function semCambio(k, invertir){
  const s = sem.semana;
  const c = (s.cambio || {})[k];
  if(!c){
    return s.estado === 'en_curso' ? 'Semana en curso' : 'Sin semana anterior para comparar';
  }
  if(!c.cambio) return 'Igual que la semana anterior';
  const sube = c.cambio > 0;
  const bueno = invertir ? !sube : sube;
  const cuanto = c.pct != null ? Math.abs(c.pct) + ' %'
    : (k === 'facturado' || k === 'publicidad' ? fmtCosto(Math.abs(c.cambio)) : Math.abs(c.cambio));
  return `<span class="${bueno ? 'sube' : 'baja'}">${sube ? '▲' : '▼'} ${cuanto}</span> vs semana anterior`;
}

function semFechaHora(iso){
  if(!iso) return '';
  const d = new Date(iso);
  return d.toLocaleDateString('es-MX', {weekday: 'short', day: 'numeric', month: 'short'}) +
         ', ' + d.toLocaleTimeString('es-MX', {hour: '2-digit', minute: '2-digit'});
}

function pintarSemana(){
  const s = sem.semana, est = sem.estado || {}, lista = sem.semanas || [];
  semBoton(!!est.trabajando);
  let aviso = '';
  if(!est.hay_cliente) aviso = 'Falta el cliente de MercadoLibre (colecta-full/scripts/ml_api.py).';
  else if(est.error) aviso = est.error + (s && s.traida ? ' · Lo que ves se trajo el ' + semFechaHora(s.traida) : '');
  semPintarAviso(aviso);
  const i = lista.findIndex(x => s && x.clave === s.clave);
  document.getElementById('semAnt').disabled = !s || i < 0 || i >= lista.length - 1;
  document.getElementById('semSig').disabled = !s || i <= 0;
  document.getElementById('semEtiqueta').textContent = s ? s.etiqueta : 'Sin semanas';
  const pas = document.getElementById('semPastilla');
  pas.style.display = s && s.estado !== 'cerrada' ? '' : 'none';
  if(s) pas.textContent = s.estado === 'en_curso' ? 'en curso' : 'preliminar';
  pas.title = s && s.estado === 'preliminar'
    ? 'Se trajo antes de que terminara el domingo o le faltó algo; el lunes se completa sola.' : '';
  const cuerpo = document.getElementById('semCuerpo');
  if(!s){
    cuerpo.innerHTML = `<div class="tablacaja"><p class="vacio">Todavía no hay semanas guardadas.
      «Traer la semana» las trae de MercadoLibre (las últimas ${8} cerradas). Después se trae sola
      cada domingo a las 20:00 mientras la galería esté abierta.</p></div>`;
    return;
  }
  const t = s.totales || {};
  const err = s.errores || {};
  let html = '<div class="kpis">' +
    kpi('Piezas vendidas', t.unidades, semCambio('unidades'), 'fuerte') +
    kpi('Facturado', fmtCosto(t.facturado), semCambio('facturado')) +
    kpi('Publicidad (con IVA)', t.publicidad == null ? 'No llegó' : fmtCosto(t.publicidad),
        t.publicidad == null ? escapa(err.publicidad || '') : semCambio('publicidad', true)) +
    kpi('Opiniones nuevas', t.opiniones == null ? 'No llegaron'
          : t.opiniones + (t.estrellas != null ? ' · ' + t.estrellas.toFixed(1) + '★' : ''),
        t.opiniones == null ? escapa(err.opiniones || '') : semCambio('opiniones')) +
    '</div>';
  let pistaQ = 'Estimado: lo que te retorna cada venta menos lo que cuesta la pieza (de su tarjeta), menos la publicidad.';
  if(t.quedo == null){
    pistaQ = t.publicidad == null ? 'No lo puedo estimar: no llegó la publicidad.'
      : t.unidades_sin_retorno
        ? `No lo puedo estimar todavía: ${t.unidades_sin_retorno} de ${t.unidades} piezas son de diseños sin su publicación ligada (o sin retorno) en su tarjeta.`
        : 'No lo puedo estimar: ninguna venta tiene retorno cargado en su tarjeta.';
  }
  html += `<div class="sem-quedo"><span>Lo que quedó</span><b>${t.quedo == null ? '—' : fmtCosto(t.quedo)}</b>
    <span class="pista">${pistaQ}</span></div>`;

  // ventas por producto
  let v = '<div class="tablacaja"><h3>Ventas por producto</h3><p class="pista">Full o depósito según cómo está hoy cada publicación.</p>';
  if(!(s.ventas || []).length) v += '<p class="vacio">Sin ventas esta semana.</p>';
  else{
    v += '<table><thead><tr><th>Producto</th><th class="nums">Piezas</th><th class="nums">Facturado</th><th></th></tr></thead><tbody>';
    s.ventas.forEach(x => {
      v += `<tr><td>${escapa(x.titulo)}</td><td class="nums">${x.unidades}</td><td class="nums">${fmtCosto(x.facturado)}</td>` +
           `<td><span class="etq ${x.full ? 'full' : ''}">${x.full ? 'Full' : 'Depósito'}</span></td></tr>`;
    });
    v += '</tbody></table>';
  }
  v += '</div>';

  // publicidad por campaña
  let p = '<div class="tablacaja"><h3>Publicidad por campaña</h3><p class="pista">Gasto con IVA. ROAS = lo que vendió el anuncio entre lo que costó.</p>';
  if(s.publicidad == null) p += `<p class="vacio">No llegó la publicidad. ${escapa(err.publicidad || '')}</p>`;
  else if(!s.publicidad.length) p += '<p class="vacio">Sin gasto en publicidad esta semana.</p>';
  else{
    p += '<table><thead><tr><th>Campaña</th><th class="nums">Gasto</th><th class="nums">Ventas</th><th class="nums">ROAS</th><th class="nums">Por venta</th></tr></thead><tbody>';
    s.publicidad.forEach(x => {
      p += `<tr><td>${escapa(x.campana)}${x.estado === 'paused' ? ' <span class="etq">pausada</span>' : ''}</td>` +
           `<td class="nums">${fmtCosto(x.gasto)}</td><td class="nums">${x.ventas == null ? '—' : x.ventas}</td>` +
           `<td class="nums">${x.roas == null ? '—' : x.roas.toFixed(1)}</td>` +
           `<td class="nums">${x.costo_por_venta == null ? '—' : fmtCosto(x.costo_por_venta)}</td></tr>`;
    });
    p += '</tbody></table>';
  }
  p += '</div>';

  // opiniones
  let o = '<div class="tablacaja"><h3>Opiniones de la semana</h3><p class="pista">Primero las de 3 estrellas o menos.</p>';
  if(s.opiniones == null) o += `<p class="vacio">No llegaron las opiniones. ${escapa(err.opiniones || '')}</p>`;
  else if(!s.opiniones.length) o += '<p class="vacio">Sin opiniones nuevas esta semana.</p>';
  else s.opiniones.forEach(x => {
    const estrellas = '★★★★★'.slice(0, x.estrellas) + '☆☆☆☆☆'.slice(0, 5 - x.estrellas);
    o += `<div class="opi ${x.baja ? 'baja' : ''}"><div class="est" aria-label="${x.estrellas} de 5 estrellas">${estrellas}</div>` +
         `<div class="meta">${fechaCorta(x.fecha)} · ${escapa(x.titulo)}</div>` +
         `<div>${escapa(x.texto) || '<i>Sin comentario</i>'}</div></div>`;
  });
  o += '</div>';

  html += '<div class="sem-cols">' + v + p + o + '</div>';
  if(s.traida) html += `<p class="sub" style="margin-top:10px">Traída el ${semFechaHora(s.traida)}${s.en_hoja ? ' · también está en tu hoja' : ''}.</p>`;
  cuerpo.innerHTML = html;
}

/* ---------------- Pestaña Mi negocio ---------------- */
/* El cierre del mes: lo que vendiste y lo que gastaste fuera de la pieza.
   De ahí salen el margen, la utilidad y cuántas piezas hay que vender para
   cubrir los gastos. Cada mes se guarda aparte en .catalogo3d_negocio.json */
let negocio = {}, negMes = mesDeHoy(), negCargado = false, relojNeg = null;

function mesDeHoy(){
  const f = new Date();
  return f.getFullYear() + '-' + String(f.getMonth()+1).padStart(2, '0');
}
function mesVecino(m, paso){
  const p = m.split('-').map(Number);
  const f = new Date(p[0], p[1]-1+paso, 1);
  return f.getFullYear() + '-' + String(f.getMonth()+1).padStart(2, '0');
}
function nombreMes(m){
  const p = m.split('-').map(Number);
  return new Date(p[0], p[1]-1, 1)
    .toLocaleDateString('es-MX', {month:'long', year:'numeric'});
}
function mesDatos(m){
  const clave = m || negMes;
  if(!negocio[clave]) negocio[clave] = {gastos: [], ventas: []};
  return negocio[clave];
}

async function cargarNegocio(){
  if(!negCargado){
    try{
      const r = await fetch('/api/negocio');
      negocio = (await r.json()).meses || {};
      negCargado = true;
    }catch(e){ toast('✗ No pude cargar el resumen del mes'); return; }
  }
  document.getElementById('negMes').value = negMes;
  document.getElementById('negObjetivo').value = num(config.utilidad_objetivo);
  dibujarNegocio();
  cargarSemana();
}
function elegirMes(v){
  if(/^[0-9]{4}-[0-9]{2}$/.test(v)){ negMes = v; dibujarNegocio(); }
}
function cambiarMes(paso){
  negMes = mesVecino(negMes, paso);
  document.getElementById('negMes').value = negMes;
  dibujarNegocio();
}

/* El mes que se guarda es el que se estaba editando, aunque para cuando
   toque escribir ya estés mirando otro. */
function guardarMes(){
  const mes = negMes, datos = mesDatos(mes);
  clearTimeout(relojNeg);
  relojNeg = setTimeout(async () => {
    try{
      const r = await fetch('/api/negocio_set', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({mes, datos})});
      const res = await r.json();
      if(!res.ok) toast('✗ No pude guardar el mes');
    }catch(e){ toast('✗ Error de conexión'); }
  }, 500);
}

function margenVenta(v){ return num(v.unidades) * (num(v.retorno) - num(v.costo)); }

function opcionesDisenos(sel){
  return ['<option value="">— elige un diseño —</option>'].concat(
    disenosMios.map(d =>
      `<option value="${escapaAttr(d.archivo)}"${d.archivo===sel?' selected':''}>${escapa(d.nombre)}</option>`)
  ).join('');
}

function dibujarNegocio(){
  const m = mesDatos();
  document.getElementById('negEstado').textContent =
    nombreMes(negMes) + ' · ' + m.ventas.length + ' venta(s) y ' +
    m.gastos.length + ' gasto(s) anotados';

  document.getElementById('negVentas').innerHTML = m.ventas.map((v, k) => `
    <tr>
      <td><select onchange="ventaDiseno(${k}, this.value)">${opcionesDisenos(v.archivo)}</select></td>
      <td><input type="number" min="0" step="1" value="${v.unidades}"
                 oninput="ventaCampo(${k},'unidades',this.value)"></td>
      <td><input type="number" min="0" step="10" value="${v.retorno}"
                 oninput="ventaCampo(${k},'retorno',this.value)"></td>
      <td><input type="number" min="0" step="1" value="${v.costo}"
                 oninput="ventaCampo(${k},'costo',this.value)"></td>
      <td class="nums" id="negMargen-${k}">${fmtCosto(margenVenta(v))}</td>
      <td class="quita"><button class="btn del" title="Quitar venta"
                                onclick="quitarVenta(${k})">🗑</button></td>
    </tr>`).join('') ||
    '<tr><td colspan="6" class="vacio">Todavía no anotas ventas de este mes.</td></tr>';

  document.getElementById('negGastos').innerHTML = m.gastos.map((g, k) => `
    <tr>
      <td><input list="conceptos" value="${escapaAttr(g.concepto)}"
                 placeholder="Publicidad, luz, renta…"
                 oninput="gastoCampo(${k},'concepto',this.value)"></td>
      <td><select onchange="gastoCampo(${k},'tipo',this.value)">
            <option value="general"${g.tipo!=='publicidad'?' selected':''}>General</option>
            <option value="publicidad"${g.tipo==='publicidad'?' selected':''}>Publicidad</option>
          </select></td>
      <td><input type="number" min="0" step="10" value="${g.monto}"
                 oninput="gastoCampo(${k},'monto',this.value)"></td>
      <td class="quita"><button class="btn del" title="Quitar gasto"
                                onclick="quitarGasto(${k})">🗑</button></td>
    </tr>`).join('') ||
    '<tr><td colspan="4" class="vacio">Sin gastos anotados este mes.</td></tr>';

  pintarResumenMes();
}

/* Al elegir el diseño se copian su retorno y su costo de HOY. A partir de
   ahí son números del mes, no del catálogo: se quedan como estaban. */
function ventaDiseno(k, archivo){
  const v = mesDatos().ventas[k];
  const d = disenosMios.find(x => x.archivo === archivo);
  v.archivo = archivo;
  v.nombre = d ? d.nombre : 'Sin diseño';
  if(d){
    const c = cuentas(d);
    v.retorno = c.retorno != null ? Math.round(c.retorno*100)/100 : 0;
    v.costo   = c.total   != null ? Math.round(c.total*100)/100   : 0;
    v.publicado = d.ml_precio_venta > 0 ? d.ml_precio_venta : v.retorno;
  }
  dibujarNegocio();
  guardarMes();
}
function ventaCampo(k, campo, valor){
  const v = mesDatos().ventas[k];
  if(!v) return;
  v[campo] = num(valor);
  const celda = document.getElementById('negMargen-'+k);
  if(celda) celda.textContent = fmtCosto(margenVenta(v));
  pintarResumenMes();
  guardarMes();
}
function agregarVenta(){
  const d = disenosMios.find(x => tieneInfo(x)) || disenosMios[0];
  const c = d ? cuentas(d) : null;
  const retorno = c && c.retorno != null ? Math.round(c.retorno*100)/100 : 0;
  mesDatos().ventas.push({
    archivo: d ? d.archivo : '', nombre: d ? d.nombre : 'Sin diseño', unidades: 1,
    retorno: retorno,
    costo:   c && c.total != null ? Math.round(c.total*100)/100 : 0,
    publicado: (d && d.ml_precio_venta > 0) ? d.ml_precio_venta : retorno});
  dibujarNegocio();
  guardarMes();
}
function quitarVenta(k){ mesDatos().ventas.splice(k, 1); dibujarNegocio(); guardarMes(); }

function gastoCampo(k, campo, valor){
  const g = mesDatos().gastos[k];
  if(!g) return;
  g[campo] = (campo === 'concepto' || campo === 'tipo') ? valor : num(valor);
  pintarResumenMes();
  guardarMes();
}
function agregarGasto(){
  mesDatos().gastos.push({concepto: '', monto: 0, tipo: 'general'});
  dibujarNegocio();
  guardarMes();
}
function quitarGasto(k){ mesDatos().gastos.splice(k, 1); dibujarNegocio(); guardarMes(); }

/* La cuenta del mes. El margen bruto es lo que dejan las piezas; la
   utilidad es lo que queda ya con los gastos generales encima. */
function cuentasMes(m){
  const d = negocio[m] || {gastos: [], ventas: []};
  const piezas   = d.ventas.reduce((s,v) => s + num(v.unidades), 0);
  const ingresos = d.ventas.reduce((s,v) => s + num(v.unidades)*num(v.retorno), 0);
  const costo    = d.ventas.reduce((s,v) => s + num(v.unidades)*num(v.costo), 0);
  const gastos   = d.gastos.reduce((s,g) => s + num(g.monto), 0);
  // lo que pagaron los compradores: la base del ROAS
  const facturado = d.ventas.reduce((s,v) =>
    s + num(v.unidades) * (num(v.publicado) || num(v.retorno)), 0);
  let publicidad = 0, generales = 0;
  d.gastos.forEach(g => {
    if(g.tipo === 'publicidad') publicidad += num(g.monto);
    else generales += num(g.monto);
  });
  const bruto    = ingresos - costo;
  return {piezas, ingresos, costo, gastos, bruto, utilidad: bruto - gastos,
          facturado, publicidad, generales,
          gastosPorPieza: piezas ? generales/piezas : 0,
          margenUnit: piezas ? bruto/piezas : 0,
          ticket: piezas ? ingresos/piezas : 0,
          margenPct: ingresos ? bruto/ingresos*100 : 0,
          utilidadPct: ingresos ? (bruto-gastos)/ingresos*100 : 0};
}

function kpi(et, n, pie, clase){
  return `<div class="kpi ${clase||''}"><div class="et">${et}</div>` +
         `<div class="n">${n}</div>` +
         (pie ? `<div class="pie">${pie}</div>` : '') + `</div>`;
}

function pintarResumenMes(){
  const c = cuentasMes(negMes);
  const anterior = negocio[mesVecino(negMes, -1)] ? cuentasMes(mesVecino(negMes, -1)) : null;
  // cuántas piezas hay que vender para que los gastos del mes se paguen
  const equilibrio = c.margenUnit > 0 ? Math.ceil(c.gastos / c.margenUnit) : null;
  const faltan = equilibrio != null ? equilibrio - c.piezas : null;

  const pieUtilidad = anterior
    ? 'Mes anterior ' + fmtCosto(anterior.utilidad)
    : (c.ingresos ? Math.round(c.utilidadPct) + '% de lo que te retornaron' : '');

  const tarjetas = [
    kpi('Piezas vendidas', c.piezas,
        c.ticket ? 'Ticket promedio ' + fmtCosto(c.ticket) : ''),
    kpi('Me retornaron', fmtCosto(c.ingresos), 'Lo que te depositaron'),
    kpi('Costo de lo vendido', fmtCosto(c.costo), 'Material y paquetería'),
    kpi('Margen bruto', fmtCosto(c.bruto),
        c.ingresos ? Math.round(c.margenPct) + '% de lo que te retornaron' : ''),
    kpi('Gastos del mes', fmtCosto(c.gastos), 'Publicidad, luz, renta…'),
    kpi('Utilidad del mes', fmtCosto(c.utilidad), pieUtilidad,
        'fuerte ' + (c.utilidad >= 0 ? 'bien' : 'mal')),
    kpi('Punto de equilibrio',
        equilibrio != null ? equilibrio + ' pz' : '—',
        equilibrio == null ? 'Hace falta margen para calcularlo'
          : (faltan > 0 ? 'Te faltan ' + faltan + ' para cubrir los gastos'
                        : 'Cubierto, van ' + (c.piezas - equilibrio) + ' de más')),
  ].join('');

  document.getElementById('negResumen').innerHTML =
    `<div class="kpis">${tarjetas}</div>` + rankingHTML();
  pintarPrecios();
}

/* Qué producto deja más dinero este mes, en barras comparables entre sí. */
function rankingHTML(){
  const m = mesDatos();
  if(!m.ventas.length) return '';
  const por = {};
  m.ventas.forEach(v => {
    const k = v.nombre || 'Sin diseño';
    if(!por[k]) por[k] = {piezas: 0, margen: 0};
    por[k].piezas += num(v.unidades);
    por[k].margen += margenVenta(v);
  });
  const filas = Object.keys(por)
    .map(k => ({nombre: k, piezas: por[k].piezas, margen: por[k].margen}))
    .sort((a, b) => b.margen - a.margen);
  const tope = Math.max.apply(null, filas.map(f => Math.abs(f.margen))) || 1;
  return `<div class="ranking"><h3>Qué te deja más este mes</h3>` + filas.map(f => `
    <div class="rfila">
      <span class="nom" title="${escapaAttr(f.nombre)}">${escapa(f.nombre)}</span>
      <span class="barrita"><i class="${f.margen<0?'mal':''}"
            style="width:${Math.max(2, Math.abs(f.margen)/tope*100)}%"></i></span>
      <span class="val">${fmtCosto(f.margen)} · ${f.piezas} pz</span>
    </div>`).join('') + `</div>`;
}

/* ---------------- Precios y publicidad ---------------- */
/* Dos preguntas que el catálogo ya puede responder solo:
   1) si un producto está caro o barato — contra la competencia si la
      cargaste, y si no, cruzando su margen con lo que rota;
   2) cuánto se puede pagar de publicidad por una venta sin perder dinero,
      que es lo mismo que el ROAS mínimo. */

function cambioObjetivo(v){
  config.utilidad_objetivo = num(v);
  guardarConfig();
  pintarPrecios();
}

function mediana(xs){
  if(!xs.length) return 0;
  const a = xs.slice().sort((p, q) => p - q), m = Math.floor(a.length/2);
  return a.length % 2 ? a[m] : (a[m-1] + a[m])/2;
}

/* La pista de precio. Con precio de la competencia es una medición; sin
   él es una inferencia a partir de tu propio catálogo, y se dice así. */
function pistaPrecio(f, medMargen, medPiezas, hayVentas){
  if(f.margen <= 0)
    return {txt: 'pierdes dinero en cada venta', clase: 'mal'};
  if(f.competencia > 0){
    const dif = (f.publicado - f.competencia) / f.competencia * 100;
    if(dif > 15)  return {txt: 'caro: ' + Math.round(dif) + '% sobre la competencia', clase: 'ojo'};
    if(dif < -15) return {txt: 'barato: ' + Math.round(-dif) + '% bajo la competencia', clase: 'ojo'};
    return {txt: 'en precio de mercado', clase: 'bien'};
  }
  if(!hayVentas)
    return {txt: 'sin ventas este mes: aún no se puede juzgar', clase: ''};
  if(!f.piezas && f.margenPct > medMargen + 8)
    return {txt: 'quizá caro: deja bien pero no rota', clase: 'ojo'};
  if(f.piezas > medPiezas && f.margenPct < medMargen - 8)
    return {txt: 'quizá barato: rota mucho y deja poco', clase: 'ojo'};
  if(f.piezas > medPiezas && f.margenPct >= medMargen)
    return {txt: 'tu producto estrella', clase: 'bien'};
  return {txt: 'en equilibrio', clase: ''};
}

function filasPrecios(){
  const c = cuentasMes(negMes);
  const objetivo = num(config.utilidad_objetivo);
  const vendidas = {};
  mesDatos().ventas.forEach(v => {
    vendidas[v.archivo] = (vendidas[v.archivo] || 0) + num(v.unidades);
  });
  return disenosMios.map(d => {
    const q = cuentas(d);
    if(q.total == null || q.retorno == null) return null;
    const margen = q.retorno - q.total;
    // el comprador paga el precio publicado; si no lo tienes vinculado, lo
    // más cercano es lo que te depositan
    const publicado = d.ml_precio_venta > 0 ? d.ml_precio_venta : q.retorno;
    // lo máximo que puedes pagar por traer esa venta: primero solo la pieza,
    // después descontando los gastos generales y la utilidad que pediste
    const cpaObjetivo = margen - c.gastosPorPieza - objetivo;
    return {archivo: d.archivo, nombre: d.nombre, competencia: num(d.competencia),
            costo: q.total, retorno: q.retorno, margen, publicado,
            margenPct: q.retorno ? margen/q.retorno*100 : 0,
            piezas: vendidas[d.archivo] || 0,
            cpaObjetivo,
            roasEq:  margen > 0      ? publicado/margen      : null,
            roasObj: cpaObjetivo > 0 ? publicado/cpaObjetivo : null};
  }).filter(Boolean).sort((a, b) => b.margenPct - a.margenPct);
}

function fmtRoas(r){ return r == null ? '—' : r.toFixed(2) + 'x'; }

function pintarPrecios(){
  const caja = document.getElementById('negPrecios');
  if(!caja) return;
  const c = cuentasMes(negMes);
  const filas = filasPrecios();

  // ROAS del mes: lo que facturaste por cada peso de anuncio, contra lo
  // máximo que podías gastar sin comerte la utilidad
  const tope = c.bruto - c.generales;
  const roasReal = c.publicidad > 0 ? c.facturado/c.publicidad : null;
  const roasMin  = tope > 0 ? c.facturado/tope : null;
  const vaBien = roasReal != null && roasMin != null && roasReal >= roasMin;
  const kpis = [
    kpi('Publicidad del mes', fmtCosto(c.publicidad),
        c.publicidad ? '' : 'Marca un gasto como «Publicidad»'),
    kpi('ROAS real', fmtRoas(roasReal),
        roasReal != null ? 'Facturaste ' + fmtCosto(c.facturado) : 'Sin gasto en anuncios'),
    kpi('ROAS mínimo del mes', fmtRoas(roasMin),
        tope > 0 ? 'Puedes gastar hasta ' + fmtCosto(tope) : 'El margen no cubre los gastos',
        roasReal != null && roasMin != null ? (vaBien ? 'bien' : 'mal') : ''),
  ].join('');

  if(!filas.length){
    caja.innerHTML = `<div class="roas">${kpis}</div>` +
      `<p class="pista">Carga el peso y el retorno de tus diseños y aquí sale,
        uno por uno, si están caros o baratos y cuánto puedes pagar de
        publicidad por cada venta.</p>`;
    return;
  }

  const hayVentas = c.piezas > 0;
  const medMargen = mediana(filas.map(f => f.margenPct));
  const medPiezas = mediana(filas.map(f => f.piezas));

  const cuerpo = filas.map(f => {
    const p = pistaPrecio(f, medMargen, medPiezas, hayVentas);
    // lo que no rotó se apaga, salvo que precisamente eso sea la noticia
    return `<tr class="${(!f.piezas && !p.clase) ? 'flojo' : ''}">
      <td class="nom" title="${escapaAttr(f.nombre)}">${escapa(f.nombre)}</td>
      <td>${fmtCosto(f.costo)}</td>
      <td>${fmtCosto(f.retorno)}</td>
      <td>${fmtCosto(f.margen)} · ${Math.round(f.margenPct)}%</td>
      <td>${f.piezas || '—'}</td>
      <td>${f.cpaObjetivo > 0 ? fmtCosto(f.cpaObjetivo) : '—'}</td>
      <td>${fmtRoas(f.roasEq)}</td>
      <td>${fmtRoas(f.roasObj)}</td>
      <td class="dic ${p.clase}"><b>${p.txt}</b></td>
    </tr>`;
  }).join('');

  caja.innerHTML = `<div class="roas">${kpis}</div>
    <table class="precios">
      <thead><tr>
        <th>Diseño</th><th>Me cuesta</th><th>Me retorna</th><th>Margen</th>
        <th>Vendidas</th><th>Pago máx. por venta</th>
        <th>ROAS equilibrio</th><th>ROAS objetivo</th><th>Pista de precio</th>
      </tr></thead>
      <tbody>${cuerpo}</tbody>
    </table>`;
}

/* ---------------- Pestaña Crear ---------------- */
let genSpecs = [], genRecetas = [], crValores = {}, crClave = null;
let crTimer = null, crSerie = 0, crCargado = false;
/* Vista del render. Mientras el usuario no la toque, manda la que el servidor
   considera buena para ese diseño; en cuanto mueve un deslizador, manda él. */
let crVista = {giro: 32, elevacion: 31}, crVistaManual = false;

function sincronizarVista(){
  document.getElementById('crGiro').value = crVista.giro;
  document.getElementById('crElev').value = crVista.elevacion;
}

function vistaAuto(){
  crVistaManual = false;
  pedirVista();
}

async function cargarCrear(){
  if(crCargado) return;
  let d;
  try { d = await (await fetch('/api/generadores')).json(); }
  catch(e){ toast('✗ No pude cargar los generadores'); return; }
  if(!d.disponible){
    document.getElementById('crearNo').style.display = 'block';
    document.getElementById('crearSi').style.display = 'none';
    return;
  }
  genSpecs = d.parametros; genRecetas = d.disenos; crCargado = true;
  const sel = document.getElementById('crDiseno');
  sel.innerHTML = genRecetas.map(r =>
    `<option value="${r.clave}">${r.nombre}</option>`).join('');
  sel.onchange = () => elegirReceta(sel.value);
  elegirReceta(genRecetas[0].clave);
}

function elegirReceta(clave){
  crClave = clave;
  const r = genRecetas.find(x => x.clave === clave);
  crValores = Object.assign({}, r.valores);
  document.getElementById('crDesc').textContent = r.descripcion;
  document.getElementById('crNombre').value = '';
  dibujarControles();
  pedirVista();
}

/* Un parámetro con 'depende' sólo se muestra si la opción elegida está en su
   lista. Las claves de contorno, acabado, perfil y cara no se repiten entre
   sí, así que basta con mirar esos cuatro. */
function visibleSpec(s){
  /* El trazo no es un control que se mueva: es la silueta que trajo una
     imagen. Se enseña como miniatura, nunca como deslizador. */
  if(s.tipo === 'trazo') return false;
  if(!s.depende) return true;
  return ['contorno','acabado','perfil','cuello','borde','cara'].some(k => s.depende.includes(crValores[k]));
}

function fmtVal(v, u){
  const n = typeof v === 'number' ? v : parseFloat(v);
  const t = Number.isInteger(n) ? n : parseFloat(n.toFixed(2));
  return t + (u ? ' ' + u : '');
}

/* «Trazado de imagen» sólo tiene sentido con una silueta cargada: sin ella el
   motor devuelve un redondo, y ofrecer una planta que no hace nada es peor que
   no ofrecerla. */
function opcionUsable(s, o){
  if(s.clave === 'contorno' && o.clave === 'trazado') return !!crValores.trazo;
  return true;
}

function campoHTML(s){
  if(s.tipo === 'opcion'){
    const ops = s.opciones.filter(o => opcionUsable(s, o)).map(o =>
      `<option value="${o.clave}"${o.clave===crValores[s.clave]?' selected':''}>${o.etiqueta}</option>`).join('');
    /* El muestrario se abre desde donde se toma la decisión, no desde una
       barra de herramientas: el botón vive pegado al selector de planta. */
    const extra = s.clave === 'contorno'
      ? `<button class="btn muestra" onclick="abrirMuestrario()">▦ Verlas todas</button>` : '';
    return `<div class="par"><div class="fila"><label title="${s.ayuda||''}">${s.etiqueta}</label></div>
      <select data-clave="${s.clave}">${ops}</select>${extra}</div>`;
  }
  const v = crValores[s.clave];
  return `<div class="par">
    <div class="fila"><label title="${s.ayuda||''}">${s.etiqueta}</label>
      <span class="val" id="v-${s.clave}">${fmtVal(v, s.unidad)}</span></div>
    <input type="range" data-clave="${s.clave}" data-unidad="${s.unidad}"
           min="${s.min}" max="${s.max}" step="${s.paso}" value="${v}"></div>`;
}

function dibujarControles(){
  const grupos = [];
  genSpecs.forEach(s => {
    let g = grupos.find(x => x.nombre === s.grupo);
    if(!g){ g = {nombre: s.grupo, specs: []}; grupos.push(g); }
    g.specs.push(s);
  });
  const cont = document.getElementById('crGrupos');
  cont.innerHTML = grupos.map(g => {
    const campos = g.specs.filter(visibleSpec).map(campoHTML).join('');
    return campos ? `<div class="grupo"><h3>${g.nombre}</h3>${campos}</div>` : '';
  }).join('');

  cont.querySelectorAll('[data-clave]').forEach(el => {
    el.addEventListener('input', e => {
      const c = e.target.dataset.clave;
      const esRango = e.target.type === 'range';
      crValores[c] = esRango ? parseFloat(e.target.value) : e.target.value;
      const eco = document.getElementById('v-' + c);
      if(eco) eco.textContent = fmtVal(crValores[c], e.target.dataset.unidad);
      // Cambiar de forma/acabado/perfil muestra u oculta otros controles
      if(!esRango) dibujarControles();
      pedirVista();
    });
  });
}

/* ---------------- Muestrario de plantas ----------------
   La misma pieza repetida en todas las plantas. Es la respuesta a una
   pregunta que el selector no podía contestar: «¿cómo se ve mi
   portacubiertos en riñón?». Leer «Riñón» en una lista no lo dice.

   Las miniaturas se piden de una en una y la rejilla se va llenando, en vez
   de esperar a las catorce: la primera aparece en un cuarto de segundo y
   para cuando el ojo llegó abajo ya están todas. Se guardan mientras nada
   más cambie, así que volver a abrirlo es instantáneo. */
let muestraCache = {}, muestraFirma = '', muestraTanda = 0;

/* Todo lo que no es la planta. Si esto no cambió, las miniaturas de antes
   siguen valiendo; si cambió el alto, el acabado o el redondeo, no. */
function firmaMuestra(){
  const v = Object.assign({}, crValores);
  delete v.contorno;
  return JSON.stringify(Object.keys(v).sort().map(k => [k, v[k]]));
}

function plantasDelSelector(){
  const s = genSpecs.find(x => x.clave === 'contorno');
  return s ? s.opciones.filter(o => opcionUsable(s, o)) : [];
}

async function abrirMuestrario(){
  const firma = firmaMuestra();
  if(firma !== muestraFirma){ muestraCache = {}; muestraFirma = firma; }
  document.getElementById('modalFormas').classList.add('show');
  const plantas = plantasDelSelector();
  const tanda = ++muestraTanda;
  pintarMuestrario(plantas);
  for(const o of plantas){
    if(muestraTanda !== tanda) return;      // se cerró, o se volvió a abrir
    if(muestraCache[o.clave]) continue;
    try{
      const r = await fetch('/api/muestra', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({contorno: o.clave, valores: crValores})});
      muestraCache[o.clave] = await r.json();
    }catch(e){
      muestraCache[o.clave] = {ok: false, mensaje: 'no se pudo calcular'};
    }
    if(muestraTanda !== tanda) return;
    pintarMuestrario(plantas);
  }
}

function cerrarMuestrario(){
  muestraTanda++;                            // corta la tanda en curso
  document.getElementById('modalFormas').classList.remove('show');
}

function pintarMuestrario(plantas){
  const hechas = plantas.filter(o => muestraCache[o.clave]).length;
  document.getElementById('formasHint').textContent = hechas < plantas.length
    ? `Calculando ${hechas} de ${plantas.length}…`
    : `La misma pieza en ${plantas.length} plantas: mismas medidas, mismo ` +
      `acabado, mismo todo. El peso es aproximado — la miniatura se calcula ` +
      `en grueso. Toca una para ponérsela.`;
  document.getElementById('formasRejilla').innerHTML = plantas.map(o => {
    const d = muestraCache[o.clave];
    const puesta = o.clave === crValores.contorno ? ' puesta' : '';
    let lam, pie, ayuda = '';
    if(!d){
      lam = '<span>Calculando…</span>';
      pie = '<span class="g">·</span>';
    }else if(!d.ok || !d.cerrada){
      lam = `<span>✗ ${escapa(d.mensaje || 'la malla salió abierta')}</span>`;
      pie = '<span class="g warn">no sale</span>';
    }else{
      const avisos = d.avisos || [];
      lam = `<img src="${d.png}" alt="">`;
      pie = `<span class="g${avisos.length ? ' warn' : ''}">≈ ${d.gramos} g` +
            `${avisos.length ? ' · ⚠' : ''}</span>`;
      ayuda = avisos.join(' · ');
    }
    return `<button class="forma${puesta}" onclick="ponerPlanta('${o.clave}')"` +
           ` title="${escapaAttr(ayuda)}"><div class="lam">${lam}</div>` +
           `<b>${escapa(o.etiqueta)}</b>${pie}</button>`;
  }).join('');
}

function ponerPlanta(clave){
  const o = plantasDelSelector().find(x => x.clave === clave);
  crValores.contorno = clave;
  cerrarMuestrario();
  dibujarControles();      // cada planta trae sus propios controles
  pedirVista();
  toast('✓ ' + (o ? o.etiqueta : clave));
}

function pintarDatos(d){
  if(!d) return;
  const precio = precioKg();
  const chips = [`<span class="chip">${d.ancho} × ${d.fondo} × ${d.alto} mm</span>`,
                 `<span class="chip peso">${d.gramos} g</span>`];
  if(precio){
    const envio = totalPaquete(paqueteActivo());
    const total = d.gramos/1000*precio + envio;
    chips.push(`<span class="chip costo" title="Material ${fmtCosto(d.gramos/1000*precio)} + paquetería ${fmtCosto(envio)}">${fmtCosto(total)} me cuesta</span>`);
  }
  if(d.ranuras > 1) chips.push(`<span class="chip">${d.ranuras} ranuras de ${d.ancho_ranura} mm</span>`);
  if(d.agujeros) chips.push(`<span class="chip">${d.agujeros} agujeros</span>`);
  if(d.n_piezas > 1) chips.push(`<span class="chip folder">${d.n_piezas} piezas</span>`);
  if(d.estrias) chips.push(`<span class="chip">${d.estrias} estrías</span>`);
  if(!d.cerrada) chips.push(`<span class="chip warn">malla abierta</span>`);
  document.getElementById('crDatos').innerHTML = chips.join('');
  document.getElementById('crAvisos').innerHTML =
    (d.avisos || []).map(a => `<div class="aviso">⚠ ${a}</div>`).join('');
}

function pedirVista(){
  if(!crClave) return;
  clearTimeout(crTimer);
  document.getElementById('crLienzo').classList.add('trabajando');
  crTimer = setTimeout(async () => {
    const serie = ++crSerie;
    try{
      const r = await fetch('/api/vista', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({clave: crClave, valores: crValores,
                              vista: crVistaManual ? crVista : null})});
      const d = await r.json();
      if(serie !== crSerie) return;      // llegó tarde: ya hay otra en curso
      if(d.vista && !crVistaManual){ crVista = d.vista; sincronizarVista(); }
      if(d.png) document.getElementById('crImg').src = d.png;
      if(d.datos) pintarDatos(d.datos);
      if(d.ok === false) toast('✗ ' + (d.mensaje || 'No se pudo calcular'));
    }catch(e){
      if(serie === crSerie) toast('✗ Error al calcular la vista previa');
    }finally{
      if(serie === crSerie)
        document.getElementById('crLienzo').classList.remove('trabajando');
    }
  }, 280);
}

async function guardarDiseno(){
  const btn = document.getElementById('crGuardar');
  btn.disabled = true;
  btn.textContent = 'Generando…';
  try{
    const r = await fetch('/api/crear', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({clave: crClave, valores: crValores,
                            vista: crVistaManual ? crVista : null,
                            nombre: document.getElementById('crNombre').value})});
    const res = await r.json();
    toast((res.ok ? '✓ ' : '✗ ') + res.mensaje);
    if(res.ok) await cargarMios();
  }catch(e){ toast('✗ Error de conexión'); }
  finally{
    btn.disabled = false;
    btn.textContent = 'Guardar en mi carpeta';
  }
}

document.getElementById('precio').addEventListener('input', () => {
  config.precio_kg = precioKg() || null;
  guardarConfig();
  if(vista === 'crear') pedirVista(); else render();
});
document.getElementById('paquete').addEventListener('change', e => {
  config.paquete_activo = parseInt(e.target.value, 10);
  guardarConfig();
  if(vista === 'crear') pedirVista(); else render();
});
document.addEventListener('keydown', e => {
  if(e.key === 'Escape'){
    cerrarMenu(true); cerrarPaqueteria(); cerrarMuestrario(); cerrarMover(); cancelarRenombrar();
    cerrarSheets(); cerrarAbono(); cerrarHistorial(); cerrarOrden(); cerrarFacDatos(); cerrarRfc();
    document.querySelectorAll('.fac-menu[open]').forEach(d => { d.open = false; });
    if(vista === 'finanzas' && finEditando) finLimpiar();
  }
});

['crGiro','crElev'].forEach(id => {
  document.getElementById(id).addEventListener('input', e => {
    crVistaManual = true;
    crVista = {giro: parseFloat(document.getElementById('crGiro').value),
               elevacion: parseFloat(document.getElementById('crElev').value)};
    pedirVista();
  });
});
// primero los diseños (Mi negocio los usa para elegir) y luego la última pestaña
cargarMios().catch(() => toast('✗ No pude leer la carpeta de diseños'))
            .finally(() => cambiarVista(vista));
</script>
</body>
</html>""".replace("__MONEDA__", MONEDA).replace("__APP_NOMBRE__", nombre_app())


# ----------------------------------------------------------
#  SERVIDOR
# ----------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    carpeta = None            # se asigna al arrancar
    carpeta_descargas = None  # ídem

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _archivo(self, ruta: Path, tipo: str):
        try:
            body = ruta.read_bytes()
        except OSError:
            self._json({"error": "no encontrado"}, 404)
            return
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=3600")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/index"):
            body = pagina_html(self.carpeta).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/designs":
            disenos = escanear(self.carpeta)
            precios = [d["precio_kg"] for d in disenos if d["precio_kg"]]
            sugerido = round(precios[0]) if precios else PRECIO_KG_DEFECTO
            self._json({
                "carpeta": str(self.carpeta),
                "precio_sugerido": sugerido,
                "config": cargar_config(self.carpeta),
                "disenos": disenos,
                "destinos": destinos(self.carpeta),
                "etapas": ETAPAS,
            })
        elif self.path == "/marca/logo":
            self._archivo(LOGO_MARCA, "image/jpeg")
        elif self.path == "/api/negocio":
            self._json({"meses": cargar_negocio(self.carpeta)})
        elif self.path == "/api/generadores":
            self._json(catalogo_generadores())
        elif self.path.startswith("/api/finanzas"):
            self._get_finanzas()
        elif self.path.startswith("/api/semana"):
            self._get_semana()
        elif self.path.startswith("/api/facturas"):
            self._get_facturas()
        elif self.path == "/api/downloads":
            disenos = escanear(self.carpeta_descargas) if self.carpeta_descargas.exists() else []
            self._json({
                "carpeta": str(self.carpeta_descargas),
                "disenos": disenos,
            })
        else:
            self._json({"error": "no encontrado"}, 404)

    # ---------------- Finanzas ----------------
    def _get_finanzas(self):
        if not HAY_FINANZAS:
            self._json({"ok": False, "falta": True, "mensaje": MSG_SIN_FINANZAS})
            return
        partes = urlsplit(self.path)
        try:
            if partes.path == "/api/finanzas":
                datos = finanzas.cargar()
                leer_conexion = getattr(finanzas, "leer_conexion", None)
                self._json({
                    "ok": True,
                    "compras": datos["compras"],
                    "abonos": datos.get("abonos", []),
                    "deuda": finanzas.deuda(datos) if hasattr(finanzas, "deuda") else None,
                    "pendiente": datos["pendiente"],
                    "ultima_sync": datos.get("ultima_sync"),
                    "conectado": bool(leer_conexion and leer_conexion()),
                    "catalogos": {"proveedores": finanzas.PROVEEDORES,
                                  "categorias": finanzas.CATEGORIAS,
                                  "unidades": finanzas.UNIDADES},
                })
            elif partes.path == "/api/finanzas/comprobante":
                ident = (parse_qs(partes.query).get("id") or [""])[0]
                encontrado = finanzas.ruta_comprobante(ident)
                if not encontrado:
                    self._json({"error": "no encontrado"}, 404)
                    return
                ruta, tipo = encontrado
                body = ruta.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            elif partes.path == "/api/finanzas/conexion":
                con = finanzas.leer_conexion()
                self._json({"ok": True, "conectado": bool(con),
                            "url": con["url"] if con else "",
                            "script": finanzas.script_apps()})
            elif partes.path == "/api/finanzas/csv":
                body = finanzas.a_csv(finanzas.cargar()["compras"]).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition",
                                 'attachment; filename="compras-savia-raiz.csv"')
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            else:
                self._json({"error": "no encontrado"}, 404)
        except finanzas.RegistroDanado as e:
            self._json({"ok": False, "mensaje": str(e)})

    def _post_finanzas(self, data):
        if not HAY_FINANZAS:
            self._json({"ok": False, "falta": True, "mensaje": MSG_SIN_FINANZAS})
            return
        try:
            if self.path == "/api/finanzas/guardar":
                ok, compra, errores = finanzas.guardar_compra(data.get("compra"))
                self._json({"ok": ok, "compra": compra, "errores": errores})
            elif self.path == "/api/finanzas/borrar":
                ok = finanzas.borrar_compra(data.get("id"))
                self._json({"ok": ok, "mensaje": "Compra borrada" if ok else "Esa compra ya no existe"})
            elif self.path == "/api/finanzas/sincronizar":
                self._json(finanzas.sincronizar())
            elif self.path == "/api/finanzas/conexion":
                self._json(finanzas.guardar_conexion(data.get("url")))
            elif self.path == "/api/finanzas/abono":
                self._json(finanzas.abonar(data.get("fecha"), data.get("monto"), data.get("nota"),
                                           data.get("compra") or None,
                                           bool(data.get("vista_previa"))))
            elif self.path == "/api/finanzas/abono/borrar":
                ok = finanzas.borrar_abono(data.get("id"))
                self._json({"ok": ok, "mensaje": "Abono borrado" if ok else "Ese abono ya no existe"})
            elif self.path == "/api/finanzas/primero":
                ok = finanzas.pagar_primero(data.get("id"))
                self._json({"ok": ok, "mensaje": "Va primero en la fila" if ok
                            else "Esa compra no está en la fila de pago"})
            elif self.path == "/api/finanzas/orden":
                ok = finanzas.ordenar_fila(data.get("ids"))
                self._json({"ok": ok, "mensaje": "Orden guardado" if ok
                            else "Esas compras ya no están en la fila de pago"})
            elif self.path == "/api/finanzas/historial":
                self._json(finanzas.historial(data.get("accion"), data.get("hoja"),
                                              data.get("categorias")))
            else:   # /api/finanzas/comprobante
                ok, msg = finanzas.guardar_comprobante(
                    data.get("id"), data.get("nombre"), data.get("base64"))
                self._json({"ok": ok, "mensaje": msg})
        except finanzas.RegistroDanado as e:
            self._json({"ok": False, "mensaje": str(e)})

    # ---------------- La semana ----------------
    def _get_semana(self):
        if not HAY_SEMANA:
            self._json({"ok": False, "falta": True, "mensaje": MSG_SIN_SEMANA})
            return
        partes = urlsplit(self.path)
        if partes.path == "/api/semana":
            c = (parse_qs(partes.query).get("clave") or [None])[0]
            r = semana_ml.para_pagina(c)
            r["ok"] = True
            self._json(r)
        elif partes.path == "/api/semana/estado":
            self._json(dict(semana_ml.estado(), ok=True))
        else:
            self._json({"error": "no encontrado"}, 404)

    def _post_semana(self, data):
        if not HAY_SEMANA:
            self._json({"ok": False, "falta": True, "mensaje": MSG_SIN_SEMANA})
            return
        if not semana_ml.hay_cliente():
            self._json({"ok": False, "mensaje": semana_ml.MSG_SIN_CLIENTE})
            return
        if semana_ml.estado()["trabajando"]:
            self._json({"ok": False, "ocupado": True, "mensaje": "Ya estoy trayendo la semana"})
            return
        lunes = semana_ml.lunes_de_clave(data.get("clave"))
        if lunes:       # una semana en particular
            hilo = threading.Thread(target=semana_ml.traer, args=(lunes,),
                                    kwargs={"carpeta_disenos": self.carpeta}, daemon=True)
        else:           # las que falten y la de hoy
            hilo = threading.Thread(target=semana_ml.traer_a_mano,
                                    kwargs={"carpeta_disenos": self.carpeta}, daemon=True)
        hilo.start()
        self._json({"ok": True, "trabajando": True})

    # ---------------- Facturas ----------------
    def _get_facturas(self):
        if not HAY_FACTURAS:
            self._json({"ok": False, "falta": True, "mensaje": MSG_SIN_FACTURAS})
            return
        partes = urlsplit(self.path)
        q = parse_qs(partes.query)
        try:
            if partes.path == "/api/facturas":
                self._json(facturas.del_mes((q.get("mes") or [""])[0]))
            elif partes.path == "/api/facturas/archivo":
                encontrado = facturas.ruta((q.get("id") or [""])[0], (q.get("n") or ["0"])[0])
                if not encontrado:
                    self._json({"error": "no encontrado"}, 404)
                    return
                ruta, tipo, _ = encontrado
                self._archivo(ruta, tipo)
            elif partes.path == "/api/facturas/paquete":
                armado = facturas.paquete((q.get("mes") or [""])[0])
                if not armado:
                    self._json({"error": "no encontrado"}, 404)
                    return
                body, nombre, _ = armado
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", 'attachment; filename="%s"' % nombre)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            else:
                self._json({"error": "no encontrado"}, 404)
        except finanzas.RegistroDanado as e:
            self._json({"ok": False, "mensaje": str(e)})

    def _post_facturas(self, data):
        if not HAY_FACTURAS:
            self._json({"ok": False, "falta": True, "mensaje": MSG_SIN_FACTURAS})
            return
        try:
            if self.path == "/api/facturas/subir":
                self._json(facturas.subir(data.get("nombre"), data.get("base64"),
                                          data.get("mes"), data.get("datos")))
            elif self.path == "/api/facturas/agregar":
                self._json(facturas.agregar_archivo(data.get("id"), data.get("nombre"),
                                                    data.get("base64")))
            elif self.path == "/api/facturas/editar":
                self._json(facturas.editar(data.get("id"), data.get("cambios")))
            elif self.path == "/api/facturas/borrar":
                self._json(facturas.borrar(data.get("id")))
            elif self.path == "/api/facturas/traer_ml":
                self._json(facturas.traer_ml(data.get("mes")))
            elif self.path == "/api/facturas/rfc":
                self._json(facturas.guardar_rfc(data.get("rfc")))
            else:   # /api/facturas/hoja
                self._json(facturas.subir_pendientes())
        except finanzas.RegistroDanado as e:
            self._json({"ok": False, "mensaje": str(e)})

    def do_POST(self):
        if self.path not in ("/api/rename", "/api/delete", "/api/mover", "/api/abrir",
                             "/api/mover_a",
                             "/api/deshacer_mover", "/api/carpeta_nueva",
                             "/api/delete_multi", "/api/mover_multi",
                             "/api/vista", "/api/crear", "/api/muestra",
                             "/api/datos_set",
                             "/api/config_set", "/api/negocio_set",
                             "/api/finanzas/guardar", "/api/finanzas/borrar",
                             "/api/finanzas/comprobante", "/api/finanzas/sincronizar",
                             "/api/finanzas/conexion", "/api/finanzas/abono",
                             "/api/finanzas/abono/borrar", "/api/finanzas/primero",
                             "/api/finanzas/historial", "/api/finanzas/orden",
                             "/api/semana/traer",
                             "/api/facturas/subir", "/api/facturas/agregar",
                             "/api/facturas/editar", "/api/facturas/borrar",
                             "/api/facturas/traer_ml", "/api/facturas/rfc",
                             "/api/facturas/hoja"):
            self._json({"ok": False, "mensaje": "ruta desconocida"}, 404)
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n))
        except Exception:
            self._json({"ok": False, "mensaje": "petición inválida"}, 400)
            return

        if self.path.startswith("/api/finanzas/"):
            self._post_finanzas(data if isinstance(data, dict) else {})
            return
        if self.path == "/api/semana/traer":
            self._post_semana(data if isinstance(data, dict) else {})
            return
        if self.path.startswith("/api/facturas/"):
            self._post_facturas(data if isinstance(data, dict) else {})
            return

        if self.path in ("/api/vista", "/api/crear", "/api/muestra"):
            if not HAY_GENERADORES:
                self._json({"ok": False, "mensaje": "Falta la carpeta generadores/."})
                return
            try:
                if self.path == "/api/vista":
                    self._json(vista_previa(data))
                elif self.path == "/api/muestra":
                    self._json(muestra_planta(data))
                else:
                    ok, msg, nombre = generar_diseno(self.carpeta, data)
                    self._json({"ok": ok, "mensaje": msg, "nombre": nombre})
            except Exception as e:
                self._json({"ok": False, "mensaje": "Error del generador: %s" % e})
            return

        if self.path == "/api/rename":
            viejo = data.get("viejo", "")
            ok, msg, final = renombrar(self.carpeta, viejo, data.get("nuevo", ""))
            if ok:
                migrar_datos(self.carpeta, viejo, final)
            self._json({"ok": ok, "mensaje": msg, "nombre_final": final})
        elif self.path == "/api/mover_a":
            destino = data.get("destino", "")
            if not isinstance(destino, str):
                self._json({"ok": False, "mensaje": "Ruta no válida"})
                return
            self._json({"ok": True,
                        "resultados": mover_lote(self.carpeta, _lista_archivos(data),
                                                 destino)})
        elif self.path == "/api/deshacer_mover":
            self._json({"ok": True,
                        "resultados": deshacer_movidos(self.carpeta,
                                                       data.get("movidos"))})
        elif self.path == "/api/carpeta_nueva":
            ok, msg, ruta = crear_subcarpeta(self.carpeta, data.get("nombre"))
            self._json({"ok": ok, "mensaje": msg, "ruta": ruta})
        elif self.path == "/api/delete":
            base = (self.carpeta_descargas
                    if data.get("origen") == "descargas" else self.carpeta)
            archivo = data.get("archivo", "")
            ok, msg = eliminar(base, archivo)
            if ok and data.get("origen") != "descargas":
                migrar_datos(self.carpeta, archivo, "")
            self._json({"ok": ok, "mensaje": msg})
        elif self.path == "/api/delete_multi":
            base = (self.carpeta_descargas
                    if data.get("origen") == "descargas" else self.carpeta)
            resultados = eliminar_varios(base, _lista_archivos(data))
            if data.get("origen") != "descargas":
                for r in resultados:
                    if r["ok"]:
                        migrar_datos(self.carpeta, r["archivo"], "")
            self._json({"ok": True, "resultados": resultados})
        elif self.path == "/api/datos_set":
            archivo = data.get("archivo", "")
            if not archivo:
                self._json({"ok": False, "mensaje": "Falta el archivo"})
                return
            ok, entrada = set_datos(self.carpeta, archivo, data.get("campos") or {})
            self._json({"ok": ok, "mensaje": "Guardado" if ok else "No se pudo guardar",
                       "datos": entrada})
        elif self.path == "/api/negocio_set":
            ok, mes = guardar_mes(self.carpeta, data.get("mes", ""),
                                  data.get("datos") or {})
            self._json({"ok": ok, "mensaje": "Guardado" if ok else "No se pudo guardar",
                        "datos": mes})
        elif self.path == "/api/config_set":
            ok, cfg = guardar_config(self.carpeta, data.get("config") or {})
            self._json({"ok": ok, "mensaje": "Guardado" if ok else "No se pudo guardar",
                       "config": cfg})
        elif self.path == "/api/mover_multi":
            self._json({"ok": True,
                        "resultados": mover_varios(self.carpeta_descargas, self.carpeta,
                                                   _lista_archivos(data))})
        elif self.path == "/api/abrir":
            base = (self.carpeta_descargas
                    if data.get("origen") == "descargas" else self.carpeta)
            ok, msg = abrir_en_bambu(base, data.get("archivo", ""))
            self._json({"ok": ok, "mensaje": msg})
        else:  # /api/mover
            ok, msg, final = mover_desde_descargas(self.carpeta_descargas, self.carpeta,
                                                    data.get("archivo", ""))
            self._json({"ok": ok, "mensaje": msg, "nombre_final": final})

    def log_message(self, *a):
        pass  # silenciar el log de cada request


def abrir_servidor():
    """Levanta el servidor en PUERTO; si está ocupado, prueba los siguientes.

    Lo normal es que esté ocupado porque quedó otra galería corriendo de
    antes. En vez de reventar con un traceback, avisa y se corre de puerto.
    """
    for puerto in range(PUERTO, PUERTO + 20):
        try:
            servidor = ThreadingHTTPServer(("127.0.0.1", puerto), Handler)
        except OSError as e:
            if e.errno != errno.EADDRINUSE:
                raise
            if puerto == PUERTO:
                print(f"⚠  El puerto {PUERTO} ya está ocupado "
                      "(¿dejaste otra galería abierta?).")
                print("   Para cerrar la anterior:  "
                      f"kill $(lsof -ti tcp:{PUERTO})")
            continue
        if puerto != PUERTO:
            print(f"   Uso el puerto {puerto} en su lugar.\n")
        return servidor, puerto
    print(f"\n⚠  No encontré un puerto libre entre {PUERTO} y {PUERTO + 19}.")
    sys.exit(1)


def main():
    carpeta = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else CARPETA_DEFECTO
    if not carpeta.exists():
        print(f"⚠  No existe la carpeta:\n   {carpeta}\n")
        print("   Pásala como argumento:")
        print('   python3 catalogo3d.py "/ruta/a/tu/carpeta"')
        sys.exit(1)

    Handler.carpeta = carpeta
    Handler.carpeta_descargas = CARPETA_DESCARGAS
    n = len(list(carpeta.glob("*.3mf")))
    servidor, puerto = abrir_servidor()
    url = f"http://127.0.0.1:{puerto}/"

    print("=" * 52)
    print("  Catálogo 3D en marcha")
    print("=" * 52)
    print(f"  Carpeta : {carpeta}")
    print(f"  Archivos: {n} .3mf")
    print(f"  Abre    : {url}")
    print("  (Ctrl+C para detener)")
    print("=" * 52)

    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    programar_reloj(carpeta, RELOJ_PRIMERA)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\n  Detenido. ¡Hasta luego!")
        servidor.shutdown()


if __name__ == "__main__":
    main()