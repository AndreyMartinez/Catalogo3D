#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sincronización multicanal de Savia Raíz (ML, Amazon, Shopify, Instagram).

    python3 multicanal.py cargar [--json]
    python3 multicanal.py asociar <id-canal> <SKU|nuevo|ignorar>
                                  [--color C] [--duplicada] [--nombre N]
    python3 multicanal.py estado [--canal ml|amazon|shopify] [--sku S] [--json]
    python3 multicanal.py guardar-shopify <respuesta.json>
    python3 multicanal.py aplicar <plan> [--ver]
    python3 multicanal.py confirmar <plan> <#> [--fallo MOTIVO]

Los datos viven en `~/.catalogo3d/multicanal/` (privado, 600). Ningún
comando escribe en un canal salvo `aplicar`, y solo con un plan que el
usuario aprobó. `estado` guarda lo leído en `visto.json` para comparar la
próxima vez.
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalogo                                          # noqa: E402
import privado                                           # noqa: E402

RAIZ = Path.home() / ".catalogo3d"


def _leer_externo(ruta: Path, defecto):
    """Mapas que ya existen fuera de la carpeta multicanal (solo lectura)."""
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return defecto


def _bitacora(evento: str, **datos):
    import bitacora
    bitacora.anotar(evento, **datos)


# -- cargar ------------------------------------------------------------------

def _items_ml() -> dict:
    from canales.ml import CanalML
    ml = CanalML()
    ok, motivo = ml.disponible()
    if not ok:
        raise SystemExit(motivo)
    return ml._items(ml.listar(("active", "paused")))


def _canales_txt(f: dict) -> str:
    partes = []
    for canal, corto in (("ml", "ML"), ("amazon", "AMZ"), ("shopify", "SH")):
        n = len(catalogo.ids_de(f, canal))
        partes.append(f"{corto} {n}" if n else f"{corto} –")
    return " · ".join(partes)


def cmd_cargar(args):
    cat = catalogo.leer()
    antes = set(cat["productos"])
    items = _items_ml()
    sh = _leer_externo(RAIZ / "shopify_productos.json", {})
    amz = _leer_externo(RAIZ / "amazon" / "publicadas.json", {})
    sh_var = (privado.leer_json("shopify_variantes.json") or {}).get(
        "productos", {})
    res = catalogo.cargar(cat, items, sh.get("productos", []), amz, sh_var)
    catalogo.guardar(cat)
    _bitacora("cargar", nuevas=res["nuevas"],
              variantes_nuevas=len(res["variantes_nuevas"]),
              sin_asociar=res["sin_asociar"])

    if args.json:
        print(json.dumps({"resumen": res, "catalogo": cat},
                         ensure_ascii=False, indent=1))
        return

    prods = cat["productos"]
    print(f"## Catálogo: {len(prods)} productos "
          f"({len(res['nuevas'])} nuevos, {len(antes)} ya estaban)\n")
    print("| SKU | Producto | Colores | Precio | Canales |")
    print("|---|---|---|---|---|")
    for sku, f in prods.items():
        colores = ", ".join(f"{c} {v['color']}"
                            for c, v in f["variantes"].items())
        precio = f"${f['precio']:g}" if f.get("precio") is not None else "—"
        marca = " (nuevo)" if sku in res["nuevas"] and antes else ""
        print(f"| {sku}{marca} | {f['nombre']} | {colores} | {precio} | "
              f"{_canales_txt(f)} |")

    sin = cat["sin_asociar"]
    print(f"\n## Sin asociar: {len(sin)}\n")
    if not sin:
        print("Nada pendiente.")
        return
    print("| Canal | Id | Qué es | Por qué | Sugerencia |")
    print("|---|---|---|---|---|")
    for s in sin:
        que = (s.get("titulo") or s.get("ml") or "")[:48]
        if s.get("color"):
            que += f" ({s['color']})"
        print(f"| {s['canal']} | {s['id']} | {que} | {s['motivo']} | "
              f"{s.get('sugerencia') or '—'} |")
    print("\nResuelve cada una con `asociar <id> <SKU|nuevo|ignorar>`.")


# -- estado ------------------------------------------------------------------

def _canales_reales() -> dict:
    from canales.amazon import CanalAmazon
    from canales.ml import CanalML
    from canales.shopify import CanalShopify
    return {"ml": CanalML(), "amazon": CanalAmazon(),
            "shopify": CanalShopify()}


def cmd_estado(args, canales=None):
    import tablero
    cat = catalogo.leer()
    if not cat["productos"]:
        raise SystemExit("El catálogo está vacío: corre `cargar` primero.")
    if args.sku and args.sku not in cat["productos"]:
        raise SystemExit(f"No hay ficha {args.sku}.")
    visto = privado.leer_json("visto.json") or {}
    t = tablero.armar(cat, canales or _canales_reales(),
                      visto.get("fotos") or {}, solo_canal=args.canal,
                      solo_sku=args.sku)
    visto["fotos"] = t["visto"]
    privado.guardar_json("visto.json", visto)
    _bitacora("estado", pendientes=len(t["diferencias"]),
              no_leidos=t["no_leidos"])
    if args.json:
        print(json.dumps(tablero.a_json(t), ensure_ascii=False, indent=1))
    else:
        print(tablero.markdown(t, cat))
    return t


def cmd_guardar_shopify(args):
    """Guarda la lectura de variantes que Claude hizo con el conector de
    Shopify (respuesta de `productVariants { nodes {...} }`), para que
    `estado` tenga columna Shopify sin claves."""
    with open(args.archivo, encoding="utf-8") as f:
        r = json.load(f)
    r = r.get("data", r)
    if isinstance(r, dict):
        nodos = (r.get("productVariants") or {}).get("nodes") \
            or r.get("nodes")
    else:
        nodos = r
    if not nodos:
        raise SystemExit("No encontré `productVariants.nodes` ni `nodes` en "
                         "el archivo.")
    privado.guardar_json("shopify_leido.json", {
        "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"), "origen": "conector",
        "nodos": nodos})
    print(f"Guardadas {len(nodos)} variantes de Shopify (vale 24 h).")


# -- aplicar -----------------------------------------------------------------

def cmd_aplicar(args, canales=None):
    """Ejecuta un plan ya aprobado con «sí» en el chat. `--ver` solo lo
    muestra."""
    import planes
    try:
        plan = planes.leer(args.plan)
    except planes.ErrorPlan as e:
        raise SystemExit(str(e))
    if args.ver:
        print(planes.resumen(plan))
        return plan
    try:
        plan = planes.aplicar(plan, canales or _canales_reales())
    except planes.ErrorPlan as e:
        raise SystemExit(f"No se aplicó: {e}")
    print(planes.reporte(plan))
    pend = planes.en_chat(plan)
    if pend:
        print("\n```json")
        print(json.dumps([{"#": n, "mutacion": m} for n, _, m in pend],
                         ensure_ascii=False, indent=1))
        print("```")
    return plan


def cmd_confirmar(args):
    import planes
    try:
        plan = planes.confirmar(planes.leer(args.plan), args.numero,
                                ok=args.fallo is None,
                                mensaje=args.fallo or "")
    except planes.ErrorPlan as e:
        raise SystemExit(str(e))
    print(planes.reporte(plan))


# -- asociar -----------------------------------------------------------------

def cmd_asociar(args):
    cat = catalogo.leer()
    try:
        texto = catalogo.asociar(cat, args.id, args.destino, args.color,
                                 duplicada=args.duplicada, nombre=args.nombre)
    except catalogo.ErrorAsociar as e:
        raise SystemExit(f"No se asoció: {e}")
    catalogo.guardar(cat)
    _bitacora("asociar", id=args.id, destino=args.destino, color=args.color)
    print(texto)
    print(f"Quedan {len(cat['sin_asociar'])} sin asociar.")


def main(argv=None):
    p = argparse.ArgumentParser(prog="multicanal.py", description=__doc__,
                                formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("cargar", help="arma o completa el catálogo maestro")
    c.add_argument("--json", action="store_true")
    c.set_defaults(fn=cmd_cargar)

    a = sub.add_parser("asociar", help="resuelve un «sin asociar»")
    a.add_argument("id", help="id del canal (MLM…, MLM…#var, SKU de Amazon…)")
    a.add_argument("destino", help="SKU de la ficha, «nuevo» o «ignorar»")
    a.add_argument("--color", help="color de la variante, si no se deduce")
    a.add_argument("--duplicada", action="store_true",
                   help="misma pieza que ya tiene publicación de ese color "
                        "(gemela, comparte stock)")
    a.add_argument("--nombre", help="nombre de la ficha nueva (con «nuevo»)")
    a.set_defaults(fn=cmd_asociar)

    e = sub.add_parser("estado", help="tablero producto × canal (solo lee)")
    e.add_argument("--canal", choices=("ml", "amazon", "shopify"))
    e.add_argument("--sku")
    e.add_argument("--json", action="store_true")
    e.set_defaults(fn=cmd_estado)

    g = sub.add_parser("guardar-shopify",
                       help="guarda una lectura de Shopify hecha con el conector")
    g.add_argument("archivo")
    g.set_defaults(fn=cmd_guardar_shopify)

    ap = sub.add_parser("aplicar", help="ejecuta un plan aprobado (escribe)")
    ap.add_argument("plan", help="id del plan o planes/<id>.json")
    ap.add_argument("--ver", action="store_true",
                    help="solo muestra el plan, no escribe")
    ap.set_defaults(fn=cmd_aplicar)

    cf = sub.add_parser("confirmar",
                        help="cierra un cambio que se corrió en el chat")
    cf.add_argument("plan")
    cf.add_argument("numero", type=int)
    cf.add_argument("--fallo", metavar="MOTIVO")
    cf.set_defaults(fn=cmd_confirmar)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
