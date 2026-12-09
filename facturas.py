#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Facturas por mes para el contador (pestaña Finanzas de la galería).

Se suben PDF, XML (CFDI) o fotos. Del XML se lee fecha, emisor, total, IVA y
folio fiscal; el mes sale de la fecha de la factura. El PDF y el XML con el
mismo nombre se juntan en una sola factura. Un folio repetido no entra dos
veces.

Todo vive fuera del repo (es público):
  ~/.catalogo3d/finanzas/facturas/indice.json
  ~/.catalogo3d/finanzas/facturas/AAAA-MM/<archivo>
y se copia a ~/Desktop/SAVIA RAIZ/Facturas/AAAA-MM Mes/, la carpeta que ya
se le pasa al contador (si existe; no se crea).

«Paquete del mes» arma un ZIP con los archivos del mes —también los
comprobantes de las compras— y resumen.csv.

«Traer de MercadoLibre» baja las facturas de las compras del usuario como
comprador y se queda solo con las que vienen a su RFC.

Solo biblioteca estándar.
"""

import base64
import binascii
import csv
import io
import json
import re
import secrets
import shutil
import threading
import zipfile
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

import finanzas

TIPOS = {"pdf": "application/pdf", "xml": "application/xml",
         "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}
MAX_ARCHIVO = 10 * 1024 * 1024
MSG_TIPO = "Solo PDF, XML o foto de hasta 10 MB"
MSG_ILEGIBLE = "Esa factura no la pude leer"
RE_ID = re.compile(r"^f_[0-9a-f]{10}$")
RE_MES = re.compile(r"^\d{4}-\d{2}$")
RE_RFC = re.compile(r"^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$")
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
COLUMNAS_RESUMEN = ["Fecha", "Emisor", "RFC emisor", "Total", "IVA", "Folio fiscal",
                    "Compra ligada", "Archivo", "A tu nombre"]

_CANDADO = threading.RLock()


# ----------------------------------------------------------
#  RUTAS (se calculan al usarse: las pruebas cambian HOME)
# ----------------------------------------------------------
def directorio() -> Path:
    return finanzas.directorio() / "facturas"


def ruta_indice() -> Path:
    return directorio() / "indice.json"


def ruta_config() -> Path:
    return finanzas.directorio() / "config.json"


def carpeta_savia() -> Path:
    return Path.home() / "Desktop" / "SAVIA RAIZ" / "Facturas"


def nombre_mes(mes: str) -> str:
    """«2026-11 Noviembre», como las carpetas que ya existen."""
    return "%s %s" % (mes, MESES[int(mes[5:7]) - 1])


# ----------------------------------------------------------
#  RFC del negocio (privado)
# ----------------------------------------------------------
def leer_rfc():
    try:
        return json.loads(ruta_config().read_text(encoding="utf-8")).get("rfc") or None
    except (OSError, ValueError):
        return None


def guardar_rfc(rfc) -> dict:
    r = str(rfc or "").strip().upper().replace(" ", "")
    if not RE_RFC.match(r):
        return {"ok": False, "mensaje": "Ese RFC no se ve bien (12 o 13 letras y números)"}
    try:
        datos = json.loads(ruta_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = {}
    datos["rfc"] = r
    finanzas._escribir_atomico(ruta_config(), (json.dumps(datos, indent=2) + "\n").encode("utf-8"))
    with _CANDADO:
        ind = cargar()
        for f in ind["facturas"]:
            f["a_tu_nombre"] = _a_tu_nombre(f.get("rfc_receptor"), r)
        _guardar(ind)
    return {"ok": True, "rfc": r}


def _a_tu_nombre(receptor, rfc):
    if not receptor or not rfc:
        return None
    return str(receptor).upper() == rfc


# ----------------------------------------------------------
#  CFDI
# ----------------------------------------------------------
def _local(etiqueta: str) -> str:
    return etiqueta.rsplit("}", 1)[-1]


def _float(x):
    try:
        return round(float(x), 2)
    except (TypeError, ValueError):
        return None


def leer_cfdi(contenido: bytes):
    """Los datos de un CFDI 3.3 o 4.0, o None si no es uno. No se parsea
    nada que traiga DOCTYPE o ENTITY (un XML así no es una factura)."""
    if not contenido:
        return None
    mayus = contenido.upper()
    if b"<!DOCTYPE" in mayus or b"<!ENTITY" in mayus:
        return None
    try:
        raiz = ElementTree.fromstring(contenido)
    except ElementTree.ParseError:
        return None
    if _local(raiz.tag) != "Comprobante":
        return None
    a = raiz.attrib
    datos = {"fecha": str(a.get("Fecha") or "")[:10], "subtotal": _float(a.get("SubTotal")),
             "total": _float(a.get("Total")), "serie": a.get("Serie"), "folio": a.get("Folio"),
             "emisor": None, "rfc_emisor": None, "receptor": None, "rfc_receptor": None,
             "iva": None, "uuid": None}
    for hijo in raiz:
        n = _local(hijo.tag)
        if n == "Emisor":
            datos["emisor"] = hijo.attrib.get("Nombre")
            datos["rfc_emisor"] = (hijo.attrib.get("Rfc") or "").upper() or None
        elif n == "Receptor":
            datos["receptor"] = hijo.attrib.get("Nombre")
            datos["rfc_receptor"] = (hijo.attrib.get("Rfc") or "").upper() or None
        elif n == "Impuestos":
            datos["iva"] = _float(hijo.attrib.get("TotalImpuestosTrasladados"))
    for el in raiz.iter():
        if _local(el.tag) == "TimbreFiscalDigital":
            datos["uuid"] = (el.attrib.get("UUID") or "").upper() or None
    try:
        date.fromisoformat(datos["fecha"])
    except ValueError:
        return None
    if datos["total"] is None:
        return None
    if not datos["emisor"]:
        datos["emisor"] = datos["rfc_emisor"] or "Sin nombre"
    return datos


# ----------------------------------------------------------
#  ÍNDICE
# ----------------------------------------------------------
def cargar() -> dict:
    try:
        d = json.loads(ruta_indice().read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("facturas"), list):
            d.setdefault("sin_factura_ml", {})
            d.setdefault("hoja_pendiente", [])
            return d
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        raise finanzas.RegistroDanado("El índice de facturas está dañado; no lo toco")
    return {"version": 1, "facturas": [], "sin_factura_ml": {}, "hoja_pendiente": []}


def _guardar(d: dict):
    finanzas._escribir_atomico(ruta_indice(), (json.dumps(d, ensure_ascii=False, indent=1)
                                               + "\n").encode("utf-8"))


def _pendiente_hoja(d: dict, *meses):
    for m in meses:
        if m and m not in d["hoja_pendiente"]:
            d["hoja_pendiente"].append(m)


def _nuevo_id(d) -> str:
    usados = {f["id"] for f in d["facturas"]}
    while True:
        i = "f_" + secrets.token_hex(5)
        if i not in usados:
            return i


def _limpiar_nombre(nombre: str) -> str:
    """Solo el nombre (sin carpetas), con caracteres seguros."""
    base = Path(str(nombre or "").replace("\\", "/")).name
    base = re.sub(r"[^\w .()-]", "_", base, flags=re.UNICODE).strip(" .")
    if not base:
        base = "factura"
    tallo, punto, ext = base.rpartition(".")
    if not punto:
        tallo, ext = base, ""
    return (tallo[:100] or "factura") + ("." + ext.lower() if ext else "")


def _tallo(nombre: str) -> str:
    return Path(nombre).stem.lower()


def _decodificar(nombre, b64):
    """(ext, bytes) o lanza ValueError con el mensaje para el usuario."""
    ext = Path(str(nombre or "")).suffix.lower().lstrip(".")
    if ext not in TIPOS:
        raise ValueError(MSG_TIPO)
    texto = str(b64 or "")
    if texto.startswith("data:"):
        texto = texto.split(",", 1)[-1]
    if len(texto) > (MAX_ARCHIVO // 3 + 2) * 4 + 64:
        raise ValueError(MSG_TIPO)
    try:
        contenido = base64.b64decode(texto, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("El archivo llegó dañado; vuelve a subirlo")
    if not contenido or len(contenido) > MAX_ARCHIVO:
        raise ValueError(MSG_TIPO)
    return ext, contenido


def _destino(mes: str, nombre: str) -> str:
    """«AAAA-MM/nombre» libre dentro de la carpeta del mes."""
    carpeta = directorio() / mes
    limpio = _limpiar_nombre(nombre)
    tallo, ext = Path(limpio).stem, Path(limpio).suffix
    candidato, n = limpio, 2
    while (carpeta / candidato).exists():
        candidato = "%s (%d)%s" % (tallo, n, ext)
        n += 1
    return "%s/%s" % (mes, candidato)


def _escribir_archivo(rel: str, contenido: bytes):
    finanzas._escribir_atomico(directorio() / rel, contenido)


def _validar_datos(datos, mes_visto):
    """Fecha, emisor y total escritos a mano para un PDF o foto."""
    datos = datos or {}
    errores = {}
    fecha = str(datos.get("fecha") or "").strip()
    try:
        date.fromisoformat(fecha)
    except ValueError:
        errores["fecha"] = "Pon la fecha de la factura"
    emisor = str(datos.get("emisor") or "").strip()[:120]
    if not emisor:
        errores["emisor"] = "¿Quién la emitió?"
    total = _float(datos.get("total"))
    if total is None or total <= 0:
        errores["total"] = "El total debe ser un número mayor a cero"
    return errores, {"fecha": fecha, "emisor": emisor, "total": total}


# ----------------------------------------------------------
#  SUBIR
# ----------------------------------------------------------
def _registrar(d, nombre, ext, contenido, mes_visto, datos=None, origen="subida"):
    """Mete un archivo al índice d (ya bajo candado). Devuelve el resultado
    para la página. No guarda el índice."""
    rfc = leer_rfc()
    tallo = _tallo(nombre)
    if ext == "xml":
        cfdi = leer_cfdi(contenido)
        if not cfdi:
            return {"ok": False, "mensaje": MSG_ILEGIBLE}
        if cfdi["uuid"]:
            rep = next((f for f in d["facturas"] if f.get("uuid") == cfdi["uuid"]), None)
            if rep:
                return {"ok": False, "repetida": True, "id": rep["id"],
                        "mensaje": "Ya tenías esta factura (%s, %s)" % (rep["fecha"], rep["emisor"])}
        mes = cfdi["fecha"][:7]
        # su PDF pudo llegar antes: se junta
        pareja = next((f for f in d["facturas"] if f["mes"] == mes and not f.get("uuid")
                       and any(_tallo(a) == tallo for a in f["archivos"])), None)
        f = pareja or {"id": _nuevo_id(d), "archivos": [], "origen": origen, "compra": None,
                       "copias": []}
        f.update({k: cfdi[k] for k in ("fecha", "emisor", "rfc_emisor", "rfc_receptor",
                                       "subtotal", "iva", "total", "uuid")})
        f["mes"] = mes
        f["a_tu_nombre"] = _a_tu_nombre(cfdi["rfc_receptor"], rfc)
        rel = _destino(mes, nombre)
        _escribir_archivo(rel, contenido)
        f["archivos"].append(rel)
        if not pareja:
            d["facturas"].append(f)
        _pendiente_hoja(d, mes)
        return {"ok": True, "id": f["id"], "mes": mes, "juntada": bool(pareja), "factura": f}

    # PDF o foto: ¿es la pareja de un XML ya subido?
    pareja = next((f for f in d["facturas"]
                   if any(_tallo(a) == tallo and a.endswith(".xml") for a in f["archivos"])
                   and not any(_tallo(a) == tallo and not a.endswith(".xml") for a in f["archivos"])),
                  None)
    if pareja:
        rel = _destino(pareja["mes"], nombre)
        _escribir_archivo(rel, contenido)
        pareja["archivos"].append(rel)
        return {"ok": True, "id": pareja["id"], "mes": pareja["mes"], "juntada": True,
                "factura": pareja}
    if not datos:
        return {"ok": False, "pide_datos": True, "nombre": nombre, "mes": mes_visto,
                "mensaje": "Este archivo no trae datos: dime fecha, emisor y total"}
    errores, limpio = _validar_datos(datos, mes_visto)
    if errores:
        return {"ok": False, "pide_datos": True, "errores": errores, "nombre": nombre,
                "mensaje": "Revisa los datos marcados"}
    mes = limpio["fecha"][:7]
    rel = _destino(mes, nombre)
    _escribir_archivo(rel, contenido)
    f = {"id": _nuevo_id(d), "mes": mes, "fecha": limpio["fecha"], "emisor": limpio["emisor"],
         "rfc_emisor": None, "rfc_receptor": None, "subtotal": None, "iva": None,
         "total": limpio["total"], "uuid": None, "archivos": [rel], "origen": origen,
         "compra": None, "a_tu_nombre": None, "copias": []}
    d["facturas"].append(f)
    _pendiente_hoja(d, mes)
    return {"ok": True, "id": f["id"], "mes": mes, "juntada": False, "factura": f}


def subir(nombre, b64, mes_visto=None, datos=None) -> dict:
    """Un archivo subido desde la página. {ok, id, mes, juntada, copia} o
    {ok: False, mensaje, pide_datos?, repetida?}."""
    try:
        ext, contenido = _decodificar(nombre, b64)
    except ValueError as e:
        return {"ok": False, "mensaje": str(e)}
    with _CANDADO:
        d = cargar()
        r = _registrar(d, nombre, ext, contenido, mes_visto, datos)
        if r.get("ok"):
            f = r.pop("factura")
            r["copia"] = copiar_a_savia(f)
            _guardar(d)
        else:
            r.pop("factura", None)
    return r


def agregar_archivo(ident, nombre, b64) -> dict:
    """«Agregar PDF» a una factura ya guardada."""
    try:
        ext, contenido = _decodificar(nombre, b64)
    except ValueError as e:
        return {"ok": False, "mensaje": str(e)}
    if ext == "xml":
        return {"ok": False, "mensaje": "El XML súbelo como factura nueva"}
    with _CANDADO:
        d = cargar()
        f = _buscar(d, ident)
        if not f:
            return {"ok": False, "mensaje": "Esa factura ya no existe"}
        rel = _destino(f["mes"], nombre)
        _escribir_archivo(rel, contenido)
        f["archivos"].append(rel)
        copia = copiar_a_savia(f)
        _guardar(d)
    return {"ok": True, "id": ident, "copia": copia}


def _buscar(d, ident):
    if not (isinstance(ident, str) and RE_ID.match(ident)):
        return None
    return next((f for f in d["facturas"] if f["id"] == ident), None)


# ----------------------------------------------------------
#  EDITAR, BORRAR, SERVIR
# ----------------------------------------------------------
def editar(ident, cambios) -> dict:
    """Cambiar de mes, ligar a una compra (o quitarla), o corregir fecha,
    emisor y total de una que se capturó a mano."""
    cambios = cambios or {}
    with _CANDADO:
        d = cargar()
        f = _buscar(d, ident)
        if not f:
            return {"ok": False, "mensaje": "Esa factura ya no existe"}
        mes_antes = f["mes"]
        if "compra" in cambios:
            c = cambios["compra"]
            if c in (None, ""):
                f["compra"] = None
            elif isinstance(c, str) and finanzas.RE_ID.match(c) and \
                    any(x.get("id") == c for x in finanzas.cargar()["compras"]):
                f["compra"] = c
            else:
                return {"ok": False, "mensaje": "Esa compra no existe"}
        if not f.get("uuid") and any(k in cambios for k in ("fecha", "emisor", "total")):
            errores, limpio = _validar_datos({"fecha": cambios.get("fecha", f["fecha"]),
                                              "emisor": cambios.get("emisor", f["emisor"]),
                                              "total": cambios.get("total", f["total"])}, f["mes"])
            if errores:
                return {"ok": False, "errores": errores, "mensaje": "Revisa los datos marcados"}
            f.update(limpio)
        if "mes" in cambios:
            mes = str(cambios["mes"] or "")
            if not RE_MES.match(mes) or not 1 <= int(mes[5:]) <= 12:
                return {"ok": False, "mensaje": "Ese mes no se ve bien"}
            if mes != f["mes"]:
                _quitar_copias(f)       # antes de mover: compara contra los de aquí
                nuevos = []
                for rel in f["archivos"]:
                    destino = _destino(mes, Path(rel).name)
                    (directorio() / destino).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    (directorio() / rel).replace(directorio() / destino)
                    nuevos.append(destino)
                f["archivos"], f["mes"] = nuevos, mes
                copiar_a_savia(f)
        _pendiente_hoja(d, mes_antes, f["mes"])
        _guardar(d)
    return {"ok": True, "id": ident, "mes": f["mes"]}


def borrar(ident) -> dict:
    with _CANDADO:
        d = cargar()
        f = _buscar(d, ident)
        if not f:
            return {"ok": False, "mensaje": "Esa factura ya no existe"}
        _quitar_copias(f)       # antes de borrar: compara contra los de aquí
        for rel in f["archivos"]:
            try:
                (directorio() / rel).unlink()
            except OSError:
                pass
        d["facturas"].remove(f)
        _pendiente_hoja(d, f["mes"])
        _guardar(d)
    return {"ok": True}


def ruta(ident, n=0):
    """(ruta, tipo, nombre) de un archivo de una factura del índice, o None.
    Solo ids del índice, nunca rutas sueltas."""
    f = _buscar(cargar(), ident)
    try:
        n = int(n)
    except (TypeError, ValueError):
        return None
    if not f or not 0 <= n < len(f["archivos"]):
        return None
    rel = f["archivos"][n]
    p = (directorio() / rel).resolve()
    if directorio().resolve() not in p.parents or not p.is_file():
        return None
    ext = p.suffix.lower().lstrip(".")
    return p, TIPOS.get(ext, "application/octet-stream"), p.name


# ----------------------------------------------------------
#  COPIA A SAVIA RAIZ
# ----------------------------------------------------------
def copiar_a_savia(f) -> dict:
    """Copia los archivos de la factura a SAVIA RAIZ/Facturas/AAAA-MM Mes/
    (Compras ML o Subidas). No crea SAVIA RAIZ ni pisa un archivo distinto
    con el mismo nombre."""
    base = carpeta_savia()
    if not base.parent.is_dir():
        return {"ok": False, "mensaje": "No encontré SAVIA RAIZ en el Escritorio; "
                                        "quedó solo en la galería"}
    sub = base / nombre_mes(f["mes"]) / ("Compras ML" if f.get("origen") == "ml" else "Subidas")
    f.setdefault("copias", [])
    try:
        sub.mkdir(parents=True, exist_ok=True)
        for rel in f["archivos"]:
            origen = directorio() / rel
            contenido = origen.read_bytes()
            nombre = Path(rel).name
            destino, n = sub / nombre, 2
            while destino.exists() and destino.read_bytes() != contenido:
                destino = sub / ("%s (%d)%s" % (Path(nombre).stem, n, Path(nombre).suffix))
                n += 1
            if not destino.exists():
                shutil.copyfile(origen, destino)
            if str(destino) not in f["copias"]:
                f["copias"].append(str(destino))
    except OSError as e:
        return {"ok": False, "mensaje": "No pude copiarla a SAVIA RAIZ (%s)" % e.strerror}
    return {"ok": True, "carpeta": str(sub)}


def _quitar_copias(f):
    """Borra las copias en SAVIA RAIZ, solo si siguen siendo idénticas a
    las de la galería (si el usuario las cambió, se quedan)."""
    nuestros = set()
    for rel in f["archivos"]:
        try:
            nuestros.add((directorio() / rel).read_bytes())
        except OSError:
            pass
    base = carpeta_savia().resolve() if carpeta_savia().exists() else None
    for c in f.get("copias") or []:
        p = Path(c)
        try:
            if base and base in p.resolve().parents and p.read_bytes() in nuestros:
                p.unlink()
        except OSError:
            pass
    f["copias"] = []


# ----------------------------------------------------------
#  EL MES
# ----------------------------------------------------------
def del_mes(mes) -> dict:
    """Las facturas del mes (subidas + comprobantes de compras), lo que
    falta y la suma."""
    if not (isinstance(mes, str) and RE_MES.match(mes)):
        return {"ok": False, "mensaje": "Ese mes no se ve bien"}
    d = cargar()
    compras = [c for c in finanzas.cargar()["compras"] if str(c.get("fecha", ""))[:7] == mes]
    lista = []
    for f in d["facturas"]:
        if f["mes"] != mes:
            continue
        x = {k: f.get(k) for k in ("id", "mes", "fecha", "emisor", "rfc_emisor", "total",
                                   "iva", "uuid", "compra", "origen", "a_tu_nombre")}
        x["archivos"] = [Path(a).name for a in f["archivos"]]
        x["de_compra"] = False
        lista.append(x)
    ligadas = {f.get("compra") for f in d["facturas"] if f.get("compra")}
    faltan = []
    for c in compras:
        if c["id"] in ligadas:
            continue
        if c.get("comprobante"):
            lista.append({"id": "compra:" + c["id"], "mes": mes, "fecha": c.get("fecha"),
                          "emisor": c.get("proveedor"), "concepto": c.get("concepto"),
                          "total": c.get("monto"), "iva": None, "uuid": None,
                          "compra": c["id"], "origen": "compra", "a_tu_nombre": None,
                          "archivos": [c["comprobante"]], "de_compra": True})
        elif c.get("factura"):
            faltan.append({"compra": c["id"], "fecha": c.get("fecha"),
                           "concepto": c.get("concepto"), "monto": c.get("monto"),
                           "motivo": "Dice «tiene factura» y no tiene archivo"})
    for s in d["sin_factura_ml"].get(mes) or []:
        faltan.append(dict(s, motivo="Compra en MercadoLibre sin factura del vendedor"))
    lista.sort(key=lambda x: (str(x.get("fecha") or ""), str(x.get("emisor") or "")))
    return {"ok": True, "mes": mes, "facturas": lista, "faltan": faltan,
            "cuantas": len(lista),
            "suma": round(sum(float(x.get("total") or 0) for x in lista), 2),
            "rfc": leer_rfc(), "hay_savia": carpeta_savia().parent.is_dir(),
            "hoja_pendiente": mes in d["hoja_pendiente"]}


def paquete(mes):
    """(bytes del ZIP, nombre, faltan) o None si el mes no se ve bien."""
    m = del_mes(mes)
    if not m.get("ok"):
        return None
    d = cargar()
    por_id = {f["id"]: f for f in d["facturas"]}
    salida = io.BytesIO()
    usados = set()
    filas = []

    def nombre_libre(n):
        tallo, ext, k = Path(n).stem, Path(n).suffix, 2
        candidato = n
        while candidato.lower() in usados:
            candidato = "%s (%d)%s" % (tallo, k, ext)
            k += 1
        usados.add(candidato.lower())
        return candidato

    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for x in m["facturas"]:
            if x["de_compra"]:
                rutas = [finanzas.carpeta_comprobantes() / Path(x["archivos"][0]).name]
                sufijo = "%s %s" % (x.get("fecha") or "", x.get("concepto") or "")
                nombres = [_limpiar_nombre("%s%s" % (sufijo.strip(), rutas[0].suffix))]
            else:
                f = por_id[x["id"]]
                rutas = [directorio() / a for a in f["archivos"]]
                nombres = [Path(a).name for a in f["archivos"]]
            puestos = []
            for r, n in zip(rutas, nombres):
                if r.is_file():
                    final = nombre_libre(n)
                    z.write(r, final)
                    puestos.append(final)
            filas.append([x.get("fecha") or "", x.get("emisor") or "", x.get("rfc_emisor") or "",
                          x.get("total") if x.get("total") is not None else "",
                          x.get("iva") if x.get("iva") is not None else "",
                          x.get("uuid") or "", x.get("compra") or "",
                          " · ".join(puestos),
                          {True: "Sí", False: "No"}.get(x.get("a_tu_nombre"), "")])
        texto = io.StringIO()
        w = csv.writer(texto)
        w.writerow(COLUMNAS_RESUMEN)
        w.writerows(filas)
        if m["faltan"]:
            w.writerow([])
            w.writerow(["Faltan"])
            for f in m["faltan"]:
                w.writerow([f.get("fecha") or "", f.get("concepto") or "", "",
                            f.get("monto") or "", "", "", f.get("compra") or "", f["motivo"]])
        z.writestr("resumen.csv", "﻿" + texto.getvalue())
    return salida.getvalue(), "Facturas %s.zip" % mes, m["faltan"]


# ----------------------------------------------------------
#  MERCADOLIBRE: facturas de lo que compraste
# ----------------------------------------------------------
def traer_ml(mes) -> dict:
    """Baja las facturas de las compras del mes como comprador. Solo entran
    las que vienen a tu RFC; un 404 es «sin factura del vendedor»."""
    import semana_ml
    if not (isinstance(mes, str) and RE_MES.match(mes)):
        return {"ok": False, "mensaje": "Ese mes no se ve bien"}
    rfc = leer_rfc()
    if not rfc:
        return {"ok": False, "pide_rfc": True, "mensaje": "Primero dime tu RFC"}
    a, m = int(mes[:4]), int(mes[5:])
    sig = "%04d-%02d" % (a + (m == 12), 1 if m == 12 else m + 1)
    try:
        yo = (semana_ml._get("/users/me") or {}).get("id")
        ordenes = semana_ml._paginar("/orders/search", {
            "buyer": yo, "sort": "date_asc", "limit": 50,
            "order.date_created.from": "%s-01T00:00:00.000-06:00" % mes,
            "order.date_created.to": "%s-01T00:00:00.000-06:00" % sig})
    except Exception as e:   # noqa: BLE001
        return {"ok": False, "mensaje": semana_ml.mensaje_de(e)}
    nuevas, repetidas, ajenas, sin = 0, 0, 0, []
    vistos = set()
    with _CANDADO:
        d = cargar()
        for o in ordenes:
            if o.get("status") not in (None, "paid"):
                continue
            pack = o.get("pack_id") or o.get("id")
            if pack in vistos:
                continue
            vistos.add(pack)
            titulo = " · ".join(str((li.get("item") or {}).get("title") or "")
                                for li in o.get("order_items") or [])[:120]
            try:
                docs = (semana_ml._get("/packs/%s/fiscal_documents" % pack) or {}) \
                    .get("fiscal_documents") or []
            except Exception as e:   # noqa: BLE001
                if "404" in str(e):
                    docs = []
                else:
                    return {"ok": False, "mensaje": semana_ml.mensaje_de(e)}
            if not docs:
                sin.append({"orden": str(o.get("id")), "fecha": semana_ml.dia_mx(o.get("date_created")),
                            "concepto": titulo, "monto": o.get("total_amount")})
                continue
            por_tallo = {}
            for doc in docs:
                por_tallo.setdefault(_tallo(doc.get("filename") or doc.get("id")), []).append(doc)
            propias = 0
            for _, grupo in por_tallo.items():
                xml = next((x for x in grupo if str(x.get("file_type", "")).endswith("xml")), None)
                if not xml:
                    continue
                contenido = semana_ml._bajar("/packs/%s/fiscal_documents/%s" % (pack, xml["id"]))
                cfdi = leer_cfdi(contenido)
                if not cfdi or (cfdi.get("rfc_receptor") or "") != rfc:
                    ajenas += 1
                    continue
                propias += 1
                r = _registrar(d, xml.get("filename") or "%s.xml" % xml["id"], "xml",
                               contenido, mes, origen="ml")
                if r.get("repetida"):
                    repetidas += 1
                    continue
                if not r.get("ok"):
                    continue
                f = r["factura"]
                for doc in grupo:
                    if doc is xml or not str(doc.get("file_type", "")).endswith("pdf"):
                        continue
                    pdf = semana_ml._bajar("/packs/%s/fiscal_documents/%s" % (pack, doc["id"]))
                    rel = _destino(f["mes"], doc.get("filename") or "%s.pdf" % doc["id"])
                    _escribir_archivo(rel, pdf)
                    f["archivos"].append(rel)
                copiar_a_savia(f)
                nuevas += 1
            if not propias:
                sin.append({"orden": str(o.get("id")), "fecha": semana_ml.dia_mx(o.get("date_created")),
                            "concepto": titulo, "monto": o.get("total_amount")})
        d["sin_factura_ml"][mes] = sin
        _guardar(d)
    partes = ["%d nueva%s" % (nuevas, "" if nuevas == 1 else "s")]
    if repetidas:
        partes.append("%d ya estaban" % repetidas)
    if sin:
        partes.append("%d compra%s sin factura" % (len(sin), "" if len(sin) == 1 else "s"))
    return {"ok": True, "nuevas": nuevas, "repetidas": repetidas, "ajenas": ajenas,
            "sin_factura": len(sin), "mensaje": "De MercadoLibre: " + ", ".join(partes)}


# ----------------------------------------------------------
#  HOJA
# ----------------------------------------------------------
def filas_hoja(mes) -> list:
    m = del_mes(mes)
    filas = []
    for x in m.get("facturas") or []:
        filas.append([mes, x.get("fecha") or "", x.get("emisor") or "", x.get("rfc_emisor") or "",
                      x.get("total") if x.get("total") is not None else "",
                      x.get("iva") if x.get("iva") is not None else "",
                      x.get("uuid") or "", x.get("compra") or "",
                      " · ".join(x.get("archivos") or []),
                      {True: "Sí", False: "No"}.get(x.get("a_tu_nombre"), "")])
    return filas


def subir_pendientes() -> dict:
    """Sube a la hoja los meses que cambiaron. Sin hoja, no hace nada."""
    with _CANDADO:
        pendientes = list(cargar()["hoja_pendiente"])
    subidos = []
    for mes in pendientes:
        r = finanzas.escribir_en_hoja("facturas", {"mes": mes, "filas": filas_hoja(mes)})
        if not r.get("ok"):
            r["subidos"] = subidos
            return r
        subidos.append(mes)
    if subidos:
        with _CANDADO:
            d = cargar()
            d["hoja_pendiente"] = [m for m in d["hoja_pendiente"] if m not in subidos]
            _guardar(d)
    return {"ok": True, "subidos": subidos}
