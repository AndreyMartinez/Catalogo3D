# -*- coding: utf-8 -*-
"""Adaptador de Amazon México (SP-API).

Credenciales en `~/.catalogo3d/amazon_credenciales.json` (client_id,
client_secret, refresh_token, seller_id); nunca en el repo. El id de canal es
el SKU de Seller Central.

Savia Raíz vende con Easy Ship: la cantidad de la oferta (`DEFAULT`) es el
inventario propio. Un pedido `AFN` (FBA) no descuenta de casa.

Escritura (solo desde `planes.aplicar`): precio, título, descripción y
cantidad con `patchListingsItem`. El precio cambia solo `our_price` del
público general (`audience` ALL); mínimo, máximo y el precio B2B con sus
descuentos por volumen se conservan tal cual. Amazon no tiene «pausar»: se
pone la cantidad en 0.
"""

import copy

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .base import Canal, Cambio, Foto, Resultado, Venta, huella

BASE = "https://sellingpartnerapi-na.amazon.com"
LWA = "https://api.amazon.com/auth/o2/token"
MERCADO_MX = "A1AM78C64UM0Y8"
ESTADOS_VENTA = ("Unshipped", "PartiallyShipped", "Shipped")


class ErrorAmazon(Exception):
    pass


class ClienteSP:
    """SP-API mínimo con `urllib`: token LWA en memoria, reintento con espera
    en 429 y 5xx."""

    def __init__(self, ruta_cred: Path = None, intentos=3):
        self.ruta = Path(ruta_cred or Path.home() / ".catalogo3d"
                         / "amazon_credenciales.json")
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

    @property
    def seller(self) -> str:
        return self.cred["seller_id"]

    def token(self) -> str:
        if self._token and time.time() < self._expira - 60:
            return self._token
        datos = urllib.parse.urlencode({
            "grant_type": "refresh_token",
            "refresh_token": self.cred["refresh_token"],
            "client_id": self.cred["client_id"],
            "client_secret": self.cred["client_secret"]}).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(LWA, data=datos),
                                        timeout=30) as r:
                t = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise ErrorAmazon(f"token LWA -> {e.code}") from None
        self._token = t["access_token"]
        self._expira = time.time() + int(t.get("expires_in", 3600))
        return self._token

    def llamar(self, metodo: str, ruta: str, params: dict = None,
               cuerpo=None):
        url = BASE + ruta
        if params:
            url += "?" + urllib.parse.urlencode(params, doseq=True)
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        for intento in range(self.intentos):
            req = urllib.request.Request(url, data=datos, method=metodo,
                                         headers={
                                             "x-amz-access-token": self.token(),
                                             "content-type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=45) as r:
                    texto = r.read()
                    return json.loads(texto) if texto.strip() else {}
            except urllib.error.HTTPError as e:
                detalle = e.read().decode("utf-8", "replace")[:600]
                if (e.code == 429 or e.code >= 500) and \
                        intento < self.intentos - 1:
                    time.sleep(2 * (intento + 1))
                    continue
                err = ErrorAmazon(f"{metodo} {ruta} -> {e.code}: {detalle}")
                err.codigo = e.code
                raise err from None
        raise ErrorAmazon(f"{metodo} {ruta}: sin respuesta")


def _attr(attrs: dict, nombre: str):
    v = (attrs or {}).get(nombre) or []
    return v[0] if v else {}


def _precio(item: dict):
    oferta = _attr(item.get("attributes"), "purchasable_offer")
    for p in oferta.get("our_price") or []:
        for s in p.get("schedule") or []:
            if s.get("value_with_tax") is not None:
                return float(s["value_with_tax"])
    for o in item.get("offers") or []:
        if o.get("offerType") == "B2C" and o.get("price"):
            return float(o["price"]["amount"])
    return None


def _fotos(attrs: dict) -> list:
    nombres = ["main_product_image_locator"] + [
        f"other_product_image_locator_{i}" for i in range(1, 9)]
    return [_attr(attrs, n).get("media_location") for n in nombres
            if _attr(attrs, n).get("media_location")]


class CanalAmazon(Canal):

    nombre = "amazon"

    def __init__(self, cliente: ClienteSP = None, pausa_pedidos=2.0):
        self.sp = cliente or ClienteSP()
        self.pausa = pausa_pedidos

    def disponible(self):
        if not self.sp.ruta.exists():
            return False, "Amazon no se leyó: faltan credenciales"
        try:
            self.sp.token()
            return True, ""
        except Exception as e:
            return False, f"Amazon no se leyó: {str(e)[:160]}"

    def leer(self, ids):
        salida = {}
        for sku in ids:
            ruta = (f"/listings/2021-08-01/items/{self.sp.seller}/"
                    f"{urllib.parse.quote(sku, safe='')}")
            try:
                it = self.sp.llamar("GET", ruta, {
                    "marketplaceIds": MERCADO_MX,
                    "includedData": "summaries,attributes,offers,"
                                    "fulfillmentAvailability,issues"})
            except ErrorAmazon as e:
                if getattr(e, "codigo", None) == 404:
                    salida[sku] = Foto()
                    continue
                raise
            salida[sku] = self._foto(it)
        return salida

    def _foto(self, it: dict) -> Foto:
        resumen = (it.get("summaries") or [{}])[0]
        attrs = it.get("attributes") or {}
        estados = resumen.get("status") or []
        cantidad = None
        for fa in it.get("fulfillmentAvailability") or []:
            if fa.get("fulfillmentChannelCode") == "DEFAULT":
                cantidad = int(fa.get("quantity") or 0)
        desc = _attr(attrs, "product_description").get("value")
        return Foto(
            titulo=resumen.get("itemName"),
            precio=_precio(it),
            estado="activo" if "BUYABLE" in estados else "pausado",
            stock_propio=cantidad,
            stock_full=None,
            fotos=_fotos(attrs),
            huella_descripcion=huella(desc) if desc is not None else None,
            extra={"asin": resumen.get("asin"),
                   "estados_amazon": estados,
                   "problemas": len(it.get("issues") or []),
                   "tipo_producto": resumen.get("productType")})

    def ventas_desde(self, cursor):
        """Pedidos desde `cursor` (ISO; None = últimos 7 días). El cursor nuevo
        es el `LastUpdateDate` más reciente visto."""
        desde = cursor or time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 7 * 86400))
        ventas, nuevo, siguiente = [], cursor, None
        while True:
            params = ({"NextToken": siguiente} if siguiente else
                      {"MarketplaceIds": MERCADO_MX, "CreatedAfter": desde,
                       "OrderStatuses": ",".join(ESTADOS_VENTA)})
            if siguiente:
                params["MarketplaceIds"] = MERCADO_MX
            r = self.sp.llamar("GET", "/orders/v0/orders", params)
            p = r.get("payload") or {}
            for o in p.get("Orders") or []:
                pedido = o["AmazonOrderId"]
                time.sleep(self.pausa)
                items = self.sp.llamar(
                    "GET", f"/orders/v0/orders/{pedido}/orderItems")
                for li in (items.get("payload") or {}).get("OrderItems") or []:
                    ventas.append(Venta(
                        canal="amazon", pedido=pedido,
                        id_canal=li.get("SellerSKU"),
                        cantidad=int(li.get("QuantityOrdered") or 0),
                        fecha=o.get("PurchaseDate"),
                        desde_full=o.get("FulfillmentChannel") == "AFN"))
                nuevo = max(nuevo or "", o.get("PurchaseDate") or "") or nuevo
            siguiente = p.get("NextToken")
            if not siguiente:
                break
        return ventas, nuevo

    # -- escritura (tarea 7) -------------------------------------------------

    def _ruta(self, sku: str) -> str:
        return (f"/listings/2021-08-01/items/{self.sp.seller}/"
                f"{urllib.parse.quote(sku, safe='')}")

    def _crudo(self, sku: str) -> dict:
        return self.sp.llamar("GET", self._ruta(sku), {
            "marketplaceIds": MERCADO_MX,
            "includedData": "summaries,attributes,offers,"
                            "fulfillmentAvailability"})

    def respaldar(self, ids):
        return {sku: self._crudo(sku) for sku in ids}

    def aplicar(self, cambio: Cambio) -> Resultado:
        try:
            it = self._crudo(cambio.id_canal)
            tipo = (it.get("summaries") or [{}])[0].get("productType")
            parche = parche_de(cambio, it.get("attributes") or {})
            if isinstance(parche, Resultado):
                return parche
            r = self.sp.llamar("PATCH", self._ruta(cambio.id_canal),
                               {"marketplaceIds": MERCADO_MX},
                               {"productType": tipo, "patches": [parche]})
        except ErrorAmazon as e:
            return Resultado(False, str(e)[:300])
        problemas = [i for i in r.get("issues") or []
                     if i.get("severity") == "ERROR"]
        if r.get("status") != "ACCEPTED" or problemas:
            msg = "; ".join(i.get("message", "")[:120] for i in problemas)
            return Resultado(False, f"Amazon: {r.get('status')} {msg}".strip(),
                             crudo=r)
        return Resultado(True, f"aceptado ({r.get('submissionId')})",
                         crudo={"submissionId": r.get("submissionId")})


def _texto(valor) -> list:
    return [{"value": valor, "language_tag": "es_MX",
             "marketplace_id": MERCADO_MX}]


def parche_de(cambio: Cambio, attrs: dict):
    """El parche JSON de `patchListingsItem` para un cambio, o un
    `Resultado` de fallo si el campo no se puede escribir en Amazon."""
    v = cambio.despues
    if cambio.campo == "precio":
        ofertas = copy.deepcopy(attrs.get("purchasable_offer") or [])
        general = next((o for o in ofertas if o.get("audience") == "ALL"),
                       None)
        if general is None:
            general = {"currency": "MXN", "audience": "ALL",
                       "marketplace_id": MERCADO_MX}
            ofertas.insert(0, general)
        maximo = _attr({"m": general.get("maximum_seller_allowed_price")},
                       "m").get("schedule", [{}])[0].get("value_with_tax")
        if maximo is not None and float(v) > float(maximo):
            return Resultado(False, f"${v:g} pasa el máximo permitido en "
                             f"Amazon (${float(maximo):g})")
        general["our_price"] = [{"schedule": [{"value_with_tax": float(v)}]}]
        return {"op": "replace", "path": "/attributes/purchasable_offer",
                "value": ofertas}
    if cambio.campo == "titulo":
        return {"op": "replace", "path": "/attributes/item_name",
                "value": _texto(v)}
    if cambio.campo == "descripcion":
        return {"op": "replace", "path": "/attributes/product_description",
                "value": _texto(v)}
    if cambio.campo == "stock_propio":
        return {"op": "replace", "path": "/attributes/fulfillment_availability",
                "value": [{"fulfillment_channel_code": "DEFAULT",
                           "quantity": int(v)}]}
    if cambio.campo == "estado":
        return Resultado(False, "Amazon no tiene pausar: cambia el stock a 0")
    return Resultado(False, f"{cambio.campo} no se escribe en Amazon desde "
                     "aquí (fotos: Seller Central)")
