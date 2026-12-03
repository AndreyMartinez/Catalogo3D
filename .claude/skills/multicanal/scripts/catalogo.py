# -*- coding: utf-8 -*-
"""Catálogo maestro: una ficha por producto con sus variantes de color y el
id de cada canal (`~/.catalogo3d/multicanal/catalogo.json`, 600).

La carga inicial (`cargar`) no toca ningún canal. Junta tres fuentes que ya
existen y las agrupa así, de lo más seguro a lo menos:

1. **El mapa de Shopify** (`shopify_productos.json`): cada producto lista sus
   colores y la publicación de ML de cada uno. Es la agrupación que ya hizo
   una persona, y manda.
2. **La familia de ML** (`family_name`): una publicación que no está en el
   mapa se suma a la ficha cuyas publicaciones comparten familia, solo si trae
   un color que la ficha no tiene. Si el color ya está, o la familia aparece
   en dos fichas, no se adivina: va a `sin_asociar`.
3. **Amazon** (`amazon/publicadas.json`): cada SKU de Seller Central dice de
   qué publicación de ML salió; se cuelga de la variante de esa publicación.

Lo que no casa queda en `sin_asociar` para resolverlo con `asociar`.

El SKU (`SR-<CAT>-<NNN>`, variante `SR-<CAT>-<NNN>-<COLOR>`) se asigna una
sola vez, por orden de alta en ML, y nunca se recalcula: una segunda carga
reconoce la ficha por sus ids de canal aunque cambien nombre o precio.

Todo lo de aquí es puro salvo `leer`/`guardar`; las pruebas lo usan sin red.
"""

import re
import time
import unicodedata
from collections import Counter

import privado

ARCHIVO = "catalogo.json"
VERSION = 1

CATEGORIAS = {"PC": "portacontroles", "PU": "portacubiertos",
              "CB": "cocina y baño", "DE": "decoración y otros"}

# Tipo de producto de Shopify → categoría.
_POR_TIPO = {"portacontroles": "PC", "portacubiertos": "PU", "cocina": "CB",
             "bano": "CB"}

COLORES = {"negro": "NEG", "gris": "GRI", "gris claro": "GCL",
           "gris oscuro": "GOS", "amarillo": "AMA", "morado": "MOR",
           "blanco": "BLA", "beige": "BEI", "azul": "AZU", "rojo": "ROJ",
           "verde": "VER", "rosa": "ROS", "cafe": "CAF", "naranja": "NAR",
           "dorado": "DOR", "plateado": "PLA"}

STOCK_INICIAL = {"modo": "sobre_pedido", "fijo": 2}

# Claves de `canales[canal]` que no son una variante.
_NO_VARIANTE = {"producto", "no_va", "fotos"}


# -- utilidades --------------------------------------------------------------

def normalizar(texto: str | None) -> str:
    """Minúsculas, sin acentos, sin lo que va entre paréntesis y con espacios
    sencillos: «Morado (brilla en la oscuridad)» → «morado»."""
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"\(.*?\)", " ", t)
    t = re.sub(r"[^a-z0-9/ ]+", " ", t)
    return " ".join(t.split())


def mismo_color(a: str | None, b: str | None) -> bool:
    """Igual normalizado, o igual la primera palabra cuando uno de los dos es
    de una sola palabra («Morado» ≈ «Morado luz/ azul en lo oscuro»)."""
    na, nb = normalizar(a), normalizar(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    pa, pb = na.split(), nb.split()
    return pa[0] == pb[0] and (len(pa) == 1 or len(pb) == 1)


def buscar_variante(variantes: dict, color: str | None) -> str | None:
    """Código de la variante de ese color: primero la coincidencia exacta
    («Gris claro» no se come a «Gris»), luego la aproximada si es única."""
    exactas = [c for c, v in variantes.items()
               if normalizar(v.get("color")) == normalizar(color)
               and normalizar(color)]
    if exactas:
        return exactas[0]
    aprox = [c for c, v in variantes.items()
             if mismo_color(v.get("color"), color)]
    return aprox[0] if len(aprox) == 1 else None


def codigo_color(color: str | None, usados=()) -> str:
    """Código de tres letras para la variante; si choca con uno ya usado en la
    misma ficha, se le agrega un número."""
    n = normalizar(color)
    base = COLORES.get(n) or COLORES.get(n.split()[0] if n else "") or \
        (re.sub(r"[^a-z]", "", n)[:3].upper() or "UNI")
    cod, i = base, 2
    while cod in usados:
        cod, i = f"{base}{i}", i + 1
    return cod


def categoria_de(tipo: str | None = None, titulo: str = "") -> str:
    if tipo:
        return _POR_TIPO.get(normalizar(tipo), "DE")
    t = normalizar(titulo)
    if re.search(r"fregadero|bano|cepillo|esponja|jabon|tocador", t):
        return "CB"
    if re.search(r"control(es)? remoto|portacontrol", t):
        return "PC"
    if re.search(r"cubierto", t):
        return "PU"
    return "DE"


def nombre_de_titulo(titulo: str) -> str:
    """Quita la cola comercial de un título de ML: «… Más Regalos Sorpresa»,
    «, Con Regalo …», «… Con Obsequio …»."""
    n = re.split(r"\s+m[aá]s\s+(regalo|obsequio)|,?\s+con\s+(regalo|obsequio)",
                 titulo or "", maxsplit=1, flags=re.I)[0]
    return n.strip(" ,.") or (titulo or "").strip()


def ids_de(ficha: dict, canal: str) -> list[tuple[str, str]]:
    """[(código de variante, id de canal)] de una ficha en un canal. Una
    variante puede tener publicaciones gemelas (`otras`): la misma pieza
    publicada dos veces; comparten stock y salen aquí con el mismo código."""
    salida = []
    for cod, v in (ficha.get("canales", {}).get(canal) or {}).items():
        if cod in _NO_VARIANTE or not isinstance(v, dict):
            continue
        i = v.get("id") or v.get("sku") or v.get("variante")
        if i:
            salida.append((cod, i))
        salida += [(cod, o) for o in v.get("otras") or []]
    return salida


def indice(catalogo: dict) -> dict:
    """(canal, id) → (SKU, código de variante). El producto de Shopify se
    indexa con código None."""
    idx = {}
    for sku, f in catalogo.get("productos", {}).items():
        for canal in ("ml", "amazon", "shopify"):
            for cod, i in ids_de(f, canal):
                idx[(canal, i)] = (sku, cod)
        prod = (f.get("canales", {}).get("shopify") or {}).get("producto")
        if prod:
            idx[("shopify", prod)] = (sku, None)
    return idx


def vacio() -> dict:
    return {"version": VERSION,
            "config": {"amazon": {"video": False}, "minimo_default": 2},
            "productos": {}, "sin_asociar": [], "ignorados": []}


def leer() -> dict:
    cat = privado.leer_json(ARCHIVO) or vacio()
    for k, v in vacio().items():
        cat.setdefault(k, v)
    return cat


def guardar(catalogo: dict) -> None:
    privado.guardar_json(ARCHIVO, catalogo)


# -- publicaciones de ML → unidades ------------------------------------------

def _color_attr(atributos) -> str | None:
    from canales.ml import _color
    return _color(atributos)


def unidades_ml(items: dict) -> list[dict]:
    """Cada publicación sin variantes, o cada variante, es una unidad:
    {id, item, color, precio, estado, familia, fecha, titulo, n_var}."""
    salida = []
    for item_id, it in items.items():
        base = dict(item=item_id, estado=it.get("status"),
                    familia=it.get("family_name"),
                    fecha=(it.get("date_created") or "")[:10],
                    titulo=it.get("title") or "")
        variaciones = it.get("variations") or []
        if not variaciones:
            salida.append(dict(base, id=item_id,
                               color=_color_attr(it.get("attributes")),
                               precio=it.get("price"), n_var=0))
            continue
        for v in variaciones:
            salida.append(dict(base, id=f"{item_id}#{v['id']}",
                               color=_color_attr(v.get("attribute_combinations")),
                               precio=v.get("price", it.get("price")),
                               n_var=len(variaciones)))
    return sorted(salida, key=lambda u: (u["fecha"], u["id"]))


# -- carga -------------------------------------------------------------------

class _Carga:

    def __init__(self, catalogo, unidades, shopify_mapa, amazon_mapa,
                 shopify_variantes, hoy):
        self.cat = catalogo
        self.uni = unidades
        self.por_item = {}
        for u in unidades:
            self.por_item.setdefault(u["item"], []).append(u)
        self.shopify = shopify_mapa or []
        self.amazon = amazon_mapa or {}
        self.sh_var = shopify_variantes or {}
        self.hoy = hoy
        self.idx = indice(catalogo)
        self.ignorados = set(catalogo.get("ignorados") or [])
        self.sin = []
        self.nuevas = []                 # SKU nuevos (provisionales hasta numerar)
        self.variantes_nuevas = []       # (sku, cod, canal, id)

    # utilidades

    def _dudoso(self, canal, id_, motivo, **extra):
        if id_ in self.ignorados:
            return
        if any(s["canal"] == canal and s["id"] == id_ for s in self.sin):
            return
        self.sin.append(dict(canal=canal, id=id_, motivo=motivo, **extra))

    def _dudoso_ml(self, u, motivo, **extra):
        self._dudoso("ml", u["id"], motivo, titulo=u["titulo"],
                     color=u["color"], precio=u["precio"], estado=u["estado"],
                     familia=u["familia"], fecha=u["fecha"], **extra)

    def _ficha_nueva(self, nombre, categoria, tmp):
        f = {"nombre": nombre, "categoria": categoria, "precio": None,
             "estado": "activo", "paquete": None, "costo": None,
             "fotos": [], "variantes": {},
             "canales": {"ml": {}, "amazon": {}, "shopify": {},
                         "instagram": {}},
             "ml_familias": [], "alta": self.hoy}
        self.cat["productos"][tmp] = f
        self.nuevas.append(tmp)
        return f

    def _variante(self, sku, color):
        """Código de la variante de ese color; la crea si no existe."""
        f = self.cat["productos"][sku]
        cod = buscar_variante(f["variantes"], color)
        if cod:
            return cod
        cod = codigo_color(color, f["variantes"])
        f["variantes"][cod] = {"color": color or "Único",
                               "stock": dict(STOCK_INICIAL)}
        return cod

    def _poner_ml(self, sku, cod, u):
        f = self.cat["productos"][sku]
        f["canales"]["ml"][cod] = {"id": u["id"]}
        if u["familia"] and u["familia"] not in f["ml_familias"]:
            f["ml_familias"].append(u["familia"])
        self.idx[("ml", u["id"])] = (sku, cod)
        self.variantes_nuevas.append((sku, cod, "ml", u["id"]))

    # pasos

    def desde_shopify(self):
        for p in self.shopify:
            gid = f"gid://shopify/Product/{p['shopify_id']}"
            sku = (self.idx.get(("shopify", gid)) or (None,))[0]
            if sku is None:
                # ¿Alguna de sus publicaciones ya está en una ficha?
                for mlm in (p.get("ml") or {}).values():
                    for u in self.por_item.get(mlm, []):
                        if ("ml", u["id"]) in self.idx:
                            sku = self.idx[("ml", u["id"])][0]
                            break
                    if sku:
                        break
            if sku is None:
                sku = f"_nueva{len(self.nuevas)}"
                self._ficha_nueva(p["titulo"], categoria_de(p.get("tipo")),
                                  sku)["precio"] = p.get("precio")
            f = self.cat["productos"][sku]
            sh = f["canales"].setdefault("shopify", {})
            sh["producto"] = gid
            self.idx[("shopify", gid)] = (sku, None)

            for color, mlm in (p.get("ml") or {}).items():
                cod = self._variante(sku, color)
                unidades = self.por_item.get(mlm)
                if not unidades:
                    self._dudoso("ml", mlm, f"Shopify la liga a {p['titulo']} "
                                 f"({color}), pero no está activa ni pausada "
                                 "en ML", titulo=p["titulo"], color=color,
                                 sugerencia=sku)
                    continue
                if unidades[0]["n_var"] == 0:
                    u = unidades[0]
                else:
                    cand = ([u for u in unidades
                             if normalizar(u["color"]) == normalizar(color)]
                            or [u for u in unidades
                                if mismo_color(u["color"], color)])
                    if len(cand) != 1:
                        for u in unidades:
                            if ("ml", u["id"]) not in self.idx:
                                self._dudoso_ml(
                                    u, f"Shopify dice {color} en {mlm}, pero "
                                    "sus variantes no tienen ese color",
                                    sugerencia=sku)
                        continue
                    u = cand[0]
                ya = self.idx.get(("ml", u["id"]))
                if ya and ya[0] != sku:
                    self._dudoso_ml(u, f"ya está en {ya[0]} y Shopify la pone "
                                    f"en {p['titulo']}", sugerencia=sku)
                    continue
                if not ya:
                    self._poner_ml(sku, cod, u)

            for v in self.sh_var.get(gid, []):
                cod = buscar_variante(f["variantes"], v.get("color"))
                if cod is None and len(f["variantes"]) == 1 and \
                        len(self.sh_var[gid]) == 1:
                    cod = next(iter(f["variantes"]))
                if cod is None:
                    self._dudoso("shopify", v["id"], f"variante {v.get('color')}"
                                 f" de {p['titulo']} sin color en la ficha",
                                 titulo=p["titulo"], color=v.get("color"),
                                 sugerencia=sku)
                    continue
                if ("shopify", v["id"]) not in self.idx:
                    sh[cod] = {"variante": v["id"]}
                    self.idx[("shopify", v["id"])] = (sku, cod)
                    self.variantes_nuevas.append((sku, cod, "shopify",
                                                  v["id"]))

    def _fichas_de_familia(self, familia):
        return sorted({s for s, f in self.cat["productos"].items()
                       if familia in f.get("ml_familias", [])})

    def desde_ml(self):
        resto = [u for u in self.uni if ("ml", u["id"]) not in self.idx
                 and u["id"] not in self.ignorados
                 and not any(s["id"] == u["id"] for s in self.sin)]

        # Una publicación con variantes de color repetido no se reparte sola.
        repetidas = set()
        for item, us in self.por_item.items():
            colores = Counter(normalizar(u["color"]) for u in us)
            if len(us) > 1 and (len(colores) < len(us) or "" in colores):
                repetidas.add(item)

        grupos = {}
        for u in resto:
            if u["item"] in self.ignorados:
                continue
            if u["item"] in repetidas:
                n = len(self.por_item[u["item"]])
                self._dudoso("ml", u["item"], f"sus {n} variantes no tienen "
                             "color o lo repiten", titulo=u["titulo"],
                             color=u["color"], precio=u["precio"],
                             estado=u["estado"], familia=u["familia"],
                             fecha=u["fecha"])
                continue
            fichas = self._fichas_de_familia(u["familia"]) if u["familia"] \
                else []
            if len(fichas) > 1:
                self._dudoso_ml(u, "su familia de ML está en varias fichas: "
                                + ", ".join(fichas))
                continue
            if fichas:
                sku = fichas[0]
                f = self.cat["productos"][sku]
                if buscar_variante(f["variantes"], u["color"]) in \
                        f["canales"]["ml"]:
                    self._dudoso_ml(u, f"misma familia que {sku} ({f['nombre']})"
                                    " y ese color ya tiene publicación",
                                    sugerencia=sku)
                    continue
                self._poner_ml(sku, self._variante(sku, u["color"]), u)
                continue
            grupos.setdefault(u["familia"] or u["item"], []).append(u)

        for clave, us in grupos.items():
            primero = us[0]
            sku = f"_nueva{len(self.nuevas)}"
            f = self._ficha_nueva(
                nombre_de_titulo(primero["familia"] or primero["titulo"]),
                categoria_de(titulo=primero["titulo"]), sku)
            for u in us:
                if buscar_variante(f["variantes"], u["color"]):
                    self._dudoso_ml(u, f"misma familia que {f['nombre']} y "
                                    "ese color ya tiene publicación",
                                    sugerencia=sku)
                    continue
                self._poner_ml(sku, self._variante(sku, u["color"]), u)

    def desde_amazon(self):
        for sku_amz, e in self.amazon.items():
            if e.get("retirado"):
                # Borrada en Amazon: sale de la ficha si ya estaba en ella.
                donde = self.idx.pop(("amazon", sku_amz), None)
                if donde:
                    sku, cod = donde
                    self.cat["productos"][sku]["canales"]["amazon"].pop(
                        cod, None)
                continue
            if ("amazon", sku_amz) in self.idx:
                continue
            mlm, var = e.get("mlm"), e.get("variacion")
            id_ml = f"{mlm}#{var}" if var else mlm
            destino = self.idx.get(("ml", id_ml))
            extra = dict(asin=e.get("asin"), precio=e.get("precio"),
                         ml=id_ml)
            if destino is None:
                us = self.por_item.get(mlm) or []
                motivo = ("la publicación de ML tiene variantes y Amazon no "
                          "dice cuál" if us and us[0]["n_var"] else
                          f"su publicación de ML ({id_ml}) no está en el "
                          "catálogo")
                self._dudoso("amazon", sku_amz, motivo, **extra)
                continue
            sku, cod = destino
            amz = self.cat["productos"][sku]["canales"]["amazon"]
            if cod in amz:
                self._dudoso("amazon", sku_amz, f"{sku}-{cod} ya tiene SKU de "
                             f"Amazon ({amz[cod]['sku']})", sugerencia=sku,
                             **extra)
                continue
            amz[cod] = {"sku": sku_amz, "asin": e.get("asin")}
            self.idx[("amazon", sku_amz)] = (sku, cod)
            self.variantes_nuevas.append((sku, cod, "amazon", sku_amz))

    def numerar(self):
        """Pone SKU definitivos a las fichas nuevas, por orden de alta en ML y
        siguiendo el último número de cada categoría."""
        prods = self.cat["productos"]
        ultimo = Counter()
        for sku in prods:
            m = re.match(r"SR-([A-Z]{2})-(\d{3})$", sku)
            if m:
                ultimo[m[1]] = max(ultimo[m[1]], int(m[2]))

        def fecha(tmp):
            fs = [u["fecha"] for _, i in ids_de(prods[tmp], "ml")
                  for u in self.uni if u["id"] == i]
            return min(fs) if fs else "9999"

        renombre = {}
        for tmp in sorted(self.nuevas, key=lambda t: (fecha(t), t)):
            f = prods.pop(tmp)
            cat = f["categoria"]
            ultimo[cat] += 1
            sku = f"SR-{cat}-{ultimo[cat]:03d}"
            prods[sku] = f
            renombre[tmp] = sku
        self.cat["productos"] = dict(sorted(prods.items()))
        for s in self.sin:
            if s.get("sugerencia") in renombre:
                s["sugerencia"] = renombre[s["sugerencia"]]
            for tmp, sku in renombre.items():
                s["motivo"] = re.sub(rf"\b{tmp}\b", sku, s["motivo"])
        self.nuevas = [renombre[t] for t in self.nuevas]
        self.variantes_nuevas = [(renombre.get(s, s), c, k, i)
                                 for s, c, k, i in self.variantes_nuevas]

    def completar(self):
        """Precio y estado de las fichas nuevas, desde ML: el precio más común
        entre sus variantes y activo si alguna publicación lo está."""
        precios = {u["id"]: u for u in self.uni}
        for sku in self.nuevas:
            f = self.cat["productos"][sku]
            us = [precios[i] for _, i in ids_de(f, "ml") if i in precios]
            activas = [u for u in us if u["estado"] == "active"] or us
            if activas:
                f["precio"] = Counter(u["precio"] for u in activas
                                      ).most_common(1)[0][0]
                f["estado"] = ("activo" if any(u["estado"] == "active"
                                               for u in us) else "pausado")


def cargar(catalogo: dict, items_ml: dict, shopify_mapa: list,
           amazon_mapa: dict, shopify_variantes: dict = None,
           hoy: str = None) -> dict:
    """Completa `catalogo` (en su lugar) y devuelve un resumen. No lee la red
    ni escribe archivos. Se puede correr las veces que sea: lo que ya está en
    una ficha no se mueve y los SKU no cambian."""
    c = _Carga(catalogo, unidades_ml(items_ml), shopify_mapa, amazon_mapa,
               shopify_variantes, hoy or time.strftime("%Y-%m-%d"))
    c.desde_shopify()
    c.desde_ml()
    c.desde_amazon()
    c.numerar()
    c.completar()
    catalogo["sin_asociar"] = c.sin
    return {"nuevas": c.nuevas, "variantes_nuevas": c.variantes_nuevas,
            "sin_asociar": len(c.sin)}


# -- asociar a mano ----------------------------------------------------------

class ErrorAsociar(Exception):
    pass


def asociar(catalogo: dict, id_canal: str, destino: str,
            color: str = None, hoy: str = None, duplicada: bool = False,
            nombre: str = None) -> str:
    """Resuelve un «sin asociar». `destino` es un SKU, «nuevo» (ficha nueva
    con esa sola publicación; `nombre` la bautiza) o «ignorar» (no vuelve a
    salir). `duplicada`: es la misma pieza que ya tiene publicación de ese
    color en ese canal; queda como gemela y comparte stock. Devuelve un texto
    con lo que hizo."""
    e = next((s for s in catalogo.get("sin_asociar", [])
              if s["id"] == id_canal), None)
    if e is None:
        raise ErrorAsociar(f"{id_canal} no está en «sin asociar»")
    prods = catalogo["productos"]

    if destino == "ignorar":
        catalogo.setdefault("ignorados", []).append(id_canal)
        catalogo["sin_asociar"].remove(e)
        return f"{id_canal} queda ignorada; no vuelve a salir en la carga."

    color = color or e.get("color")
    if destino == "nuevo":
        if e["canal"] == "shopify":
            raise ErrorAsociar("una variante de Shopify no abre ficha; "
                               "asóciala a una existente")
        if e["canal"] == "amazon" and not nombre:
            raise ErrorAsociar("para abrir ficha desde Amazon di el nombre "
                               "con --nombre")
        sug = prods.get(e.get("sugerencia") or "")
        cat = sug["categoria"] if sug else categoria_de(
            titulo=nombre or e.get("titulo", ""))
        n = max([int(m[1]) for s in prods
                 if (m := re.match(rf"SR-{cat}-(\d{{3}})$", s))] or [0]) + 1
        destino = f"SR-{cat}-{n:03d}"
        prods[destino] = {
            "nombre": nombre or nombre_de_titulo(e.get("familia")
                                                 or e.get("titulo")),
            "categoria": cat, "precio": e.get("precio"),
            "estado": "activo" if e.get("estado") == "active" else "pausado",
            "paquete": None, "costo": None, "fotos": [], "variantes": {},
            "canales": {"ml": {}, "amazon": {}, "shopify": {},
                        "instagram": {}},
            "ml_familias": [e["familia"]] if e.get("familia") else [],
            "alta": hoy or time.strftime("%Y-%m-%d")}
        catalogo["productos"] = dict(sorted(prods.items()))
        prods = catalogo["productos"]
    if destino not in prods:
        raise ErrorAsociar(f"no existe la ficha {destino}")
    f = prods[destino]

    cod = None
    if color:
        cod = buscar_variante(f["variantes"], color)
    elif len(f["variantes"]) == 1:
        cod = next(iter(f["variantes"]))
    if cod is None:
        if not color:
            raise ErrorAsociar(f"{destino} tiene varias variantes; di el "
                               "color con --color")
        cod = codigo_color(color, f["variantes"])
        f["variantes"][cod] = {"color": color, "stock": dict(STOCK_INICIAL)}

    canal = e["canal"]
    destino_canal = f["canales"].setdefault(canal, {})
    if cod in destino_canal and duplicada:
        destino_canal[cod].setdefault("otras", []).append(id_canal)
        catalogo["sin_asociar"].remove(e)
        return (f"{id_canal} → {destino}-{cod} ({f['nombre']}, {canal}), "
                "gemela: comparte stock con "
                f"{destino_canal[cod].get('id') or destino_canal[cod].get('sku')}.")
    if cod in destino_canal:
        ocupado = destino_canal[cod]
        raise ErrorAsociar(
            f"{destino}-{cod} ya tiene {canal}: "
            f"{ocupado.get('id') or ocupado.get('sku') or ocupado.get('variante')}"
            "; si es la misma pieza publicada dos veces, usa --duplicada")
    if canal == "ml":
        destino_canal[cod] = {"id": id_canal}
        if e.get("familia") and e["familia"] not in f.setdefault(
                "ml_familias", []):
            f["ml_familias"].append(e["familia"])
    elif canal == "amazon":
        destino_canal[cod] = {"sku": id_canal, "asin": e.get("asin")}
    else:
        destino_canal[cod] = {"variante": id_canal}
    catalogo["sin_asociar"].remove(e)
    return f"{id_canal} → {destino}-{cod} ({f['nombre']}, {canal})."
