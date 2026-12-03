# -*- coding: utf-8 -*-
"""Tablero de estado: producto × canal y lista de pendientes (Req. 2).

    t = armar(catalogo, {"ml": CanalML(), "amazon": CanalAmazon()}, visto)
    print(markdown(t, catalogo))

Lee los canales (solo lectura), compara cada publicación contra la ficha y
contra lo visto la vez anterior (`comparar.py`) y devuelve el `visto` nuevo
para guardarlo. Un canal que no responde no tumba el tablero: queda en
`no_leidos` con su motivo y su columna sale con «?».

Nada aquí escribe en un canal ni en disco.
"""

import time

import catalogo
import comparar
from canales.base import Foto

# Columnas del tablero, en orden. Instagram es contenido, no publicaciones
# con precio y stock: va en su propio registro (tarea 11).
CANALES = ("ml", "amazon", "shopify")
CORTO = {"ml": "ML", "amazon": "Amazon", "shopify": "Shopify"}


def _leer_canal(canal, ids: list[str]) -> tuple[dict | None, str]:
    """(fotos por id, motivo). fotos=None si el canal no se pudo leer."""
    try:
        ok, motivo = canal.disponible()
    except Exception as e:                           # noqa: BLE001
        ok, motivo = False, str(e)
    if not ok:
        return None, motivo or "no disponible"
    if not ids:
        return {}, ""
    try:
        return canal.leer(ids), ""
    except Exception as e:                           # noqa: BLE001
        return None, f"falló al leer: {str(e).splitlines()[0][:160]}"


def armar(cat: dict, canales: dict, visto: dict, *, solo_canal=None,
          solo_sku=None, ahora=None) -> dict:
    """Arma el tablero.

    Devuelve {celdas, diferencias, no_leidos, notas, visto}:
    - celdas[sku][canal] = {"estado": leido|falta|no_va|no_leido,
      "pubs": [{cod, id, foto}]}
    - diferencias: lista de `comparar.Diferencia` ya ordenada (pendientes)
    - visto: el `visto` de entrada con lo leído encima (para guardarlo)
    """
    ahora = ahora or time.strftime("%Y-%m-%dT%H:%M:%S")
    prods = {s: f for s, f in cat["productos"].items()
             if not solo_sku or s == solo_sku}
    nombres = [c for c in CANALES if c in canales
               and (not solo_canal or c == solo_canal)]

    leidas, no_leidos, notas = {}, {}, {}
    for c in nombres:
        ids = sorted({i for f in prods.values()
                      for _, i in catalogo.ids_de(f, c)})
        fotos, motivo = _leer_canal(canales[c], ids)
        if fotos is None:
            no_leidos[c] = motivo
        else:
            leidas[c] = fotos
            nota = getattr(canales[c], "nota", "")
            if nota:
                notas[c] = nota

    nuevo = {c: dict((visto.get(c) or {})) for c in set(visto) | set(leidas)}
    celdas, difs = {}, []
    for sku, f in prods.items():
        celdas[sku] = {}
        for c in nombres:
            celdas[sku][c] = _celda(sku, f, c, leidas, no_leidos, visto,
                                    nuevo, difs, ahora)
    return {"celdas": celdas, "diferencias": comparar.pendientes(difs),
            "no_leidos": no_leidos, "notas": notas, "visto": nuevo,
            "canales": nombres, "fecha": ahora}


def _celda(sku, f, c, leidas, no_leidos, visto, nuevo, difs, ahora) -> dict:
    esperado = comparar.esperado_para(f, c)
    pares = catalogo.ids_de(f, c)
    if esperado is None:
        return {"estado": "no_va", "pubs": []}
    if c in no_leidos:
        return {"estado": "no_leido", "pubs": []}

    pubs = []
    for cod, i in pares:
        foto = leidas[c].get(i) or Foto()
        previa = (visto.get(c) or {}).get(i)
        previa = Foto.de_dict(previa["foto"]) if previa else None
        pubs.append({"cod": cod, "id": i, "foto": foto})
        difs += comparar.comparar(esperado, foto, previa, canal=c,
                                  id_canal=i, sku=f"{sku}-{cod}")
        if foto.estado != "no_publicado":
            nuevo.setdefault(c, {})[i] = {"fecha": ahora,
                                         "foto": foto.a_dict()}

    # Variantes que la ficha tiene y este canal no: falta publicarlas. Si no
    # tiene ninguna, una sola línea por producto.
    con_pub = {cod for cod, _ in pares}
    if f.get("estado", "activo") == "activo" and not pares:
        difs.append(comparar.Diferencia("falta", "activo", "no_publicado",
                                        "ficha", canal=c, sku=sku))
    elif f.get("estado", "activo") == "activo":
        for cod in f.get("variantes", {}):
            if cod not in con_pub:
                difs.append(comparar.Diferencia(
                    "falta", "activo", "no_publicado", "ficha", canal=c,
                    sku=f"{sku}-{cod}"))
    return {"estado": "leido" if pares else "falta", "pubs": pubs}


# -- salida ------------------------------------------------------------------

def _pesos(p) -> str:
    return f"${p:g}"


def texto_celda(celda: dict) -> str:
    e = celda["estado"]
    if e == "no_va":
        return "no va"
    if e == "no_leido":
        return "?"
    if e == "falta":
        return "—"
    fotos = [p["foto"] for p in celda["pubs"]]
    act = sum(1 for x in fotos if x.estado == "activo")
    pau = sum(1 for x in fotos if x.estado in ("pausado", "borrador"))
    nada = sum(1 for x in fotos if x.estado == "no_publicado")
    partes = []
    estado = []
    if act:
        estado.append(f"{act} act")
    if pau:
        estado.append(f"{pau} pau")
    if nada:
        estado.append(f"{nada} no está")
    partes.append(", ".join(estado))
    precios = sorted({x.precio for x in fotos if x.precio is not None})
    if precios:
        partes.append(_pesos(precios[0]) if len(precios) == 1 else
                      f"{_pesos(precios[0])}–{_pesos(precios[-1])}")
    propio = [x.stock_propio for x in fotos if x.stock_propio is not None]
    full = sum(x.stock_full or 0 for x in fotos)
    if propio or full:
        st = str(sum(propio)) if propio else "–"
        if full:
            st += f" + {full} Full"
        partes.append(st)
    return " · ".join(partes)


_TITULO = {1: "Pierde ventas", 2: "Precio distinto", 3: "Falta publicar",
           4: "Texto o fotos distintos"}

_ORIGEN = {"ficha": "la ficha manda: aplicar",
           "canal": "cambió en el canal: ¿adoptar?",
           "desconocido": "primera lectura: ¿cuál vale?"}


def _linea(d, cat) -> str:
    if d.sku in cat["productos"]:                # el producto entero
        f, color = cat["productos"][d.sku], ""
    else:
        sku, cod = d.sku.rsplit("-", 1)
        f = cat["productos"].get(sku, {})
        color = (f.get("variantes", {}).get(cod) or {}).get("color", cod)
    quien = f"**{d.sku}** {f.get('nombre', '')} {color}".strip()
    donde = CORTO.get(d.canal, d.canal)
    ident = f" ({d.id_canal})" if d.id_canal else ""
    if d.campo == "falta":
        return f"- {quien}: no está en {donde}"
    if d.campo == "sin_stock":
        return f"- {quien}: activo en {donde}{ident} con 0 piezas"
    if d.campo == "estado":
        return (f"- {quien}: {d.en_canal} en {donde}{ident}, la ficha dice "
                f"{d.ficha}")
    if d.campo == "precio":
        return (f"- {quien}: {_pesos(d.en_canal)} en {donde}{ident}, ficha "
                f"{_pesos(d.ficha)} — {_ORIGEN[d.origen]}")
    return f"- {quien}: {d.campo} distinto en {donde}{ident} — {_ORIGEN[d.origen]}"


def markdown(t: dict, cat: dict) -> str:
    out = [f"## Tablero multicanal — {t['fecha'][:16].replace('T', ' ')}\n"]
    for c, motivo in t["no_leidos"].items():
        out.append(f"> {CORTO[c]} no se leyó: {motivo}")
    for c, nota in t["notas"].items():
        out.append(f"> {CORTO[c]}: {nota}")
    if t["no_leidos"] or t["notas"]:
        out.append("")

    cols = t["canales"]
    out.append("| SKU | Producto | " + " | ".join(CORTO[c] for c in cols)
               + " |")
    out.append("|---|---|" + "---|" * len(cols))
    for sku, fila in t["celdas"].items():
        f = cat["productos"][sku]
        out.append(f"| {sku} | {f['nombre']} | "
                   + " | ".join(texto_celda(fila[c]) for c in cols) + " |")
    out.append("\nCelda: publicaciones activas/pausadas · precio · piezas en "
               "casa + Full. «—» no está publicado, «?» no se leyó.")

    difs = t["diferencias"]
    out.append(f"\n## Pendientes: {len(difs)}\n")
    if not difs:
        out.append("Todo cuadra.")
    nivel = None
    for d in difs:
        if d.prioridad != nivel:
            nivel = d.prioridad
            n = sum(1 for x in difs if x.prioridad == nivel)
            out.append(f"\n### {_TITULO[nivel]} ({n})\n")
        out.append(_linea(d, cat))
    return "\n".join(out)


def a_json(t: dict) -> dict:
    return {
        "fecha": t["fecha"], "canales": t["canales"],
        "no_leidos": t["no_leidos"], "notas": t["notas"],
        "celdas": {sku: {c: {"estado": v["estado"],
                             "pubs": [{"cod": p["cod"], "id": p["id"],
                                       "foto": p["foto"].a_dict()}
                                      for p in v["pubs"]]}
                         for c, v in fila.items()}
                   for sku, fila in t["celdas"].items()},
        "pendientes": [d.a_dict() for d in t["diferencias"]],
    }
