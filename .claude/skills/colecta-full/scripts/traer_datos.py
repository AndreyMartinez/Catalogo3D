#!/usr/bin/env python3
"""Baja de MercadoLibre lo que hace falta para planear la colecta:
publicaciones, stock en Full y ventas de los últimos N días.

Deja todo crudo en ~/.catalogo3d/ml_datos.json para que plan.py calcule
sin volver a pegarle a la API.

Uso:  python3 scripts/traer_datos.py [--dias 125]
"""
import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ml_api  # noqa: E402

SALIDA = ml_api.CARPETA / "ml_datos.json"
# Se piden las órdenes por ventanas: los rangos largos a veces los corta
# la API sin avisar, y así además se nota si una ventana viene vacía.
DIAS_POR_VENTANA = 30
# La CDMX no cambia de hora desde 2022: huso fijo, sin depender de la base
# de husos horarios del sistema.
HUSO_MX = timezone(timedelta(hours=-6))
# Pausa entre llamadas una por una, para no toparse con el 429.
PAUSA = 0.15


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000-00:00")


def listar_publicaciones(seller_id):
    """Todas las publicaciones del vendedor. Usa scan porque el offset
    normal se topa a las 1000."""
    ids, scroll = [], None
    while True:
        params = {"search_type": "scan", "limit": 100}
        if scroll:
            params["scroll_id"] = scroll
        r = ml_api.pedir(f"/users/{seller_id}/items/search", params)
        lote = r.get("results") or []
        ids.extend(lote)
        scroll = r.get("scroll_id")
        if not lote or not scroll:
            break
    return ids


def detalle_publicaciones(ids):
    """Una por una con GET /items/{id}. El multiget (/items?ids=) lo
    responde ML con 403 «ResourceDeprecated» desde 12-2026. Si una falla
    (vieja, borrada) se salta y se avisa al final."""
    salida, fallidas = {}, []
    for iid in ids:
        try:
            it = ml_api.pedir(f"/items/{iid}")
        except ml_api.ErrorML:
            fallidas.append(iid)
        else:
            salida[it.get("id") or iid] = it
        time.sleep(PAUSA)
    if fallidas:
        print(f"⚠️  {len(fallidas)} publicaciones no se pudieron leer y se "
              f"saltaron: {', '.join(fallidas)}")
    return salida


def inventarios_de(item):
    """Los inventory_id de una publicación en Full: al nivel del ítem o,
    si tiene variantes, uno por variante. Lleva también el
    available_quantity de ese nivel, que es el respaldo si falla la
    consulta de stock."""
    encontrados = []
    if item.get("inventory_id"):
        encontrados.append((None, item["inventory_id"],
                            item.get("available_quantity")))
    for v in item.get("variations") or []:
        if v.get("inventory_id"):
            encontrados.append((v.get("id"), v["inventory_id"],
                                v.get("available_quantity")))
    return encontrados


def stock_full(inventory_id, respaldo=None):
    """Stock en la bodega de Full. La ruta vigente es
    /inventories/{id}/stock/fulfillment; la de /marketplace/... (Global
    Selling) contesta 403 «Invalid caller.id» a cuentas de México.

    Si falla, se usa el available_quantity publicado del ítem (en Full es
    el mismo número) marcado con 'respaldo' para que se note; sin ese dato
    queda {'error': ...} y plan.py lo cuenta como stock incompleto."""
    try:
        return ml_api.pedir(f"/inventories/{inventory_id}/stock/fulfillment")
    except ml_api.ErrorML as e:
        if respaldo is None:
            return {"error": str(e)}
        return {"available_quantity": respaldo,
                "respaldo": "available_quantity publicado",
                "error_api": str(e).splitlines()[-1].strip()[:200]}


def traer_ordenes(seller_id, desde, hasta, estado="paid"):
    ordenes, ventana = [], desde
    while ventana < hasta:
        fin = min(ventana + timedelta(days=DIAS_POR_VENTANA), hasta)
        offset = 0
        while True:
            r = ml_api.pedir("/orders/search", {
                "seller": seller_id,
                "order.status": estado,
                "order.date_created.from": iso(ventana),
                "order.date_created.to": iso(fin),
                "sort": "date_desc",
                "offset": offset,
                "limit": 50,
            })
            lote = r.get("results") or []
            ordenes.extend(lote)
            paging = r.get("paging") or {}
            offset += 50
            if not lote or offset >= int(paging.get("total") or 0):
                break
            time.sleep(0.2)
        ventana = fin
    return ordenes


def dia_mx(date_created):
    """AAAA-MM-DD en la Ciudad de México. ML manda la hora en su huso
    (normalmente −04:00): una venta de las 23:00 en la CDMX ya es el día
    siguiente allá. Si no se puede leer, se queda la fecha tal cual."""
    texto = date_created or ""
    try:
        dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return texto[:10]
    if dt.tzinfo is None:
        return dt.date().isoformat()
    return dt.astimezone(HUSO_MX).date().isoformat()


def _dia_vacio():
    return {"ordenes": 0, "unidades": 0, "ingreso": 0.0, "canceladas": 0}


def resumir_ordenes(ordenes):
    """Unidades vendidas por publicación y por día, separando Full del
    resto: lo que sale de tu casa no se repone con una colecta.

    Devuelve (por_item, por_dia). por_dia son los totales de la cuenta:
    una orden puede traer varias publicaciones, así que las órdenes no se
    pueden reconstruir sumando publicaciones. El ingreso es bruto por
    precio de venta (unit_price × cantidad), sin envío ni cargos de ML."""
    por_item, por_dia = {}, {}
    for o in ordenes:
        fecha = dia_mx(o.get("date_created"))
        contada = False
        # 'fulfilled' no distingue el canal; el tipo de logística vive en
        # el envío, así que se marca la orden y plan.py decide.
        for li in o.get("order_items") or []:
            item = li.get("item") or {}
            iid = item.get("id")
            if not iid:
                continue
            reg = por_item.setdefault(iid, {
                "titulo": item.get("title"),
                "seller_sku": item.get("seller_sku"),
                "variantes": {},
                "por_dia": {},
                "ingreso_por_dia": {},
                "unidades": 0,
            })
            cant = int(li.get("quantity") or 0)
            pesos = cant * float(li.get("unit_price") or 0)
            reg["unidades"] += cant
            reg["por_dia"][fecha] = reg["por_dia"].get(fecha, 0) + cant
            reg["ingreso_por_dia"][fecha] = round(
                reg["ingreso_por_dia"].get(fecha, 0.0) + pesos, 2)
            vid = str(item.get("variation_id") or "")
            if vid:
                reg["variantes"][vid] = reg["variantes"].get(vid, 0) + cant
            dia = por_dia.setdefault(fecha, _dia_vacio())
            dia["unidades"] += cant
            dia["ingreso"] = round(dia["ingreso"] + pesos, 2)
            contada = True
        if contada:
            por_dia[fecha]["ordenes"] += 1
    return por_item, por_dia


def contar_canceladas(ordenes, por_dia):
    """Suma las órdenes canceladas a los totales por día. No tocan las
    ventas por publicación: plan.py y semana.py no las ven."""
    for o in ordenes:
        fecha = dia_mx(o.get("date_created"))
        por_dia.setdefault(fecha, _dia_vacio())["canceladas"] += 1
    return por_dia


def main():
    ap = argparse.ArgumentParser()
    # 125 días: el mes en curso más tres meses completos para comparar al
    # mismo día (mes.py de estudio-mercado).
    ap.add_argument("--dias", type=int, default=125,
                    help="ventana de historial de ventas (por defecto 125)")
    args = ap.parse_args()

    try:
        yo = ml_api.pedir("/users/me")
    except ml_api.ErrorML as e:
        print(e)
        return 1
    seller_id = yo["id"]
    print(f"Vendedor {yo.get('nickname')} ({seller_id}), sitio {yo.get('site_id')}")

    print("Publicaciones...", end=" ", flush=True)
    ids = listar_publicaciones(seller_id)
    print(f"{len(ids)}")

    detalles = detalle_publicaciones(ids)
    publicaciones = {}
    en_full = respaldos = 0
    for iid, it in detalles.items():
        envio = it.get("shipping") or {}
        logistica = envio.get("logistic_type")
        reg = {
            "id": iid,
            "titulo": it.get("title"),
            "estado": it.get("status"),
            "seller_sku": it.get("seller_custom_field"),
            "precio": it.get("price"),
            "logistic_type": logistica,
            "disponible_publicado": it.get("available_quantity"),
            "full": {},
        }
        for var_id, inv_id, publicado in inventarios_de(it):
            stock = stock_full(inv_id, publicado)
            if "respaldo" in stock:
                respaldos += 1
            reg["full"][inv_id] = {"variation_id": var_id, "stock": stock}
            time.sleep(PAUSA)
        if reg["full"]:
            en_full += 1
        publicaciones[iid] = reg
    print(f"En Full: {en_full} de {len(publicaciones)}")
    if respaldos:
        print(f"⚠️  La consulta de stock en Full falló en {respaldos} "
              "inventarios: se usó el available_quantity publicado.")

    hasta = datetime.now(timezone.utc)
    desde = hasta - timedelta(days=args.dias)
    print(f"Ventas de los últimos {args.dias} días...", end=" ", flush=True)
    ordenes = traer_ordenes(seller_id, desde, hasta)
    ventas, por_dia = resumir_ordenes(ordenes)
    print(f"{len(ordenes)} órdenes, {sum(v['unidades'] for v in ventas.values())} unidades")

    print("Canceladas...", end=" ", flush=True)
    canceladas = traer_ordenes(seller_id, desde, hasta, estado="cancelled")
    contar_canceladas(canceladas, por_dia)
    print(len(canceladas))

    datos = {
        "generado": hasta.isoformat(),
        "desde": desde.isoformat(),
        "seller_id": seller_id,
        "site_id": yo.get("site_id"),
        "dias_historial": args.dias,
        "por_dia": dict(sorted(por_dia.items())),
        "publicaciones": publicaciones,
        "ventas": ventas,
    }
    ml_api._guardar_privado(SALIDA, datos)
    print(f"Guardado en {SALIDA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
