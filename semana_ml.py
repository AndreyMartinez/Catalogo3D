#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""La semana de MercadoLibre para la pestaña Mi negocio de la galería.

Cada domingo a las 20:00 (o la próxima vez que se abra la galería) trae de
MercadoLibre, solo leyendo:
  - las órdenes pagadas de la semana (lunes a domingo, hora de México),
  - el gasto de publicidad por día y por campaña,
  - las opiniones nuevas de las publicaciones activas,
y lo guarda en ~/.catalogo3d/semanas/AAAA-Www.json (fuera del repo: el repo
es público). Si hay hoja de Google conectada, la sube también.

La cuenta (`armar_semana`) y el calendario (`semanas_que_faltan`) son puros:
se prueban con datos inventados, sin red. Lo que habla con MercadoLibre pasa
por `_get`, que las pruebas reemplazan.

El cliente de MercadoLibre (token y refresco) es el de colecta-full:
.claude/skills/colecta-full/scripts/ml_api.py.

Solo biblioteca estándar.
"""

import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RUTA_CLIENTE_ML = AQUI / ".claude" / "skills" / "colecta-full" / "scripts"

# La CDMX no cambia de hora desde 2022: huso fijo.
HUSO_MX = timezone(timedelta(hours=-6))
IVA = 1.16                  # la API de publicidad da el gasto sin IVA
HORA_DOMINGO = 20           # el domingo a esta hora se trae la semana
MAX_ATRAS = 8               # semanas que se recuperan hacia atrás
DIFERENCIA_MINIMA = 1.0     # pesos: menos que esto no es «campaña borrada»
RE_CLAVE = re.compile(r"^\d{4}-W\d{2}$")

ESTADOS = ("en_curso", "preliminar", "cerrada")
MSG_SIN_CLIENTE = ("Falta el cliente de MercadoLibre "
                   "(.claude/skills/colecta-full/scripts/ml_api.py)")
MSG_SIN_SESION = ("MercadoLibre pide volver a entrar: corre "
                  "python3 .claude/skills/colecta-full/scripts/login.py")
MSG_SIN_RED = "Sin internet: muestro lo último guardado"
ETIQUETA_BORRADAS = "Campañas borradas o sin campaña"
MSG_PAUSA = ("MercadoLibre pidió una pausa por tantas consultas seguidas; "
             "se vuelve a intentar sola")


class ErrorSemana(Exception):
    pass


# ----------------------------------------------------------
#  FECHAS
# ----------------------------------------------------------
def ahora_mx() -> datetime:
    return datetime.now(HUSO_MX)


def _a_mx(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=HUSO_MX)
    return dt.astimezone(HUSO_MX)


def lunes_de(d) -> date:
    """El lunes de la semana de un día (date o datetime, este en hora de
    México)."""
    if isinstance(d, datetime):
        d = _a_mx(d).date()
    return d - timedelta(days=d.weekday())


def clave(lunes: date) -> str:
    """2026-W49: año y semana ISO del lunes."""
    a, s, _ = lunes.isocalendar()
    return "%d-W%02d" % (a, s)


def lunes_de_clave(c: str):
    if not (isinstance(c, str) and RE_CLAVE.match(c)):
        return None
    a, s = int(c[:4]), int(c[6:])
    try:
        return date.fromisocalendar(a, s, 1)
    except ValueError:
        return None


def estado_para(lunes: date, ahora: datetime) -> str:
    """cerrada si ya terminó el domingo; preliminar si es ese domingo
    después de las 20:00; en_curso si no."""
    ahora = _a_mx(ahora)
    domingo = lunes + timedelta(days=6)
    hoy = ahora.date()
    if hoy > domingo:
        return "cerrada"
    if hoy == domingo and ahora.hour >= HORA_DOMINGO:
        return "preliminar"
    return "en_curso"


def semanas_que_faltan(ahora: datetime, guardadas: dict) -> list:
    """[(lunes, estado)] que toca traer, la más vieja primero.

    - Las semanas cerradas de las últimas MAX_ATRAS que no están guardadas
      como «cerrada» (faltan, o quedaron preliminares).
    - La semana en curso, como preliminar, si es domingo después de las
      20:00 y todavía no está guardada.
    """
    ahora = _a_mx(ahora)
    actual = lunes_de(ahora)
    faltan = []
    for k in range(MAX_ATRAS, 0, -1):
        lunes = actual - timedelta(days=7 * k)
        if guardadas.get(clave(lunes)) != "cerrada":
            faltan.append((lunes, "cerrada"))
    if estado_para(actual, ahora) == "preliminar" and clave(actual) not in guardadas:
        faltan.append((actual, "preliminar"))
    return faltan


def dia_mx(texto) -> str:
    """AAAA-MM-DD en la CDMX de una fecha de MercadoLibre (trae su huso o
    «Z»). Si no se puede leer, los primeros 10 caracteres."""
    t = str(texto or "")
    try:
        dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
    except ValueError:
        return t[:10]
    if dt.tzinfo is None:
        return dt.date().isoformat()
    return dt.astimezone(HUSO_MX).date().isoformat()


def etiqueta(lunes: date) -> str:
    """«30 nov – 6 dic»."""
    meses = ["ene", "feb", "mar", "abr", "may", "jun",
             "jul", "ago", "sep", "oct", "nov", "dic"]
    dom = lunes + timedelta(days=6)
    return "%d %s – %d %s" % (lunes.day, meses[lunes.month - 1],
                              dom.day, meses[dom.month - 1])


# ----------------------------------------------------------
#  LA CUENTA (pura)
# ----------------------------------------------------------
def _num(x) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def armar_semana(crudo: dict, catalogo: dict, lunes: date, estado: str) -> dict:
    """La semana lista para guardar y pintar.

    crudo = {
      "ordenes": [orden de /orders/search],
      "publicaciones": {item_id: {"titulo", "logistic_type"}},
      "publicidad_diaria": [{"date", "cost"}] o None si no llegó,
      "campanas": [campaña de campaigns/search] o None,
      "opiniones": {item_id: [opinión de /reviews/item]} o None,
      "errores": {"publicidad": "…", "opiniones": "…"},
    }
    catalogo = {item_id: {"archivo", "retorno", "costo"}}
    """
    domingo = lunes + timedelta(days=6)
    del_, al = lunes.isoformat(), domingo.isoformat()
    pubs = crudo.get("publicaciones") or {}
    catalogo = catalogo or {}

    # --- ventas ---
    por_item, ordenes = {}, 0
    for o in crudo.get("ordenes") or []:
        if o.get("status") not in (None, "paid"):
            continue
        dia = dia_mx(o.get("date_created"))
        if not (del_ <= dia <= al):
            continue
        contada = False
        for li in o.get("order_items") or []:
            it = li.get("item") or {}
            iid = it.get("id")
            if not iid:
                continue
            cant = int(_num(li.get("quantity")))
            v = por_item.setdefault(iid, {
                "item": iid,
                "titulo": (pubs.get(iid) or {}).get("titulo") or it.get("title") or iid,
                "diseno": (catalogo.get(iid) or {}).get("archivo"),
                "unidades": 0, "facturado": 0.0,
                "full": (pubs.get(iid) or {}).get("logistic_type") == "fulfillment",
            })
            v["unidades"] += cant
            v["facturado"] = round(v["facturado"] + cant * _num(li.get("unit_price")), 2)
            contada = True
        if contada:
            ordenes += 1
    ventas = sorted(por_item.values(), key=lambda v: (-v["unidades"], -v["facturado"], v["titulo"]))

    # --- publicidad ---
    diaria = crudo.get("publicidad_diaria")
    gasto_total = None
    if diaria is not None:
        gasto_total = round(sum(_num(x.get("cost")) for x in diaria
                                if del_ <= str(x.get("date", ""))[:10] <= al) * IVA, 2)
    publicidad = []
    campanas = crudo.get("campanas")
    if campanas is not None:
        for c in campanas:
            m = c.get("metrics") or {}
            gasto = round(_num(m.get("cost")) * IVA, 2)
            n = int(_num(m.get("units_quantity")))
            if gasto <= 0 and n <= 0:
                continue
            ingreso = round(_num(m.get("total_amount")), 2)
            publicidad.append({
                "campana": c.get("name") or "Campaña %s" % c.get("id"),
                "estado": c.get("status"),
                "gasto": gasto, "ventas": n, "ingreso": ingreso,
                "roas": round(ingreso / gasto, 2) if gasto > 0 else None,
                "costo_por_venta": round(gasto / n, 2) if n else None,
            })
        publicidad.sort(key=lambda p: -p["gasto"])
        if gasto_total is not None:
            resto = round(gasto_total - sum(p["gasto"] for p in publicidad), 2)
            if resto >= DIFERENCIA_MINIMA:
                publicidad.append({"campana": ETIQUETA_BORRADAS, "estado": None,
                                   "gasto": resto, "ventas": None, "ingreso": None,
                                   "roas": None, "costo_por_venta": None})
        if gasto_total is None:
            gasto_total = round(sum(p["gasto"] for p in publicidad), 2)

    # --- opiniones ---
    opiniones, vistas = [], set()
    fuente = crudo.get("opiniones")
    if fuente is not None:
        for iid, lista in fuente.items():
            for r in lista or []:
                rid = r.get("id")
                if rid in vistas or r.get("status") not in (None, "published"):
                    continue
                dia = dia_mx(r.get("date_created"))
                if not (del_ <= dia <= al):
                    continue
                vistas.add(rid)
                item = ((r.get("reviewable_object") or {}).get("id")) or iid
                estrellas = int(_num(r.get("rate")))
                texto = " · ".join(x for x in (str(r.get("title") or "").strip(),
                                               str(r.get("content") or "").strip()) if x)
                opiniones.append({
                    "id": rid, "item": item,
                    "titulo": (pubs.get(item) or pubs.get(iid) or {}).get("titulo") or item,
                    "fecha": dia, "estrellas": estrellas, "texto": texto,
                    "baja": estrellas <= 3,
                })
        # las de 3 estrellas o menos primero; dentro, la más nueva arriba
        opiniones.sort(key=lambda o: o["fecha"], reverse=True)
        opiniones.sort(key=lambda o: (not o["baja"], o["estrellas"] if o["baja"] else 0))

    # --- totales ---
    unidades = sum(v["unidades"] for v in ventas)
    facturado = round(sum(v["facturado"] for v in ventas), 2)
    margen, sin_retorno, hay_retorno = 0.0, 0, False
    for v in ventas:
        info = catalogo.get(v["item"]) or {}
        if info.get("retorno") is None or info.get("costo") is None:
            sin_retorno += v["unidades"]
            continue
        hay_retorno = True
        margen += (_num(info["retorno"]) - _num(info["costo"])) * v["unidades"]
    # Solo si TODAS las piezas tienen retorno: restar toda la publicidad al
    # margen de unas cuantas daría una pérdida que no existe.
    quedo = None
    if hay_retorno and not sin_retorno and gasto_total is not None:
        quedo = round(margen - gasto_total, 2)
    estrellas = None
    if opiniones:
        estrellas = round(sum(o["estrellas"] for o in opiniones) / len(opiniones), 2)

    errores = dict(crudo.get("errores") or {})
    if estado == "cerrada" and errores:
        estado = "preliminar"   # le faltó algo: se vuelve a traer
    return {
        "clave": clave(lunes), "del": del_, "al": al, "etiqueta": etiqueta(lunes),
        "estado": estado,
        "totales": {
            "ordenes": ordenes, "unidades": unidades, "facturado": facturado,
            "publicidad": gasto_total,
            "opiniones": len(opiniones) if fuente is not None else None,
            "estrellas": estrellas, "quedo": quedo,
            "unidades_sin_retorno": sin_retorno,
        },
        "ventas": ventas, "publicidad": publicidad if campanas is not None else None,
        "opiniones": opiniones if fuente is not None else None,
        "errores": errores,
        "en_hoja": False,
    }


CIFRAS_COMPARADAS = ("unidades", "facturado", "publicidad", "opiniones")


def comparar(actual: dict, anterior) -> dict:
    """{cifra: {"antes", "cambio", "pct"}} contra la semana anterior. Una
    semana en curso no se compara: todavía no está completa (Req. 1.7)."""
    if not anterior or actual.get("estado") == "en_curso":
        return {}
    salida = {}
    for k in CIFRAS_COMPARADAS:
        a, b = (actual.get("totales") or {}).get(k), (anterior.get("totales") or {}).get(k)
        if a is None or b is None:
            continue
        cambio = round(a - b, 2)
        salida[k] = {"antes": b, "cambio": cambio,
                     "pct": round(cambio / b * 100) if b else None}
    return salida


# ----------------------------------------------------------
#  CATÁLOGO: publicación → diseño, retorno y costo
# ----------------------------------------------------------
def catalogo(carpeta_disenos) -> dict:
    """MLM id → {archivo, retorno, costo}, con la misma cuenta que la
    tarjeta (material + paquetería). Lo que no se pueda leer, se omite."""
    if not carpeta_disenos:
        return {}
    c = Path(carpeta_disenos)
    try:
        ml = json.loads((c / ".catalogo3d_mercadolibre.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    try:
        costos = json.loads((c / ".catalogo3d_costos.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        costos = {}
    precio_kg = _num(costos.get("precio_kg"))
    paquetes = costos.get("paquetes") or []
    activo = int(_num(costos.get("paquete_activo")))

    def total_paquete(i):
        if not isinstance(i, int) or not (0 <= i < len(paquetes)):
            return 0.0
        p = paquetes[i] or {}
        if "total" in p:
            return _num(p["total"])
        return sum(_num(e.get("costo_compra")) / max(int(_num(e.get("unidades"))), 1)
                   for e in p.get("elementos") or [])

    mapa = {}
    for archivo, d in (ml.items() if isinstance(ml, dict) else []):
        if not isinstance(d, dict):
            continue
        ids = re.findall(r"MLM\d{6,}", str(d.get("link") or ""))
        costo = d.get("costo")
        peso = d.get("peso_g")
        if costo is None and peso:
            costo = _num(peso) / 1000.0 * precio_kg + total_paquete(d.get("paquete", activo))
        info = {"archivo": archivo,
                "retorno": d.get("retorno"),
                "costo": round(_num(costo), 2) if costo is not None else None}
        for i in ids:
            mapa[i] = info
    return mapa


# ----------------------------------------------------------
#  MERCADOLIBRE (solo lectura)
# ----------------------------------------------------------
_ML = None


def _cliente():
    """El módulo ml_api de colecta-full, importado una vez."""
    global _ML
    if _ML is None:
        if not (RUTA_CLIENTE_ML / "ml_api.py").is_file():
            raise ErrorSemana(MSG_SIN_CLIENTE)
        if str(RUTA_CLIENTE_ML) not in sys.path:
            sys.path.insert(0, str(RUTA_CLIENTE_ML))
        import ml_api  # noqa: E402
        _ML = ml_api
    return _ML


def hay_cliente() -> bool:
    return (RUTA_CLIENTE_ML / "ml_api.py").is_file()


def _get(ruta, params=None, ads=False):
    """GET a MercadoLibre. La publicidad pide el encabezado api-version 2."""
    ml = _cliente()
    if not ads:
        return ml.pedir(ruta, params)
    url = ml.API + ruta + ("?" + urllib.parse.urlencode(params) if params else "")
    pedido = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + ml._token_vigente(),
        "Accept": "application/json", "api-version": "2"})
    try:
        with urllib.request.urlopen(pedido, timeout=45) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ml.ErrorML("GET %s -> %s" % (ruta, e.code)) from None


def _bajar(ruta) -> bytes:
    """GET que regresa el archivo tal cual (las facturas de una compra)."""
    ml = _cliente()
    pedido = urllib.request.Request(ml.API + ruta, headers={
        "Authorization": "Bearer " + ml._token_vigente()})
    try:
        with urllib.request.urlopen(pedido, timeout=45) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise ml.ErrorML("GET %s -> %s" % (ruta, e.code)) from None


def mensaje_de(e) -> str:
    """Un error de MercadoLibre en palabras simples."""
    if isinstance(e, ErrorSemana):
        return str(e)
    texto = str(e)
    if isinstance(e, (urllib.error.URLError, OSError, TimeoutError)) and \
            not isinstance(e, urllib.error.HTTPError):
        return MSG_SIN_RED
    if ("No hay sesión" in texto or "OAuth" in texto or "credenciales" in texto
            or "refresh_token" in texto or "-> 401" in texto):
        return MSG_SIN_SESION
    if "urlopen error" in texto or "timed out" in texto:
        return MSG_SIN_RED
    if "-> 429" in texto:
        return MSG_PAUSA
    return "MercadoLibre no contestó bien: " + texto.split("\n")[-1][:160]


def _paginar(ruta, params, llave="results", ads=False, tope=2000):
    salida, offset = [], 0
    while True:
        p = dict(params, offset=offset)
        r = _get(ruta, p, ads=ads) or {}
        lote = r.get(llave) or []
        salida.extend(lote)
        total = int(_num((r.get("paging") or {}).get("total")))
        offset += int(p.get("limit") or 50)
        if not lote or offset >= total or offset >= tope:
            return salida


# /reviews/item trae todas las opiniones de la publicación, no las de una
# semana: en una misma corrida (varias semanas) se piden una sola vez.
_OPINIONES = {"cuando": 0.0, "datos": {}}
OPINIONES_VIGENCIA = 15 * 60
PAUSAS_429 = (2, 6, 15)


def _get_paciente(ruta, params=None):
    """_get que espera y reintenta si MercadoLibre dice «too many requests»."""
    for pausa in PAUSAS_429 + (None,):
        try:
            return _get(ruta, params)
        except Exception as e:   # noqa: BLE001
            if pausa is None or "429" not in str(e):
                raise
            time.sleep(pausa)


def _opiniones_de(activos) -> dict:
    ahora = time.time()
    if ahora - _OPINIONES["cuando"] > OPINIONES_VIGENCIA:
        _OPINIONES.update(cuando=ahora, datos={})
    datos = _OPINIONES["datos"]
    for iid in activos:
        if iid not in datos:
            r = _get_paciente("/reviews/item/%s" % iid, {"limit": 100}) or {}
            datos[iid] = r.get("reviews") or []
    return {iid: datos[iid] for iid in activos}


def traer_crudo(lunes: date) -> dict:
    """Todo lo de la semana tal como lo da MercadoLibre. Si fallan las
    órdenes, falla todo; si fallan la publicidad o las opiniones, se anota
    y se sigue."""
    domingo = lunes + timedelta(days=6)
    desde = "%sT00:00:00.000-06:00" % lunes.isoformat()
    hasta = "%sT23:59:59.999-06:00" % domingo.isoformat()
    sid = (_get("/users/me") or {}).get("id")
    if not sid:
        raise ErrorSemana(MSG_SIN_SESION)
    ordenes = _paginar("/orders/search", {
        "seller": sid, "order.status": "paid", "sort": "date_asc", "limit": 50,
        "order.date_created.from": desde, "order.date_created.to": hasta})

    activos = _paginar("/users/%s/items/search" % sid,
                       {"status": "active", "limit": 100})
    ids = list(dict.fromkeys(
        [li.get("item", {}).get("id") for o in ordenes for li in o.get("order_items") or []
         if li.get("item", {}).get("id")] + list(activos)))
    publicaciones = {}

    def anotar(it):
        publicaciones[it.get("id")] = {
            "titulo": it.get("title"),
            "logistic_type": (it.get("shipping") or {}).get("logistic_type")}

    for i in range(0, len(ids), 20):
        trozo = ids[i:i + 20]
        try:
            for entrada in _get("/items", {"ids": ",".join(trozo)}) or []:
                if entrada.get("code") == 200:
                    anotar(entrada.get("body") or {})
        except Exception:   # noqa: BLE001 — una publicación vieja tumba el lote (403)
            for iid in trozo:
                try:
                    anotar(_get("/items/%s" % iid) or {})
                except Exception:   # noqa: BLE001 — se queda con el título de la orden
                    pass

    errores, diaria, campanas = {}, None, None
    try:
        adv = _get("/advertising/advertisers", {"product_id": "PADS"}, ads=True)
        aid = adv["advertisers"][0]["advertiser_id"]
        base = "/advertising/MLM/advertisers/%s/product_ads" % aid
        diaria = (_get(base + "/ads/search", {
            "date_from": lunes.isoformat(), "date_to": domingo.isoformat(),
            "metrics": "cost", "limit": 1, "aggregation_type": "DAILY"}, ads=True)
                  or {}).get("results") or []
        campanas = _paginar(base + "/campaigns/search", {
            "date_from": lunes.isoformat(), "date_to": domingo.isoformat(),
            "metrics": "cost,units_quantity,total_amount", "limit": 50}, ads=True)
    except Exception as e:   # noqa: BLE001 — la semana se guarda sin publicidad
        errores["publicidad"] = mensaje_de(e)
        diaria, campanas = None, None

    opiniones = None
    try:
        opiniones = _opiniones_de(activos)
    except Exception as e:   # noqa: BLE001
        errores["opiniones"] = mensaje_de(e)
        opiniones = None

    return {"ordenes": ordenes, "publicaciones": publicaciones,
            "publicidad_diaria": diaria, "campanas": campanas,
            "opiniones": opiniones, "errores": errores}


# ----------------------------------------------------------
#  GUARDAR Y LEER (~/.catalogo3d/semanas, fuera del repo)
# ----------------------------------------------------------
def carpeta() -> Path:
    return Path.home() / ".catalogo3d" / "semanas"


def _escribir(ruta: Path, datos: dict):
    import finanzas   # mismo escritor atómico con permisos 600 y carpeta 700
    finanzas._escribir_atomico(ruta, (json.dumps(datos, ensure_ascii=False, indent=1)
                                      + "\n").encode("utf-8"))


def guardar(sem: dict):
    _escribir(carpeta() / (sem["clave"] + ".json"), sem)


def leer(c: str):
    if not (isinstance(c, str) and RE_CLAVE.match(c)):
        return None
    try:
        return json.loads((carpeta() / (c + ".json")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def guardadas() -> dict:
    """{clave: estado} de lo que hay en disco."""
    salida = {}
    if not carpeta().is_dir():
        return salida
    for p in carpeta().glob("*.json"):
        if RE_CLAVE.match(p.stem):
            sem = leer(p.stem)
            if sem:
                salida[p.stem] = sem.get("estado")
    return salida


def listar() -> list:
    """Las semanas guardadas, la más nueva primero."""
    salida = []
    for c in sorted(guardadas(), reverse=True):
        sem = leer(c) or {}
        salida.append({"clave": c, "etiqueta": sem.get("etiqueta"),
                       "estado": sem.get("estado"), "en_hoja": sem.get("en_hoja")})
    return salida


def para_pagina(c=None) -> dict:
    """La semana pedida (o la última) con su comparación, más la lista."""
    lista = listar()
    if c is None and lista:
        c = lista[0]["clave"]
    sem = leer(c) if c else None
    if sem:
        lunes = lunes_de_clave(sem["clave"])
        sem["cambio"] = comparar(sem, leer(clave(lunes - timedelta(days=7))))
    return {"semana": sem, "semanas": lista, "estado": estado()}


# ----------------------------------------------------------
#  TRAER (con candado) y ESTADO
# ----------------------------------------------------------
_CANDADO = threading.Lock()
_ESTADO = {"trabajando": False, "clave": None, "ultima": None, "error": None,
           "pendientes_hoja": 0}


def estado() -> dict:
    e = dict(_ESTADO)
    e["hay_cliente"] = hay_cliente()
    try:
        e["pendientes_hoja"] = sum(1 for c in guardadas() if not (leer(c) or {}).get("en_hoja"))
    except OSError:
        pass
    return e


def _datos_hoja(semanas: list) -> dict:
    """Las filas de las pestañas Semanas, Ventas por semana y Opiniones."""
    filas_s, filas_v, filas_o = [], [], []
    for s in semanas:
        t = s.get("totales") or {}
        roas = None
        ingreso = sum(_num(p.get("ingreso")) for p in s.get("publicidad") or [])
        if t.get("publicidad"):
            roas = round(ingreso / t["publicidad"], 2)
        filas_s.append([s["clave"], s["del"], s["al"], t.get("unidades"), t.get("facturado"),
                        t.get("publicidad"), roas, t.get("quedo"), t.get("opiniones"),
                        t.get("estrellas"), s.get("estado")])
        for v in s.get("ventas") or []:
            filas_v.append([s["clave"], v["titulo"], v["item"], v["unidades"],
                            v["facturado"], "Full" if v.get("full") else "Depósito"])
        for o in s.get("opiniones") or []:
            filas_o.append([s["clave"], o["fecha"], o["titulo"], o["estrellas"], o["texto"]])
    return {"claves": [s["clave"] for s in semanas],
            "semanas": filas_s, "ventas": filas_v, "opiniones": filas_o}


def subir_pendientes() -> dict:
    """Sube a la hoja las semanas que no han subido. Sin hoja, no hace nada."""
    import finanzas
    pendientes = [leer(c) for c in sorted(guardadas())]
    pendientes = [s for s in pendientes if s and not s.get("en_hoja")]
    if not pendientes:
        return {"ok": True, "subidas": 0}
    r = finanzas.escribir_en_hoja("semanas", _datos_hoja(pendientes))
    if r.get("ok"):
        for s in pendientes:
            s["en_hoja"] = True
            guardar(s)
        return {"ok": True, "subidas": len(pendientes)}
    return r


def traer(lunes: date, estado_pedido=None, ahora=None, carpeta_disenos=None) -> dict:
    """Trae, arma, guarda y sube una semana. Si ya hay una corrida, no
    arranca otra."""
    if not _CANDADO.acquire(blocking=False):
        return {"ok": False, "ocupado": True, "mensaje": "Ya estoy trayendo la semana"}
    try:
        _ESTADO.update(trabajando=True, clave=clave(lunes))
        est = estado_pedido or estado_para(lunes, ahora or ahora_mx())
        try:
            crudo = traer_crudo(lunes)
        except Exception as e:   # noqa: BLE001 — se dice en palabras simples
            msg = mensaje_de(e)
            _ESTADO["error"] = msg
            return {"ok": False, "mensaje": msg}
        sem = armar_semana(crudo, catalogo(carpeta_disenos), lunes, est)
        sem["traida"] = ahora_mx().isoformat(timespec="seconds")
        guardar(sem)
        _ESTADO.update(ultima=sem["traida"], error=None)
        hoja = subir_pendientes()
        return {"ok": True, "clave": sem["clave"], "estado": sem["estado"],
                "errores": sem["errores"], "hoja": hoja}
    finally:
        _ESTADO["trabajando"] = False
        _CANDADO.release()


def traer_lo_que_falta(ahora=None, carpeta_disenos=None) -> list:
    """Lo que llama el reloj: cada semana que falta, la más vieja primero.
    Se detiene al primer error (sin red no tiene caso seguir)."""
    hechas = []
    ahora = ahora or ahora_mx()
    for lunes, est in semanas_que_faltan(ahora, guardadas()):
        r = traer(lunes, est, ahora=ahora, carpeta_disenos=carpeta_disenos)
        hechas.append(r)
        if not r.get("ok"):
            break
    if not hechas:
        try:
            subir_pendientes()
        except Exception:   # noqa: BLE001 — se reintenta en la siguiente vuelta
            pass
    return hechas


def traer_a_mano(carpeta_disenos=None) -> dict:
    """El botón «Traer la semana»: primero las semanas cerradas que falten y
    después la semana de hoy (en curso o preliminar), para verla al día."""
    hechas = traer_lo_que_falta(carpeta_disenos=carpeta_disenos)
    if hechas and not hechas[-1].get("ok"):
        return hechas[-1]
    return traer(lunes_de(ahora_mx()), carpeta_disenos=carpeta_disenos)
