#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Registro de compras del negocio (pestaña Finanzas de la galería).

Cada compra que se hace para Savia Raíz —filamento, paquetería, refacciones,
publicidad…— se apunta aquí con su fecha, proveedor, categoría y monto. Es la
base para el análisis de costos mes a mes.

Una compra puede quedar pendiente de pago (`credito`, tarjeta o a meses). Lo
que se va pagando se anota como **abono**: una entrada con su fecha y sus
`partes` (cuánto fue a cada compra). El «abono del día» se reparte en
cascada: termina la compra que se está pagando y lo que sobra empieza la
siguiente de la fila. El saldo nunca se guarda; sale de los abonos.

Todo vive FUERA del repo, porque el repo es público:

    ~/.catalogo3d/finanzas/              (700)
        compras.json                     (600)  el registro
        comprobantes/<id>.<ext>          (600)  foto o PDF de cada compra
        sheets.json                      (600)  URL del script y su clave

El registro manda. Si está conectada, la hoja «Compras Savia Raíz» de Google
Sheets es un reflejo: `sincronizar()` trae lo que se haya escrito directo en
la hoja (filas sin id) y luego la reescribe completa con finanzas_sheets.gs.

Solo biblioteca estándar. `catalog3d.py` lo importa; si falta, la galería
funciona igual y la pestaña Finanzas avisa.
"""

import base64
import binascii
import csv
import io
import json
import math
import os
import re
import secrets
import threading
import unicodedata
import urllib.error
import urllib.request
from datetime import date, datetime
from pathlib import Path

PROVEEDORES = ["MercadoLibre", "Amazon", "Tienda física", "Otro"]
CATEGORIAS = ["Filamento", "Paquetería", "Insumos", "Equipo",
              "Herramienta y refacciones", "Publicidad", "Servicios",
              "Impuestos", "Otro"]
UNIDADES = ["kg", "pieza", "paquete"]

# Comprobantes: foto o PDF de hasta 10 MB.
TIPOS_COMPROBANTE = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "heic": "image/heic",
}
MAX_COMPROBANTE = 10 * 1024 * 1024
MSG_COMPROBANTE = "Solo PDF o foto de hasta 10 MB"

RE_ID = re.compile(r"^c_[0-9a-f]{10}$")
RE_MES = re.compile(r"^\d{4}-\d{2}$")
RE_ID_ABONO = re.compile(r"^a_[0-9a-f]{10}$")
MAX_MESES = 72
CENTAVO = 0.005     # tolerancia al comparar pesos con decimales

_CANDADO = threading.RLock()


class RegistroDanado(Exception):
    """compras.json existe pero no se puede leer: no se pisa, se avisa."""


# ----------------------------------------------------------
#  RUTAS (se calculan al usarse, así las pruebas cambian HOME)
# ----------------------------------------------------------
def directorio() -> Path:
    return Path.home() / ".catalogo3d" / "finanzas"


def ruta_registro() -> Path:
    return directorio() / "compras.json"


def carpeta_comprobantes() -> Path:
    return directorio() / "comprobantes"


def _asegurar_dir(ruta: Path):
    ruta.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(ruta, 0o700)


def _escribir_atomico(ruta: Path, datos: bytes):
    """Escribe en un .tmp con permisos 600 y lo pone en su lugar de un golpe:
    si se va la luz a la mitad, queda el archivo viejo entero."""
    _asegurar_dir(ruta.parent)
    tmp = ruta.with_name(ruta.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, ruta)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


# ----------------------------------------------------------
#  REGISTRO
# ----------------------------------------------------------
VERSION = 2


def _vacio() -> dict:
    return {"version": VERSION, "pendiente": False, "compras": [], "abonos": []}


def _normalizar(datos: dict) -> dict:
    """Un registro versión 1 (sin deuda) se lee como versión 2: todas sus
    compras pagadas y sin abonos."""
    for c in datos["compras"]:
        if isinstance(c, dict):
            c["credito"] = bool(c.get("credito"))
            c.setdefault("meses", None)
            c.setdefault("prioridad", None)
    if not isinstance(datos.get("abonos"), list):
        datos["abonos"] = []
    datos["version"] = VERSION
    return datos


def cargar() -> dict:
    """{"version", "pendiente", "compras": [...]}. Si todavía no hay registro,
    uno vacío. Si el archivo está dañado, RegistroDanado (no se pisa)."""
    ruta = ruta_registro()
    with _CANDADO:
        if not ruta.exists():
            return _vacio()
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise RegistroDanado("No pude leer %s: %s" % (ruta, e))
        if not isinstance(datos, dict) or not isinstance(datos.get("compras"), list):
            raise RegistroDanado("%s no tiene el formato esperado" % ruta)
        datos["pendiente"] = bool(datos.get("pendiente"))
        return _normalizar(datos)


def _guardar(datos: dict):
    datos["compras"].sort(key=lambda c: (c.get("fecha", ""), c.get("creada") or ""))
    datos["abonos"].sort(key=lambda a: (a.get("fecha", ""), a.get("creado") or ""))
    texto = json.dumps(datos, ensure_ascii=False, indent=2) + "\n"
    _escribir_atomico(ruta_registro(), texto.encode("utf-8"))


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _llano(t) -> str:
    """Sin acentos ni mayúsculas, para reconocer «mercadolibre» o «paqueteria»."""
    t = unicodedata.normalize("NFD", str(t or ""))
    return "".join(ch for ch in t if unicodedata.category(ch) != "Mn").strip().lower()


def _de_la_lista(valor, lista):
    """El elemento de la lista que coincide sin acentos ni mayúsculas, o None."""
    v = _llano(valor)
    for x in lista:
        if _llano(x) == v:
            return x
    return None


def _numero(valor):
    """Número a partir de 1249, "1249.50", "$1,249.50". None si no es número."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        n = float(valor)
    else:
        txt = str(valor or "").strip().replace("$", "").replace(",", "").replace(" ", "")
        if not txt:
            return None
        try:
            n = float(txt)
        except ValueError:
            return None
    return n if math.isfinite(n) else None


def _vacio_txt(valor) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def validar(c):
    """(compra limpia, {}) o (None, {campo: motivo}).

    Obligatorios: fecha, concepto y monto (> 0). Proveedor y categoría, de
    sus listas (vacíos = «Otro»). Cantidad opcional y > 0. Si es filamento y
    no dice unidad, va en kg. `credito` = quedó pendiente de pago; `meses`
    solo si es a crédito (2 a 72)."""
    if not isinstance(c, dict):
        return None, {"compra": "Compra no válida"}
    errores = {}

    # fecha
    fecha = str(c.get("fecha") or "").strip()
    if not fecha:
        errores["fecha"] = "Falta la fecha"
    else:
        try:
            fecha = date.fromisoformat(fecha).isoformat()
        except ValueError:
            errores["fecha"] = "Fecha no válida (año-mes-día)"

    # concepto
    concepto = str(c.get("concepto") or "").strip()
    if not concepto:
        errores["concepto"] = "Falta el concepto"
    elif len(concepto) > 200:
        errores["concepto"] = "El concepto es muy largo (máximo 200 letras)"

    # monto
    monto = None
    if _vacio_txt(c.get("monto")):
        errores["monto"] = "Falta el monto"
    else:
        monto = _numero(c.get("monto"))
        if monto is None:
            errores["monto"] = "El monto debe ser un número"
        elif monto <= 0:
            errores["monto"] = "El monto debe ser mayor a cero"
        else:
            monto = round(monto, 2)

    # proveedor y categoría
    proveedor = "Otro" if _vacio_txt(c.get("proveedor")) else _de_la_lista(c.get("proveedor"), PROVEEDORES)
    if proveedor is None:
        errores["proveedor"] = "Elige un proveedor de la lista"
    categoria = "Otro" if _vacio_txt(c.get("categoria")) else _de_la_lista(c.get("categoria"), CATEGORIAS)
    if categoria is None:
        errores["categoria"] = "Elige una categoría de la lista"

    # cantidad y unidad (opcionales)
    cantidad = None
    if not _vacio_txt(c.get("cantidad")):
        cantidad = _numero(c.get("cantidad"))
        if cantidad is None or cantidad <= 0:
            errores["cantidad"] = "La cantidad debe ser un número mayor a cero"
            cantidad = None
        else:
            cantidad = round(cantidad, 3)
    unidad = None
    if not _vacio_txt(c.get("unidad")):
        unidad = _de_la_lista(c.get("unidad"), UNIDADES)
        if unidad is None:
            errores["unidad"] = "Elige kg, pieza o paquete"
    if unidad is None and categoria == "Filamento" and "unidad" not in errores:
        unidad = "kg"

    factura = c.get("factura")
    if isinstance(factura, str):
        factura = _llano(factura) in ("si", "true", "1", "x")
    else:
        factura = bool(factura)

    nota = str(c.get("nota") or "").strip()
    if len(nota) > 500:
        errores["nota"] = "La nota es muy larga (máximo 500 letras)"

    ident = c.get("id") or None
    if ident is not None and not (isinstance(ident, str) and RE_ID.match(ident)):
        errores["id"] = "Identificador no válido"

    credito = c.get("credito")
    if isinstance(credito, str):
        credito = _llano(credito) in ("si", "true", "1", "pendiente", "credito")
    else:
        credito = bool(credito)
    meses = None
    if credito and not _vacio_txt(c.get("meses")):
        n = _numero(c.get("meses"))
        if n is None or not n.is_integer() or not 2 <= n <= MAX_MESES:
            errores["meses"] = "Los meses van de 2 a %d" % MAX_MESES
        else:
            meses = int(n)

    if errores:
        return None, errores
    return {
        "id": ident,
        "fecha": fecha,
        "proveedor": proveedor,
        "categoria": categoria,
        "concepto": concepto,
        "cantidad": cantidad,
        "unidad": unidad,
        "monto": monto,
        "factura": factura,
        "nota": nota,
        "credito": credito,
        "meses": meses,
    }, {}


def _nuevo_id(existentes) -> str:
    while True:
        ident = "c_" + secrets.token_hex(5)
        if ident not in existentes:
            return ident


def guardar_compra(c):
    """Alta (sin id) o edición (con id). Devuelve (ok, compra, errores).

    La edición conserva id, `creada` y el comprobante; marca `editada`.
    Cualquier cambio deja el registro «pendiente» de mandar a Sheets."""
    limpia, errores = validar(c)
    if errores:
        return False, None, errores
    with _CANDADO:
        datos = cargar()
        compras = datos["compras"]
        if limpia["id"]:
            k = next((i for i, x in enumerate(compras) if x.get("id") == limpia["id"]), None)
            if k is None:
                return False, None, {"id": "Esa compra ya no existe"}
            vieja = compras[k]
            abonado = _abonado_por_compra(datos).get(limpia["id"], 0.0)
            if abonado > CENTAVO and not limpia["credito"]:
                return False, None, {"credito": "Ya abonaste %s a esta compra; borra sus "
                                                "abonos para marcarla pagada" % _pesos(abonado)}
            if abonado > limpia["monto"] + CENTAVO:
                return False, None, {"monto": "Ya abonaste %s a esta compra" % _pesos(abonado)}
            limpia["prioridad"] = vieja.get("prioridad") if limpia["credito"] else None
            limpia["creada"] = vieja.get("creada")
            limpia["comprobante"] = vieja.get("comprobante")
            limpia["editada"] = _ahora()
            compras[k] = limpia
        else:
            limpia["id"] = _nuevo_id({x.get("id") for x in compras})
            limpia["prioridad"] = None
            limpia["comprobante"] = None
            limpia["creada"] = _ahora()
            limpia["editada"] = None
            compras.append(limpia)
        datos["pendiente"] = True
        _guardar(datos)
        return True, limpia, {}


def borrar_compra(ident) -> bool:
    """Borra la compra, su comprobante y lo que se le abonó (las partes de
    esa compra salen de sus abonos; un abono que se queda vacío se borra).
    False si no existía."""
    with _CANDADO:
        datos = cargar()
        compra = next((x for x in datos["compras"] if x.get("id") == ident), None)
        if compra is None:
            return False
        datos["compras"].remove(compra)
        for a in datos["abonos"]:
            a["partes"] = [p for p in a.get("partes") or [] if p.get("compra") != ident]
        datos["abonos"] = [a for a in datos["abonos"] if a["partes"]]
        datos["pendiente"] = True
        _guardar(datos)
        _borrar_archivo_comprobante(compra.get("comprobante"))
        return True


# ----------------------------------------------------------
#  DEUDA: compras a crédito y abonos
# ----------------------------------------------------------
def _pesos(n) -> str:
    n = round(float(n), 2)
    return ("$%s" % format(n, ",.2f")).replace(".00", "")


def _abonado_por_compra(datos) -> dict:
    total = {}
    for a in datos.get("abonos") or []:
        for p in a.get("partes") or []:
            total[p.get("compra")] = total.get(p.get("compra"), 0.0) + float(p.get("monto") or 0)
    return total


def saldos(datos) -> dict:
    """{id: {"abonado", "saldo", "pagada_el"}} de cada compra.

    Pagada (no a crédito): saldo 0 y pagada el día de la compra. A crédito:
    saldo = monto − lo abonado; «pagada_el» es la fecha del abono que la dejó
    en cero, o None si todavía debe."""
    por_compra = {c["id"]: c for c in datos["compras"] if isinstance(c, dict) and c.get("id")}
    acumulado, pagada_el = {}, {}
    for a in sorted(datos.get("abonos") or [], key=lambda a: (a.get("fecha", ""), a.get("creado") or "")):
        for p in a.get("partes") or []:
            c = por_compra.get(p.get("compra"))
            if c is None:
                continue
            acumulado[c["id"]] = acumulado.get(c["id"], 0.0) + float(p.get("monto") or 0)
            if c["id"] not in pagada_el and acumulado[c["id"]] >= float(c["monto"]) - CENTAVO:
                pagada_el[c["id"]] = a.get("fecha")
    r = {}
    for ident, c in por_compra.items():
        if not c.get("credito"):
            r[ident] = {"abonado": 0.0, "saldo": 0.0, "pagada_el": c.get("fecha")}
            continue
        abonado = round(acumulado.get(ident, 0.0), 2)
        saldo = round(max(float(c["monto"]) - abonado, 0.0), 2)
        r[ident] = {"abonado": abonado, "saldo": saldo,
                    "pagada_el": pagada_el.get(ident) if saldo <= CENTAVO else None}
    return r


def fila_de_pago(datos, s=None) -> list:
    """Las compras a crédito que todavía deben y no van a meses, en el orden
    en que se les abona: primero las marcadas «pagar primero», luego la que
    ya tiene abonos (la que se está terminando), luego de la más vieja a la
    más nueva."""
    s = s if s is not None else saldos(datos)
    fila = [c for c in datos["compras"]
            if c.get("credito") and not c.get("meses") and s[c["id"]]["saldo"] > CENTAVO]

    def orden(c):
        if c.get("prioridad") is not None:
            grupo, prio = 0, float(c["prioridad"])
        else:
            grupo, prio = (1 if s[c["id"]]["abonado"] > CENTAVO else 2), 0.0
        return (grupo, prio, c.get("fecha", ""), c.get("creada") or "")
    return sorted(fila, key=orden)


def repartir(datos, monto, s=None):
    """Reparte `monto` en la fila de pago sin guardar nada.

    (partes, sobrante). Cada parte: compra, concepto, fecha, monto, saldo
    antes, si la termina y si la empieza."""
    s = s if s is not None else saldos(datos)
    resto = round(float(monto), 2)
    partes = []
    for c in fila_de_pago(datos, s):
        if resto <= CENTAVO:
            break
        saldo = s[c["id"]]["saldo"]
        parte = round(min(resto, saldo), 2)
        partes.append({"compra": c["id"], "concepto": c.get("concepto"), "fecha": c.get("fecha"),
                       "monto": parte, "saldo_antes": saldo,
                       "termina": parte >= saldo - CENTAVO,
                       "empieza": s[c["id"]]["abonado"] <= CENTAVO})
        resto = round(resto - parte, 2)
    return partes, max(resto, 0.0)


def _nuevo_id_abono(existentes) -> str:
    while True:
        ident = "a_" + secrets.token_hex(5)
        if ident not in existentes:
            return ident


def abonar(fecha=None, monto=None, nota="", compra=None, vista_previa=False) -> dict:
    """Un abono del día (se reparte en cascada) o, con `compra`, un abono
    directo a esa compra. {ok, partes, sobrante, abono, errores}.

    Con `vista_previa` solo dice cómo se repartiría. Lo que sobra después de
    pagar toda la fila no se guarda: se avisa."""
    errores = {}
    fecha = str(fecha or "").strip() or date.today().isoformat()
    try:
        fecha = date.fromisoformat(fecha).isoformat()
    except ValueError:
        errores["fecha"] = "Fecha no válida (año-mes-día)"
    cantidad = None
    if _vacio_txt(monto):
        errores["monto"] = "Falta el monto"
    else:
        cantidad = _numero(monto)
        if cantidad is None:
            errores["monto"] = "El monto debe ser un número"
        elif cantidad <= 0:
            errores["monto"] = "El monto debe ser mayor a cero"
        else:
            cantidad = round(cantidad, 2)
    nota = str(nota or "").strip()
    if len(nota) > 200:
        errores["nota"] = "La nota es muy larga (máximo 200 letras)"
    if errores:
        return {"ok": False, "errores": errores}

    with _CANDADO:
        datos = cargar()
        s = saldos(datos)
        if compra:
            c = next((x for x in datos["compras"] if x.get("id") == compra), None)
            if c is None:
                return {"ok": False, "errores": {"compra": "Esa compra ya no existe"}}
            saldo = s[c["id"]]["saldo"]
            if not c.get("credito") or saldo <= CENTAVO:
                return {"ok": False, "errores": {"compra": "Esa compra ya está pagada"}}
            if cantidad > saldo + CENTAVO:
                return {"ok": False, "errores": {"monto": "Solo faltan %s para terminarla" % _pesos(saldo)}}
            partes = [{"compra": c["id"], "concepto": c.get("concepto"), "fecha": c.get("fecha"),
                       "monto": cantidad, "saldo_antes": saldo,
                       "termina": cantidad >= saldo - CENTAVO,
                       "empieza": s[c["id"]]["abonado"] <= CENTAVO}]
            sobrante = 0.0
        else:
            partes, sobrante = repartir(datos, cantidad, s)
            if not partes:
                return {"ok": False, "errores": {"monto": "No hay compras pendientes en la fila"}}
        if vista_previa:
            return {"ok": True, "partes": partes, "sobrante": sobrante, "abono": None, "errores": {}}
        abono = {
            "id": _nuevo_id_abono({a.get("id") for a in datos["abonos"]}),
            "fecha": fecha,
            "nota": nota,
            "partes": [{"compra": p["compra"], "monto": p["monto"]} for p in partes],
            "creado": _ahora(),
        }
        datos["abonos"].append(abono)
        datos["pendiente"] = True
        _guardar(datos)
        return {"ok": True, "partes": partes, "sobrante": sobrante, "abono": abono, "errores": {}}


def borrar_abono(ident) -> bool:
    """Borra un abono entero (todas sus partes). Lo que había terminado
    regresa a pendiente solo, porque el saldo sale de los abonos."""
    with _CANDADO:
        datos = cargar()
        a = next((x for x in datos["abonos"] if x.get("id") == ident), None)
        if a is None:
            return False
        datos["abonos"].remove(a)
        datos["pendiente"] = True
        _guardar(datos)
        return True


def pagar_primero(ident) -> bool:
    """Pone la compra al frente de la fila de pago. False si no está en la
    fila (pagada, a meses o inexistente)."""
    with _CANDADO:
        datos = cargar()
        fila = fila_de_pago(datos)
        if not any(c["id"] == ident for c in fila):
            return False
        prios = [float(c["prioridad"]) for c in datos["compras"] if c.get("prioridad") is not None]
        for c in datos["compras"]:
            if c.get("id") == ident:
                c["prioridad"] = (min(prios) if prios else 0) - 1
        datos["pendiente"] = True
        _guardar(datos)
        return True


def ordenar_fila(ids) -> bool:
    """Deja la fila de pago en el orden dado (la primera es la principal: ahí
    empieza el abono del día). Las de la fila que no vengan en `ids` quedan
    después, en su orden de antes. False si ninguna de `ids` está en la fila."""
    if not isinstance(ids, list):
        return False
    with _CANDADO:
        datos = cargar()
        fila = [c["id"] for c in fila_de_pago(datos)]
        orden = []
        for i in ids:
            if i in fila and i not in orden:
                orden.append(i)
        if not orden:
            return False
        final = orden + [i for i in fila if i not in orden]
        por_id = {c["id"]: c for c in datos["compras"]}
        for n, i in enumerate(final, 1):
            por_id[i]["prioridad"] = n
        datos["pendiente"] = True
        _guardar(datos)
        return True


def _meses_entre(desde: str, hasta: str) -> list:
    a, m = int(desde[:4]), int(desde[5:7])
    fin = (int(hasta[:4]), int(hasta[5:7]))
    r = []
    while (a, m) <= fin:
        r.append("%04d-%02d" % (a, m))
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return r


def deuda(datos, hoy=None) -> dict:
    """Todo lo que la pantalla necesita de la deuda.

    total, terminando (la primera de la fila), fila, a_meses (mensualidad,
    van y faltan), por_mes (entró, abonado y cierre, desde el primer mes con
    deuda hasta hoy) y abonos (del más nuevo al más viejo, con su reparto)."""
    s = saldos(datos)
    por_id = {c["id"]: c for c in datos["compras"]}
    credito = [c for c in datos["compras"] if c.get("credito")]

    def fila_de(c):
        return {"id": c["id"], "fecha": c.get("fecha"), "concepto": c.get("concepto"),
                "categoria": c.get("categoria"), "monto": c.get("monto"),
                "abonado": s[c["id"]]["abonado"], "saldo": s[c["id"]]["saldo"],
                "primero": c.get("prioridad") is not None}
    fila = [fila_de(c) for c in fila_de_pago(datos, s)]

    a_meses = []
    for c in credito:
        if not c.get("meses") or s[c["id"]]["saldo"] <= CENTAVO:
            continue
        mensualidad = round(float(c["monto"]) / c["meses"], 2)
        van = min(int(math.floor(s[c["id"]]["abonado"] / mensualidad + 0.001)), c["meses"])
        d = fila_de(c)
        d.update(meses=c["meses"], mensualidad=mensualidad, van=van, faltan=c["meses"] - van)
        a_meses.append(d)

    abonos = []
    for a in sorted(datos.get("abonos") or [], key=lambda a: (a.get("fecha", ""), a.get("creado") or ""),
                    reverse=True):
        partes = [{"compra": p.get("compra"), "monto": p.get("monto"),
                   "concepto": (por_id.get(p.get("compra")) or {}).get("concepto"),
                   "fecha": (por_id.get(p.get("compra")) or {}).get("fecha")}
                  for p in a.get("partes") or [] if p.get("compra") in por_id]
        abonos.append({"id": a.get("id"), "fecha": a.get("fecha"), "nota": a.get("nota", ""),
                       "monto": round(sum(float(p["monto"] or 0) for p in partes), 2),
                       "partes": partes})

    por_mes = []
    meses_con_algo = [c["fecha"][:7] for c in credito] + [a["fecha"][:7] for a in abonos if a["partes"]]
    if meses_con_algo:
        hoy = (hoy or date.today().isoformat())[:7]
        entro, abonado = {}, {}
        for c in credito:
            entro[c["fecha"][:7]] = entro.get(c["fecha"][:7], 0.0) + float(c["monto"])
        for a in abonos:
            abonado[a["fecha"][:7]] = abonado.get(a["fecha"][:7], 0.0) + a["monto"]
        cierre = 0.0
        for mes in _meses_entre(min(meses_con_algo), max(meses_con_algo + [hoy])):
            cierre += entro.get(mes, 0.0) - abonado.get(mes, 0.0)
            por_mes.append({"mes": mes, "entro": round(entro.get(mes, 0.0), 2),
                            "abonado": round(abonado.get(mes, 0.0), 2),
                            "cierre": round(cierre, 2)})

    return {
        "total": round(sum(s[c["id"]]["saldo"] for c in credito), 2),
        "terminando": fila[0] if fila else None,
        "fila": fila,
        "a_meses": a_meses,
        "por_mes": por_mes,
        "abonos": abonos,
    }


# ----------------------------------------------------------
#  COMPROBANTES
# ----------------------------------------------------------
def _borrar_archivo_comprobante(nombre):
    if not nombre:
        return
    ruta = carpeta_comprobantes() / Path(str(nombre)).name
    try:
        ruta.unlink()
    except OSError:
        pass


def guardar_comprobante(ident, nombre, b64):
    """Guarda la foto o PDF de una compra como <id>.<ext>. (ok, mensaje).

    Acepta el base64 pelón o con su prefijo «data:…;base64,». Si ya tenía
    otro comprobante, lo reemplaza."""
    ext = Path(str(nombre or "")).suffix.lower().lstrip(".")
    if ext not in TIPOS_COMPROBANTE:
        return False, MSG_COMPROBANTE
    texto = str(b64 or "")
    if texto.startswith("data:"):
        texto = texto.split(",", 1)[-1]
    # base64 de más de 10 MB ni se decodifica
    if len(texto) > (MAX_COMPROBANTE // 3 + 2) * 4 + 64:
        return False, MSG_COMPROBANTE
    try:
        contenido = base64.b64decode(texto, validate=True)
    except (binascii.Error, ValueError):
        return False, "El archivo llegó dañado; vuelve a adjuntarlo"
    if not contenido or len(contenido) > MAX_COMPROBANTE:
        return False, MSG_COMPROBANTE
    if ext == "jpeg":
        ext = "jpg"
    with _CANDADO:
        datos = cargar()
        compra = next((x for x in datos["compras"] if x.get("id") == ident), None)
        if compra is None:
            return False, "Esa compra ya no existe"
        final = "%s.%s" % (ident, ext)
        _escribir_atomico(carpeta_comprobantes() / final, contenido)
        anterior = compra.get("comprobante")
        if anterior and anterior != final:
            _borrar_archivo_comprobante(anterior)
        compra["comprobante"] = final
        _guardar(datos)
    return True, "Comprobante guardado"


def ruta_comprobante(ident):
    """(ruta, tipo) del comprobante de una compra del registro, o None.
    Solo se sirven ids que están en el registro, nunca rutas sueltas."""
    if not (isinstance(ident, str) and RE_ID.match(ident)):
        return None
    compra = next((x for x in cargar()["compras"] if x.get("id") == ident), None)
    if not compra or not compra.get("comprobante"):
        return None
    nombre = Path(compra["comprobante"]).name
    ext = Path(nombre).suffix.lower().lstrip(".")
    ruta = carpeta_comprobantes() / nombre
    if ext not in TIPOS_COMPROBANTE or not ruta.is_file():
        return None
    return ruta, TIPOS_COMPROBANTE[ext]


# ----------------------------------------------------------
#  RESUMEN Y CSV
# ----------------------------------------------------------
def resumen_mes(compras, mes):
    """Totales de un mes «AAAA-MM»: total, por categoría (en el orden de
    CATEGORIAS, solo las que tienen algo), kilos de filamento y su $/kg
    promedio (solo las compras de filamento en kg)."""
    del_mes = [c for c in compras if str(c.get("fecha", ""))[:7] == mes]
    por_categoria = {}
    for c in del_mes:
        por_categoria[c.get("categoria", "Otro")] = round(
            por_categoria.get(c.get("categoria", "Otro"), 0) + float(c.get("monto") or 0), 2)
    orden = {k: i for i, k in enumerate(CATEGORIAS)}
    por_categoria = dict(sorted(por_categoria.items(), key=lambda kv: orden.get(kv[0], 99)))
    fil = [c for c in del_mes if c.get("categoria") == "Filamento"
           and c.get("unidad") == "kg" and c.get("cantidad")]
    kg = round(sum(float(c["cantidad"]) for c in fil), 3)
    pagado_fil = sum(float(c.get("monto") or 0) for c in fil)
    return {
        "mes": mes,
        "n": len(del_mes),
        "total": round(sum(float(c.get("monto") or 0) for c in del_mes), 2),
        "por_categoria": por_categoria,
        "filamento_kg": kg,
        "precio_kg": round(pagado_fil / kg, 2) if kg else None,
    }


COLUMNAS_CSV = ["Fecha", "Proveedor", "Categoría", "Concepto", "Cantidad", "Unidad",
                "Monto", "Factura", "Nota", "Comprobante", "ID"]


def _celda(valor) -> str:
    """Texto seguro para Excel: una celda que empieza con = + - @ se tomaría
    como fórmula, así que se le antepone un apóstrofo."""
    t = "" if valor is None else str(valor)
    return "'" + t if t[:1] in ("=", "+", "-", "@") else t


def _num_csv(n) -> str:
    if n is None:
        return ""
    n = float(n)
    return str(int(n)) if n.is_integer() else ("%.3f" % n).rstrip("0").rstrip(".")


def a_csv(compras) -> str:
    """Las compras en CSV (UTF-8 con BOM para que Excel respete los acentos),
    ordenadas por fecha."""
    salida = io.StringIO()
    w = csv.writer(salida, lineterminator="\r\n")
    w.writerow(COLUMNAS_CSV)
    for c in sorted(compras, key=lambda x: (x.get("fecha", ""), x.get("creada") or "")):
        w.writerow([
            c.get("fecha", ""),
            _celda(c.get("proveedor")),
            _celda(c.get("categoria")),
            _celda(c.get("concepto")),
            _num_csv(c.get("cantidad")),
            c.get("unidad") or "",
            "%.2f" % float(c.get("monto") or 0),
            "Sí" if c.get("factura") else "No",
            _celda(c.get("nota")),
            "Sí" if c.get("comprobante") else "",
            c.get("id", ""),
        ])
    return "﻿" + salida.getvalue()


# ----------------------------------------------------------
#  GOOGLE SHEETS (por medio de un Apps Script en la hoja)
# ----------------------------------------------------------
ARCHIVO_SCRIPT = Path(__file__).resolve().parent / "finanzas_sheets.gs"
RE_URL_SCRIPT = re.compile(
    r"^https://script\.google\.com/(a/[A-Za-z0-9.\-]+/)?macros/s/[A-Za-z0-9_\-]+/exec$")
TIEMPO_ESPERA = 20
MSG_URL = ("Esa no es la URL de la aplicación web: empieza con "
           "https://script.google.com/ y termina en /exec")
VERSION_SCRIPT = 4                # la de finanzas_sheets.gs; si la hoja trae otra, no se escribe
MARCA_LEIDA = "(leída)"           # el script la pone en el id de las filas sin id que ya leyó
MSG_VIEJO = ("Tu script de la hoja es viejo: vuelve a copiarlo, pégalo encima del anterior "
             "y publica una versión nueva de la implementación")

_SYNC = threading.Lock()          # una sincronización a la vez
_abrir = urllib.request.urlopen   # las pruebas lo cambian por una hoja de mentiras


class ErrorSheets(Exception):
    def __init__(self, mensaje, sin_red=False, viejo=False):
        super().__init__(mensaje)
        self.sin_red = sin_red
        self.viejo = viejo


def ruta_conexion() -> Path:
    return directorio() / "sheets.json"


def _conexion_cruda() -> dict:
    try:
        d = json.loads(ruta_conexion().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _guardar_conexion_cruda(d: dict):
    _escribir_atomico(ruta_conexion(), (json.dumps(d, indent=2) + "\n").encode("utf-8"))


def leer_conexion():
    """{url, secreto} si la hoja ya está conectada; None si no."""
    d = _conexion_cruda()
    if d.get("url") and d.get("secreto"):
        return {"url": d["url"], "secreto": d["secreto"]}
    return None


def secreto() -> str:
    """La clave que viaja con cada pedido y va escrita en el script. Se
    genera la primera vez y se queda en sheets.json (600)."""
    with _CANDADO:
        d = _conexion_cruda()
        if not d.get("secreto"):
            d["secreto"] = secrets.token_urlsafe(24)
            _guardar_conexion_cruda(d)
        return d["secreto"]


def script_apps(clave=None) -> str:
    """finanzas_sheets.gs con la clave puesta, listo para pegar."""
    return ARCHIVO_SCRIPT.read_text(encoding="utf-8").replace("__SECRETO__", clave or secreto())


def _llamar(url, cuerpo):
    """POST al /exec del script. Google contesta con un 302 a
    script.googleusercontent.com; urllib lo sigue como GET sin cuerpo, que es
    lo que Google espera."""
    pedido = urllib.request.Request(
        url, data=json.dumps(cuerpo).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with _abrir(pedido, timeout=TIEMPO_ESPERA) as r:
            texto = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ErrorSheets("Google contestó con un error %s: revisa que el script esté "
                          "implementado como aplicación web" % e.code)
    except (urllib.error.URLError, OSError) as e:
        raise ErrorSheets("No hay conexión con Google Sheets; queda pendiente", sin_red=True)
    try:
        resp = json.loads(texto)
    except ValueError:
        raise ErrorSheets("La hoja no contestó como se esperaba: revisa que en la "
                          "implementación «Quién tiene acceso» diga «Cualquier usuario»")
    if not isinstance(resp, dict) or not resp.get("ok"):
        if isinstance(resp, dict) and resp.get("error") == "clave":
            raise ErrorSheets("La hoja rechazó la clave: vuelve a copiar el script")
        if isinstance(resp, dict) and resp.get("error") == "hoja":
            hay = [str(n) for n in resp.get("pestanas") or []][:12]
            raise ErrorSheets("No encontré la pestaña «%s» en tu hoja%s" % (
                cuerpo.get("hoja"), (". Tiene: " + ", ".join(hay)) if hay else ""))
        if isinstance(resp, dict) and resp.get("error") == "accion":
            # un script de antes no conoce las acciones nuevas
            raise ErrorSheets(MSG_VIEJO, viejo=True)
        raise ErrorSheets("La hoja no aceptó el pedido; vuelve a copiar el script")
    return resp


def _leer_hoja(url, clave) -> list:
    """Las filas de las pestañas de la galería. Un script sin versión (o más
    viejo) escribiría las columnas de antes y encima de pestañas ajenas: se
    rechaza antes de escribir nada."""
    resp = _llamar(url, {"secreto": clave, "accion": "leer"})
    version = resp.get("version")
    if not isinstance(version, int) or version < VERSION_SCRIPT:
        raise ErrorSheets(MSG_VIEJO, viejo=True)
    filas = resp.get("filas")
    return filas if isinstance(filas, list) else []


RE_FECHA_DMA = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})$")


def _fecha_hoja(v) -> str:
    """«2026-12-04» tal cual; «4/12/2026» (como se escribe en México) a ISO."""
    t = str(v or "").strip()
    m = RE_FECHA_DMA.match(t)
    if m:
        d, mes, a = (int(x) for x in m.groups())
        a = a + 2000 if a < 100 else a
        try:
            return date(a, mes, d).isoformat()
        except ValueError:
            return t
    return t[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", t) else t


ESTADOS_PENDIENTE = ("pendiente", "pendiente de pago", "si", "debo", "credito", "a credito")
ESTADOS_PAGADA = ("", "pagada", "pagado", "no")


def _desde_hoja(f):
    """Una fila escrita en la hoja → (compra limpia, abonado, "") o
    (None, 0, motivo).

    Se es generoso con lo que no rompe la cuenta: un proveedor, categoría o
    unidad que no está en la lista pasa a «Otro»/vacío y lo escrito se queda
    en la nota. Sin fecha, concepto o monto válidos no entra. Con lo que toca
    la deuda no se adivina: un estado que no es Pagada ni Pendiente, o un
    abonado que no es número o pasa del monto, se queda por revisar."""
    notas = []
    estado = _llano(f.get("estado"))
    if estado in ESTADOS_PENDIENTE:
        credito = True
    elif estado in ESTADOS_PAGADA:
        credito = False
    else:
        return None, 0.0, "Estado: escribe Pagada o Pendiente"
    abonado = 0.0
    if credito and not _vacio_txt(f.get("abonado")):
        n = _numero(f.get("abonado"))
        if n is None or n < 0:
            return None, 0.0, "Lo abonado debe ser un número"
        abonado = round(n, 2)
    c = {
        "fecha": _fecha_hoja(f.get("fecha")),
        "concepto": f.get("concepto"),
        "monto": f.get("monto"),
        "factura": f.get("factura"),
        "credito": credito,
        "meses": f.get("meses") if credito else None,
    }
    for campo, lista, nombre in (("proveedor", PROVEEDORES, "Proveedor"),
                                 ("categoria", CATEGORIAS, "Categoría")):
        v = f.get(campo)
        if _vacio_txt(v):
            c[campo] = None
        elif _de_la_lista(v, lista):
            c[campo] = v
        else:
            c[campo] = "Otro"
            notas.append("%s: %s" % (nombre, str(v).strip()))
    c["unidad"] = None
    if not _vacio_txt(f.get("unidad")):
        if _de_la_lista(f.get("unidad"), UNIDADES):
            c["unidad"] = f.get("unidad")
        else:
            notas.append("Unidad: %s" % str(f.get("unidad")).strip())
    c["cantidad"] = None
    if not _vacio_txt(f.get("cantidad")):
        n = _numero(f.get("cantidad"))
        if n is not None and n > 0:
            c["cantidad"] = n
        else:
            notas.append("Cantidad: %s" % str(f.get("cantidad")).strip())
    nota = str(f.get("nota") or "").strip()
    c["nota"] = " · ".join(notas + ([nota] if nota else []))[:500]
    limpia, errores = validar(c)
    if errores:
        return None, 0.0, "; ".join(errores.values())
    if abonado > limpia["monto"] + CENTAVO:
        return None, 0.0, "Lo abonado (%s) pasa del monto" % _pesos(abonado)
    limpia["prioridad"] = None
    return limpia, abonado, ""


def _clave(c):
    """Lo que hace que una fila de la hoja sea «la misma» que una compra."""
    return (c.get("fecha"), _llano(c.get("concepto")), round(float(c.get("monto") or 0), 2))


def _firma(datos) -> str:
    """Huella de lo que se manda a la hoja: compras y abonos."""
    return json.dumps([datos["compras"], datos["abonos"]], sort_keys=True, ensure_ascii=False)


CAMPOS_HOJA = ("id", "fecha", "proveedor", "categoria", "concepto", "cantidad",
               "unidad", "monto", "factura", "nota", "meses")
CAMPOS_POR_REVISAR = ("fecha", "proveedor", "categoria", "concepto", "cantidad", "unidad",
                      "monto", "factura", "estado", "abonado", "meses", "nota")
MESES_CORTOS = ("ene", "feb", "mar", "abr", "may", "jun",
                "jul", "ago", "sep", "oct", "nov", "dic")


def _fecha_corta(iso) -> str:
    """«2026-11-29» → «29 nov»."""
    try:
        d = date.fromisoformat(str(iso))
    except ValueError:
        return str(iso or "")
    return "%d %s" % (d.day, MESES_CORTOS[d.month - 1])


def compras_para_hoja(datos) -> list:
    """Cada compra como fila de la pestaña de año, con su estado y saldo."""
    s = saldos(datos)
    filas = []
    for c in datos["compras"]:
        f = {k: c.get(k) for k in CAMPOS_HOJA}
        if c.get("credito"):
            debe = s[c["id"]]["saldo"] > CENTAVO
            f.update(estado="Pendiente" if debe else "Pagada",
                     abonado=s[c["id"]]["abonado"], saldo=s[c["id"]]["saldo"])
        else:
            f.update(estado="Pagada", abonado=None, saldo=0, meses=None)
        filas.append(f)
    return filas


def deuda_para_hoja(datos, hoy=None) -> dict:
    """La pestaña «Deuda» ya calculada, en bloques que el script solo
    escribe: {nota, bloques: [{titulo, columnas, filas, dinero, fechas,
    texto, vacio}]}. Las columnas se cuentan desde 0."""
    d = deuda(datos, hoy)
    t = d["terminando"]
    bloques = [{
        "titulo": "Lo que debes",
        "columnas": [],
        "filas": [["Total", d["total"]],
                  ["Terminando de pagar",
                   "%s · %s" % (t["concepto"], _fecha_corta(t["fecha"])) if t else "Nada"],
                  ["Le falta", t["saldo"] if t else 0]],
        "dinero": [1],
    }, {
        "titulo": "Fila de pago (el abono del día se reparte en este orden)",
        "columnas": ["#", "Fecha", "Concepto", "Monto", "Abonado", "Saldo"],
        "filas": [[i + 1, c["fecha"], c["concepto"], c["monto"], c["abonado"], c["saldo"]]
                  for i, c in enumerate(d["fila"])],
        "dinero": [3, 4, 5], "fechas": [1], "texto": [2],
        "vacio": "No hay compras pendientes en la fila.",
    }, {
        "titulo": "A meses",
        "columnas": ["Fecha", "Concepto", "Monto", "Meses", "Mensualidad", "Van", "Faltan", "Saldo"],
        "filas": [[c["fecha"], c["concepto"], c["monto"], c["meses"], c["mensualidad"],
                   c["van"], c["faltan"], c["saldo"]] for c in d["a_meses"]],
        "dinero": [2, 4, 7], "fechas": [0], "texto": [1],
        "vacio": "No hay compras a meses.",
    }, {
        "titulo": "Abonos del día",
        "columnas": ["Fecha", "Monto", "Nota", "Cómo se repartió"],
        "filas": [[a["fecha"], a["monto"], a["nota"],
                   " · ".join("%s %s %s" % (p["concepto"], _fecha_corta(p["fecha"]), _pesos(p["monto"]))
                              for p in a["partes"])]
                  for a in d["abonos"]],
        "dinero": [1], "fechas": [0], "texto": [2, 3],
        "vacio": "Todavía no hay abonos.",
    }, {
        "titulo": "Cierre por mes",
        "columnas": ["Mes", "Entró a la deuda", "Abonado", "Saldo al cierre"],
        "filas": [[m["mes"], m["entro"], m["abonado"], m["cierre"]] for m in d["por_mes"]],
        "dinero": [1, 2, 3], "texto": [0],
        "vacio": "Sin deuda todavía.",
    }]
    return {"nota": "Lo que debes, según la galería de Savia Raíz. Se reescribe en cada "
                    "sincronización; los abonos se anotan en la galería.",
            "bloques": bloques}


def _celda_json(v):
    return v if isinstance(v, (str, int, float, bool)) or v is None else str(v)


def _fallo(e: ErrorSheets, **extra) -> dict:
    r = {"ok": False, "conectado": True, "sin_red": e.sin_red, "viejo": e.viejo,
         "mensaje": str(e)}
    r.update(extra)
    return r


def escribir_en_hoja(accion, datos) -> dict:
    """Una acción de escritura propia (semanas, facturas) en la hoja ya
    conectada. Sin hoja, {ok: False, sin_hoja: True}; nunca lanza."""
    con = leer_conexion()
    if not con:
        return {"ok": False, "sin_hoja": True, "mensaje": "No hay hoja conectada"}
    cuerpo = {"secreto": con["secreto"], "accion": accion}
    cuerpo.update(datos or {})
    try:
        resp = _llamar(con["url"], cuerpo)
        version = resp.get("version")
        if not isinstance(version, int) or version < VERSION_SCRIPT:
            raise ErrorSheets(MSG_VIEJO, viejo=True)
    except ErrorSheets as e:
        return _fallo(e)
    return {"ok": True}


def sincronizar() -> dict:
    """Lee la hoja, mete al registro las filas nuevas sin id, y reescribe la
    hoja completa con el registro. {ok, mensaje, entraron, saltadas,
    por_revisar}. Si algo falla, el registro queda «pendiente» y no se pierde
    nada: la próxima vez se vuelve a intentar."""
    con = leer_conexion()
    if not con:
        return {"ok": False, "conectado": False, "mensaje": "Conecta Google Sheets para sincronizar"}
    with _SYNC:
        try:
            filas = _leer_hoja(con["url"], con["secreto"])
        except ErrorSheets as e:
            return _fallo(e)

        entraron = saltadas = 0
        por_revisar = []
        with _CANDADO:
            datos = cargar()
            vistas = {_clave(c) for c in datos["compras"]}
            ids = {c.get("id") for c in datos["compras"]}
            ids_abono = {a.get("id") for a in datos["abonos"]}
            for f in filas:
                # las filas con id son de la galería: lo que se les cambie en
                # la hoja se pisa, porque la galería manda
                ident = str(f.get("id") or "").strip() if isinstance(f, dict) else ""
                if not isinstance(f, dict) or (ident and ident != MARCA_LEIDA):
                    continue
                limpia, abonado, motivo = _desde_hoja(f)
                if limpia is None:
                    por_revisar.append({k: _celda_json(f.get(k)) for k in CAMPOS_POR_REVISAR})
                    por_revisar[-1]["motivo"] = motivo
                    continue
                if _clave(limpia) in vistas:
                    saltadas += 1
                    continue
                vistas.add(_clave(limpia))
                limpia["id"] = _nuevo_id(ids)
                ids.add(limpia["id"])
                limpia.update(comprobante=None, creada=_ahora(), editada=None)
                datos["compras"].append(limpia)
                # lo que ya llevaba abonado entra como un abono directo en su fecha
                if abonado > CENTAVO:
                    abono = {"id": _nuevo_id_abono(ids_abono), "fecha": limpia["fecha"],
                             "nota": "desde la hoja", "creado": _ahora(),
                             "partes": [{"compra": limpia["id"], "monto": abonado}]}
                    ids_abono.add(abono["id"])
                    datos["abonos"].append(abono)
                entraron += 1
            if entraron:
                datos["pendiente"] = True
                _guardar(datos)
                datos = cargar()
            compras = compras_para_hoja(datos)
            hoja_deuda = deuda_para_hoja(datos)
            firma = _firma(datos)
            momento = _ahora()

        try:
            _llamar(con["url"], {
                "secreto": con["secreto"], "accion": "reemplazar",
                "compras": compras,
                "categorias": CATEGORIAS,
                "por_revisar": por_revisar,
                "deuda": hoja_deuda,
            })
        except ErrorSheets as e:
            return _fallo(e, entraron=entraron, saltadas=saltadas, por_revisar=len(por_revisar))

        with _CANDADO:
            datos = cargar()
            # si alguien guardó mientras tanto, eso todavía no llegó a la hoja
            if _firma(datos) == firma:
                datos["pendiente"] = False
            datos["ultima_sync"] = momento
            _guardar(datos)

    partes = ["Sincronizado con Google Sheets"]
    if entraron:
        partes.append("%d %s de la hoja" % (entraron, "entró" if entraron == 1 else "entraron"))
    if saltadas:
        partes.append("%d ya %s" % (saltadas, "estaba" if saltadas == 1 else "estaban"))
    if por_revisar:
        partes.append("%d por revisar en la hoja" % len(por_revisar))
    return {"ok": True, "conectado": True, "pendiente": datos["pendiente"],
            "entraron": entraron, "saltadas": saltadas, "por_revisar": len(por_revisar),
            "mensaje": " · ".join(partes)}


def guardar_conexion(url) -> dict:
    """Prueba la URL del script con un «leer» y, si contesta con la clave
    correcta, la guarda y manda todas las compras a la hoja."""
    url = str(url or "").strip()
    if not RE_URL_SCRIPT.match(url):
        return {"ok": False, "conectado": bool(leer_conexion()), "mensaje": MSG_URL}
    clave = secreto()
    try:
        _leer_hoja(url, clave)
    except ErrorSheets as e:
        return {"ok": False, "conectado": bool(leer_conexion()), "viejo": e.viejo,
                "mensaje": str(e)}
    with _CANDADO:
        d = _conexion_cruda()
        d.update(url=url, secreto=clave)
        _guardar_conexion_cruda(d)
    r = sincronizar()
    n = len(cargar()["compras"])
    if r["ok"]:
        r["mensaje"] = "Conectado. Se mandaron tus %d %s a la hoja." % (n, "compra" if n == 1 else "compras")
        if r.get("entraron"):
            r["mensaje"] += " Entraron %d que ya estaban en la hoja." % r["entraron"]
    else:
        r["ok"] = True   # la conexión sí quedó; lo que falló se reintenta
        r["mensaje"] = "Conectado, pero no se pudo mandar todo todavía: " + r["mensaje"]
    r["conectado"] = True
    return r


# ----------------------------------------------------------
#  HISTORIAL: traer lo que ya está anotado en «Salvia gastos»
# ----------------------------------------------------------
HOJA_HISTORIAL = "Salvia gastos"
MESES_LARGOS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
                "agosto", "septiembre", "octubre", "noviembre", "diciembre")
_MES_ABREV = {m[:3]: i + 1 for i, m in enumerate(MESES_LARGOS)}
_MES_ABREV.update({"set": 9, "jan": 1, "apr": 4, "aug": 8, "dec": 12})
RE_FECHA_ABREV = re.compile(r"^(\d{1,2})[/\- ]([a-z]{3,})\.?[/\- ](\d{2}|\d{4})$")

# Categoría que se propone por palabras del concepto; el usuario la puede
# cambiar en la vista previa. El orden importa: la primera que aparezca gana.
# Cada palabra es el principio de una (caja → cajas); «\b» al final la pide
# completa («pla» no es «plástico»).
PALABRAS_CATEGORIA = (
    ("Filamento", ("filamento", r"pla\b", r"petg\b")),
    ("Equipo", ("impresora", "secador")),
    ("Paquetería", ("caja", "bolsa", "burbuja", "paquete", "plastico", "guia")),
    ("Insumos", ("tierra", "tiera", "humus", "arena", "tarro", "semilla", "obsequio", "regalo",
                 "papel", "opalina", "etiqueta", "sticker", "hilo", "vaso", "joyero", "cinta",
                 "textil")),
    ("Servicios", ("luz", "internet")),
    ("Impuestos", ("impuesto",)),
    ("Herramienta y refacciones", ("repuesto", "refaccion", "boquilla", "herramienta")),
)


def _monto_hoja(v):
    """Pesos como vengan de la hoja: número, «$1,234.50» o «$1.234,50»
    (la hoja puede estar en formato de España). None si no es número."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    t = str(v or "").strip().replace("$", "").replace(" ", "").replace("\u00a0", "")
    if not t:
        return None
    negativo = t.startswith("-")
    t = t.lstrip("-")
    if "," in t and "." in t:
        decimal = "," if t.rfind(",") > t.rfind(".") else "."
        miles = "." if decimal == "," else ","
        t = t.replace(miles, "").replace(decimal, ".")
    elif "," in t:
        t = t.replace(",", ".") if re.search(r",\d{1,2}$", t) else t.replace(",", "")
    elif re.match(r"^\d{1,3}(\.\d{3})+$", t):
        t = t.replace(".", "")
    try:
        n = float(t)
    except ValueError:
        return None
    return -n if negativo else n


def _fecha_historial(v):
    """«2026-06-05», «05/jun/2026» o «5/6/2026» → ISO; None si no se entiende."""
    t = _llano(v)
    if not t:
        return None
    if re.match(r"^\d{4}-\d{2}-\d{2}", t):
        try:
            return date.fromisoformat(t[:10]).isoformat()
        except ValueError:
            return None
    m = RE_FECHA_ABREV.match(t)
    if m:
        d, mes, a = int(m.group(1)), _MES_ABREV.get(m.group(2)[:3]), int(m.group(3))
        a = a + 2000 if a < 100 else a
        try:
            return date(a, mes, d).isoformat() if mes else None
        except ValueError:
            return None
    iso = _fecha_hoja(t)
    try:
        return date.fromisoformat(iso).isoformat()
    except ValueError:
        return None


def _categoria_propuesta(concepto) -> str:
    t = _llano(concepto)
    for categoria, palabras in PALABRAS_CATEGORIA:
        if any(re.search(r"\b" + p, t) for p in palabras):
            return categoria
    return "Otro"


def _es_texto(v) -> bool:
    return isinstance(v, str) and bool(v.strip()) and _monto_hoja(v) is None


def leer_historial(valores, existentes=(), hoy=None) -> dict:
    """Lee los valores de «Salvia gastos» (una lista de filas) y propone las
    compras, sin guardar nada.

    La hoja va en bloques: una fila de encabezado con «Compra», «Precio»,
    «Fecha», «Pendiente de pago», «Abono de dinero» y «Saldo pendiente», y
    debajo las compras del bloque. Se saltan las filas sin texto en «Compra»
    (subtotales y vacías). El mes de un bloque sale de sus fechas, no del
    título; una compra sin fecha toma el día 1 de ese mes. «Si» = a crédito,
    con lo abonado como abono; lo demás, pagada.

    `existentes` son las compras del registro, para marcar las que ya están.
    Devuelve compras, meses, totales, la deuda que resultaría y el cuadre
    contra «Total Deuda General»."""
    filas = [list(f) if isinstance(f, (list, tuple)) else [] for f in (valores or [])]
    vistas = {_clave(c) for c in existentes}
    hoy = hoy or date.today().isoformat()

    # «Total Deuda General»: el primer número a su derecha en la misma fila
    total_hoja = None
    for f in filas:
        for j, v in enumerate(f):
            if _llano(v) == "total deuda general":
                total_hoja = next((n for n in (_monto_hoja(x) for x in f[j + 1:]) if n is not None), None)
                break
        if total_hoja is not None:
            break

    # bloques: cada fila con una celda «Compra» abre uno
    encabezados = []
    for i, f in enumerate(filas):
        cols = {}
        for j, v in enumerate(f):
            t = _llano(v)
            if t == "compra":
                cols["compra"] = j
            elif t == "precio":
                cols["precio"] = j
            elif t == "fecha":
                cols["fecha"] = j
            elif t.startswith("pendiente"):
                cols["pendiente"] = j
            elif t.startswith("abono"):
                cols["abono"] = j
            elif t.startswith("saldo"):
                cols["saldo"] = j
        if "compra" in cols and "precio" in cols:
            titulo = next((str(v).strip() for v in f if _llano(v) in MESES_LARGOS), "")
            encabezados.append((i, cols, titulo))

    def celda(f, cols, nombre):
        j = cols.get(nombre)
        return f[j] if j is not None and j < len(f) else ""

    compras, avisos, causas = [], [], []
    anio_previo = int(hoy[:4])
    for k, (inicio, cols, titulo) in enumerate(encabezados):
        fin = encabezados[k + 1][0] if k + 1 < len(encabezados) else len(filas)
        crudas = []
        for i in range(inicio + 1, fin):
            f = filas[i]
            concepto = celda(f, cols, "compra")
            if not _es_texto(concepto):
                continue            # subtotal o fila vacía
            crudas.append((i, f, str(concepto).strip()))
        fechas = [x for x in (_fecha_historial(celda(f, cols, "fecha")) for _, f, _ in crudas) if x]
        if fechas:
            cuenta = {}
            for x in fechas:
                cuenta[x[:7]] = cuenta.get(x[:7], 0) + 1
            mes = max(sorted(cuenta), key=lambda m: cuenta[m])
        elif _llano(titulo) in MESES_LARGOS:
            mes = "%04d-%02d" % (anio_previo, MESES_LARGOS.index(_llano(titulo)) + 1)
        else:
            mes = None
        if mes:
            anio_previo = int(mes[:4])

        for i, f, concepto in crudas:
            fila = i + 1
            precio = _monto_hoja(celda(f, cols, "precio"))
            if precio is None or precio <= 0:
                avisos.append({"fila": fila, "concepto": concepto, "motivo": "no tiene precio"})
                continue
            notas = ["De «%s», fila %d" % (HOJA_HISTORIAL, fila)]
            crudo_fecha = celda(f, cols, "fecha")
            fecha = _fecha_historial(crudo_fecha)
            sin_fecha = fecha is None
            if sin_fecha:
                if not mes:
                    avisos.append({"fila": fila, "concepto": concepto,
                                   "motivo": "no tiene fecha y su bloque tampoco"})
                    continue
                fecha = mes + "-01"
                notas.append("sin fecha en la hoja" if _vacio_txt(crudo_fecha) else
                             "fecha «%s» no se entendió" % str(crudo_fecha).strip())
            credito = _llano(celda(f, cols, "pendiente")).startswith("si")
            abono = _monto_hoja(celda(f, cols, "abono")) or 0.0
            abonado = 0.0
            if credito and abono > 0:
                abonado = round(min(abono, precio), 2)
                if abono > precio + CENTAVO:
                    causas.append({"fila": fila, "concepto": concepto,
                                   "motivo": "tiene abonado %s y cuesta %s" % (_pesos(abono), _pesos(precio))})
            saldo = round(precio - abonado, 2) if credito else 0.0
            saldo_hoja = _monto_hoja(celda(f, cols, "saldo")) if "saldo" in cols else None
            if saldo_hoja is not None and abs(saldo_hoja - saldo) > CENTAVO:
                if not credito and saldo_hoja < 0:
                    motivo = "dice «No» y la hoja le cuenta %s pagado de más" % _pesos(-saldo_hoja)
                elif not credito:
                    motivo = "dice «No» pero la hoja le cuenta %s de saldo" % _pesos(saldo_hoja)
                else:
                    motivo = "la hoja le cuenta %s de saldo; aquí quedaría %s" % (
                        _pesos(saldo_hoja), _pesos(saldo))
                causas.append({"fila": fila, "concepto": concepto, "motivo": motivo})
            c = {"fila": fila, "fecha": fecha, "concepto": concepto[:200], "monto": round(precio, 2),
                 "credito": credito, "abonado": abonado, "saldo": saldo,
                 "categoria": _categoria_propuesta(concepto), "nota": " · ".join(notas),
                 "sin_fecha": sin_fecha}
            c["duplicada"] = _clave(c) in vistas
            compras.append(c)

    nuevas = [c for c in compras if not c["duplicada"]]
    por_mes = {}
    for c in compras:
        m = por_mes.setdefault(c["fecha"][:7], {"mes": c["fecha"][:7], "n": 0, "total": 0.0, "deuda": 0.0})
        m["n"] += 1
        m["total"] = round(m["total"] + c["monto"], 2)
        m["deuda"] = round(m["deuda"] + c["saldo"], 2)
    deuda_hoja = round(sum(c["saldo"] for c in compras), 2)
    diferencia = None if total_hoja is None else round(total_hoja - deuda_hoja, 2)
    cuadra = diferencia is not None and abs(diferencia) <= CENTAVO
    if total_hoja is None:
        frase = "La hoja no tiene «Total Deuda General»; con estas compras debes %s." % _pesos(deuda_hoja)
    elif cuadra:
        frase = "La deuda cuadra con «Total Deuda General» de la hoja: %s." % _pesos(deuda_hoja)
    else:
        frase = "La hoja dice %s de deuda y aquí quedarían %s: diferencia de %s." % (
            _pesos(total_hoja), _pesos(deuda_hoja), _pesos(abs(diferencia)))
    return {
        "compras": compras,
        "meses": [por_mes[k] for k in sorted(por_mes)],
        "n": len(compras),
        "nuevas": len(nuevas),
        "duplicadas": len(compras) - len(nuevas),
        "total": round(sum(c["monto"] for c in compras), 2),
        "deuda": deuda_hoja,
        # lo que de verdad entraría (sin las que ya están en la galería)
        "total_nuevas": round(sum(c["monto"] for c in nuevas), 2),
        "deuda_nuevas": round(sum(c["saldo"] for c in nuevas), 2),
        "total_hoja": total_hoja,
        "diferencia": diferencia,
        "cuadra": cuadra,
        "frase": frase,
        "causas": causas,
        "avisos": avisos,
    }


def valores_hoja(nombre) -> list:
    """Todos los valores de una pestaña de la hoja conectada (solo lectura)."""
    con = leer_conexion()
    if not con:
        raise ErrorSheets("Conecta Google Sheets para traer tu historial")
    resp = _llamar(con["url"], {"secreto": con["secreto"], "accion": "valores", "hoja": nombre})
    if not isinstance(resp.get("version"), int) or resp["version"] < VERSION_SCRIPT:
        raise ErrorSheets(MSG_VIEJO, viejo=True)
    v = resp.get("valores")
    return v if isinstance(v, list) else []


def historial(accion, hoja=None, categorias=None) -> dict:
    """«ver»: la vista previa de lo que entraría. «importar»: vuelve a leer
    la pestaña (no confía en lo que mande la página), guarda las compras
    nuevas con sus abonos y sincroniza. `categorias` = {fila: categoría}
    elegidas en la vista previa."""
    hoja = str(hoja or "").strip() or HOJA_HISTORIAL
    if accion not in ("ver", "importar"):
        return {"ok": False, "mensaje": "Acción no válida"}
    if not leer_conexion():
        return {"ok": False, "conectado": False, "mensaje": "Conecta Google Sheets para traer tu historial"}
    try:
        valores = valores_hoja(hoja)
    except ErrorSheets as e:
        return _fallo(e)
    if accion == "ver":
        r = leer_historial(valores, cargar()["compras"])
        r.update(ok=True, hoja=hoja)
        if not r["n"]:
            r["mensaje"] = "No encontré compras en «%s»: busco una fila con «Compra» y «Precio»" % hoja
        return r

    elegidas = {}
    for fila, cat in (categorias or {}).items() if isinstance(categorias, dict) else []:
        cat = _de_la_lista(cat, CATEGORIAS)
        if cat and str(fila).isdigit():
            elegidas[int(fila)] = cat
    importadas = saltadas = 0
    with _CANDADO:
        datos = cargar()
        r = leer_historial(valores, datos["compras"])
        ids = {c.get("id") for c in datos["compras"]}
        ids_abono = {a.get("id") for a in datos["abonos"]}
        for p in r["compras"]:
            if p["duplicada"]:
                saltadas += 1
                continue
            limpia, errores = validar({
                "fecha": p["fecha"], "proveedor": "Otro",
                "categoria": elegidas.get(p["fila"], p["categoria"]),
                "concepto": p["concepto"], "monto": p["monto"], "factura": False,
                "nota": p["nota"], "credito": p["credito"]})
            if errores:
                saltadas += 1
                continue
            limpia.update(id=_nuevo_id(ids), comprobante=None, creada=_ahora(), editada=None,
                          prioridad=None)
            ids.add(limpia["id"])
            datos["compras"].append(limpia)
            if p["abonado"] > CENTAVO:
                abono = {"id": _nuevo_id_abono(ids_abono), "fecha": p["fecha"], "nota": "historial",
                         "creado": _ahora(),
                         "partes": [{"compra": limpia["id"], "monto": p["abonado"]}]}
                ids_abono.add(abono["id"])
                datos["abonos"].append(abono)
            importadas += 1
        if importadas:
            datos["pendiente"] = True
            _guardar(datos)
    sync = sincronizar() if importadas else None
    partes = ["%d %s de «%s»" % (importadas, "compra entró" if importadas == 1 else "compras entraron", hoja)]
    if saltadas:
        partes.append("%d ya %s" % (saltadas, "estaba" if saltadas == 1 else "estaban"))
    if sync is not None and not sync.get("ok"):
        partes.append("la hoja se actualiza en la siguiente sincronización")
    return {"ok": True, "importadas": importadas, "saltadas": saltadas,
            "mensaje": " · ".join(partes), "sync": sync}
