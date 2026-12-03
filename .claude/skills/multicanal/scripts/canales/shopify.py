# -*- coding: utf-8 -*-
"""Adaptador de Shopify (Admin GraphQL).

Autenticación: app del Dev Dashboard instalada en la tienda propia, con
*client credentials grant*. En `~/.catalogo3d/shopify_credenciales.json`
(600) van `tienda`, `client_id` y `client_secret`; el token se pide al vuelo
y dura 24 h. Nada de esto entra al repo.

Sin credenciales válidas el canal queda en **modo conector**: lee la última
lectura que Claude hizo con el conector del chat (`shopify_leido.json`, menos
de 24 h) y, al aplicar un plan, no escribe: devuelve la mutación GraphQL
lista (`Resultado.pendiente`) para que Claude la corra con el conector y
luego la confirme con `multicanal.py confirmar`.

El id de canal es el gid de la variante
(«gid://shopify/ProductVariant/…»); precio y stock son de la variante,
título, descripción, estado y fotos del producto.

Escritura: precio con `productVariantsBulkUpdate`; título, descripción y
estado (activo → ACTIVE, pausado → DRAFT) con `productUpdate`, que son del
producto entero, no de un color.
"""

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .base import Canal, Cambio, Foto, Resultado, Venta, huella

VERSION_API = "2026-10"
MARCADOR = "PEGA_AQUI"

ESTADO_SHOPIFY = {"ACTIVE": "activo", "DRAFT": "borrador",
                  "ARCHIVED": "pausado"}

_VARIANTES = """
query($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on ProductVariant {
      id title price inventoryQuantity
      inventoryItem { tracked }
      selectedOptions { name value }
      product {
        id title status descriptionHtml onlineStoreUrl
        media(first: 30) { nodes { id } }
      }
    }
  }
}"""

_PEDIDOS = """
query($q: String!, $cursor: String) {
  orders(first: 50, after: $cursor, query: $q, sortKey: CREATED_AT) {
    pageInfo { hasNextPage endCursor }
    nodes {
      name createdAt cancelledAt
      lineItems(first: 50) { nodes { quantity variant { id } } }
    }
  }
}"""


class ErrorShopify(Exception):
    pass


def texto_de_html(h: str | None) -> str:
    """Texto plano de una descripción HTML, para compararla por huella con
    las de ML y Amazon."""
    sin = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", h or "", flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", "", sin))


class ClienteShopify:

    def __init__(self, ruta_cred: Path = None, intentos=3):
        self.ruta = Path(ruta_cred or Path.home() / ".catalogo3d"
                         / "shopify_credenciales.json")
        self.intentos = intentos
        self._cred = None
        self._token = None
        self._expira = 0

    @property
    def cred(self) -> dict:
        if self._cred is None:
            with open(self.ruta, encoding="utf-8") as f:
                self._cred = json.load(f)
        return self._cred

    def configurado(self) -> bool:
        if not self.ruta.exists():
            return False
        c = self.cred
        return all(c.get(k) and MARCADOR not in str(c[k])
                   for k in ("tienda", "client_id", "client_secret"))

    def token(self) -> str:
        if self._token and time.time() < self._expira - 300:
            return self._token
        datos = urllib.parse.urlencode({
            "grant_type": "client_credentials",
            "client_id": self.cred["client_id"],
            "client_secret": self.cred["client_secret"]}).encode()
        url = f"https://{self.cred['tienda']}/admin/oauth/access_token"
        req = urllib.request.Request(url, data=datos, headers={
            "Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                t = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise ErrorShopify(f"token -> {e.code}: "
                               f"{e.read().decode('utf-8', 'replace')[:200]}"
                               ) from None
        self._token = t["access_token"]
        self._expira = time.time() + int(t.get("expires_in", 86399))
        return self._token

    def graphql(self, consulta: str, variables: dict = None) -> dict:
        url = (f"https://{self.cred['tienda']}/admin/api/{VERSION_API}"
               "/graphql.json")
        cuerpo = json.dumps({"query": consulta,
                             "variables": variables or {}}).encode()
        for intento in range(self.intentos):
            req = urllib.request.Request(url, data=cuerpo, method="POST",
                                         headers={
                                             "Content-Type": "application/json",
                                             "X-Shopify-Access-Token":
                                                 self.token()})
            try:
                with urllib.request.urlopen(req, timeout=45) as r:
                    res = json.loads(r.read())
            except urllib.error.HTTPError as e:
                if (e.code == 429 or e.code >= 500) and \
                        intento < self.intentos - 1:
                    time.sleep(2 * (intento + 1))
                    continue
                raise ErrorShopify(
                    f"GraphQL -> {e.code}: "
                    f"{e.read().decode('utf-8', 'replace')[:300]}") from None
            errores = res.get("errors")
            if errores:
                if any((x.get("extensions") or {}).get("code") == "THROTTLED"
                       for x in errores) and intento < self.intentos - 1:
                    time.sleep(2 * (intento + 1))
                    continue
                raise ErrorShopify(f"GraphQL: {json.dumps(errores)[:300]}")
            return res["data"]
        raise ErrorShopify("GraphQL: sin respuesta")


_PRECIO = """
mutation($productId: ID!, $variants: [ProductVariantsBulkInput!]!) {
  productVariantsBulkUpdate(productId: $productId, variants: $variants) {
    productVariants { id price }
    userErrors { field message }
  }
}"""

_PRODUCTO = """
mutation($product: ProductUpdateInput!) {
  productUpdate(product: $product) {
    product { id title status }
    userErrors { field message }
  }
}"""

ESTADO_A_SHOPIFY = {"activo": "ACTIVE", "pausado": "DRAFT"}


def html_de_texto(texto: str) -> str:
    """Texto plano → párrafos HTML (lo que guarda Shopify)."""
    parrafos = [p.strip() for p in re.split(r"\n\s*\n", texto or "")
                if p.strip()]
    return "".join("<p>" + html.escape(p).replace("\n", "<br>") + "</p>"
                   for p in parrafos)


def mutacion_de(cambio: Cambio, producto: str | None):
    """(consulta, variables) de GraphQL para un cambio, o un `Resultado` de
    fallo si no se puede escribir en Shopify."""
    v = cambio.despues
    if cambio.campo == "precio":
        if not producto:
            return Resultado(False, "no sé a qué producto pertenece la "
                             "variante: vuelve a leer Shopify")
        return _PRECIO, {"productId": producto, "variants": [
            {"id": cambio.id_canal, "price": f"{float(v):.2f}"}]}
    if cambio.campo == "titulo":
        campo = ("title", v)
    elif cambio.campo == "descripcion":
        campo = ("descriptionHtml", html_de_texto(v))
    elif cambio.campo == "estado":
        campo = ("status", ESTADO_A_SHOPIFY.get(v))
    else:
        campo = None
    if campo is None or campo[1] is None:
        return Resultado(False, f"{cambio.campo} no se escribe en Shopify "
                         "desde aquí")
    if not producto:
        return Resultado(False, "no sé a qué producto pertenece la variante")
    return _PRODUCTO, {"product": {"id": producto, campo[0]: campo[1]}}


LEIDO_CONECTOR = "shopify_leido.json"
VIGENCIA_CONECTOR = 24 * 3600


class CanalShopify(Canal):
    """Con claves lee la API. Sin claves («modo conector») lee la última
    lectura que Claude hizo con el conector del chat y guardó en
    `shopify_leido.json` ({fecha, origen, nodos}), si tiene menos de 24 h.
    Esa lectura trae precio, estado y stock, no fotos ni descripción."""

    nombre = "shopify"

    def __init__(self, cliente: ClienteShopify = None, leido: dict = None):
        self.cli = cliente or ClienteShopify()
        self._leido = leido
        self.nota = ""
        self._producto: dict[str, str] = {}     # variante → producto

    def _lectura_conector(self) -> dict | None:
        d = self._leido
        if d is None:
            import privado
            d = privado.leer_json(LEIDO_CONECTOR)
        if not d or not d.get("nodos"):
            return None
        try:
            t = time.mktime(time.strptime(d["fecha"][:19],
                                          "%Y-%m-%dT%H:%M:%S"))
        except (KeyError, ValueError):
            return None
        if time.time() - t > VIGENCIA_CONECTOR:
            return None
        return d

    def disponible(self):
        if not self.cli.configurado():
            d = self._lectura_conector()
            if d is None:
                return False, ("modo conector: sin lectura de hoy (pídele a "
                               "Claude que lea Shopify con el conector)")
            self.nota = (f"leído con el conector el "
                         f"{d['fecha'][:16].replace('T', ' ')}; sin fotos "
                         "ni descripción")
            return True, ""
        try:
            self.cli.token()
            return True, ""
        except Exception as e:
            return False, f"Shopify no se leyó: {str(e)[:160]}"

    def leer(self, ids):
        if not self.cli.configurado():
            d = self._lectura_conector() or {"nodos": []}
            por_id = {n["id"]: n for n in d["nodos"]}
            return {i: self._foto(por_id[i]) if i in por_id else Foto()
                    for i in ids}
        salida = {}
        for i in range(0, len(ids), 50):
            lote = ids[i:i + 50]
            datos = self.cli.graphql(_VARIANTES, {"ids": lote})
            for id_canal, nodo in zip(lote, datos.get("nodes") or []):
                salida[id_canal] = self._foto(nodo) if nodo else Foto()
        return salida

    def _foto(self, v: dict) -> Foto:
        p = v.get("product") or {}
        if v.get("id") and p.get("id"):
            self._producto[v["id"]] = p["id"]
        estado = ESTADO_SHOPIFY.get(p.get("status"), "pausado")
        rastreado = (v.get("inventoryItem") or {}).get("tracked")
        return Foto(
            titulo=p.get("title"),
            precio=float(v["price"]) if v.get("price") is not None else None,
            estado=estado,
            stock_propio=v.get("inventoryQuantity") if rastreado else None,
            stock_full=None,
            # Lo que la lectura no trajo queda en None (no se sabe), no en
            # vacío: así no parece un cambio la próxima vez.
            fotos=([m["id"] for m in p["media"].get("nodes") or []]
                   if p.get("media") is not None else None),
            huella_descripcion=(huella(texto_de_html(p["descriptionHtml"]))
                                if "descriptionHtml" in p else None),
            extra={"producto": p.get("id"),
                   "variante": v.get("title"),
                   "opciones": {o["name"]: o["value"]
                                for o in v.get("selectedOptions") or []},
                   "inventario_seguido": bool(rastreado),
                   "en_tienda_online": bool(p.get("onlineStoreUrl"))})

    def ventas_desde(self, cursor):
        """Pedidos no cancelados desde `cursor` (ISO; None = últimos 7 días)."""
        desde = cursor or time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 7 * 86400))
        ventas, nuevo, pagina = [], cursor, None
        while True:
            d = self.cli.graphql(_PEDIDOS, {"q": f"created_at:>='{desde}'",
                                            "cursor": pagina})["orders"]
            for o in d["nodes"]:
                if o.get("cancelledAt"):
                    continue
                for li in o["lineItems"]["nodes"]:
                    if not li.get("variant"):
                        continue
                    ventas.append(Venta(
                        canal="shopify", pedido=o["name"],
                        id_canal=li["variant"]["id"],
                        cantidad=int(li["quantity"]), fecha=o["createdAt"]))
                nuevo = max(nuevo or "", o["createdAt"]) or nuevo
            if not d["pageInfo"]["hasNextPage"]:
                break
            pagina = d["pageInfo"]["endCursor"]
        return ventas, nuevo

    # -- escritura (tarea 7) -------------------------------------------------

    def respaldar(self, ids):
        if not self.cli.configurado():
            d = self._lectura_conector() or {"nodos": [], "fecha": None}
            por_id = {n["id"]: n for n in d["nodos"]}
            faltan = [i for i in ids if i not in por_id]
            if faltan:
                raise RuntimeError(f"sin lectura del conector para {faltan}")
            return {"origen": "conector", "fecha": d["fecha"],
                    "variantes": {i: por_id[i] for i in ids}}
        datos = self.cli.graphql(_VARIANTES, {"ids": list(ids)})
        return {"origen": "api", "variantes": dict(zip(ids, datos.get(
            "nodes") or []))}

    def aplicar(self, cambio: Cambio) -> Resultado:
        mut = mutacion_de(cambio, self._producto.get(cambio.id_canal))
        if isinstance(mut, Resultado):
            return mut
        consulta, variables = mut
        if not self.cli.configurado():
            return Resultado(False, "listo para correr con el conector",
                             crudo={"query": consulta.strip(),
                                    "variables": variables},
                             pendiente=True)
        try:
            datos = self.cli.graphql(consulta, variables)
        except ErrorShopify as e:
            return Resultado(False, str(e)[:300])
        cuerpo = next(iter(datos.values()), {}) or {}
        errores = cuerpo.get("userErrors") or []
        if errores:
            return Resultado(False, "; ".join(e.get("message", "")
                                              for e in errores)[:300])
        return Resultado(True, "ok")
