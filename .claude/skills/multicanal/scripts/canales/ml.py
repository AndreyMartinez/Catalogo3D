# -*- coding: utf-8 -*-
"""Adaptador de MercadoLibre.

Reusa el cliente de `colecta-full/scripts/ml_api.py` (token en
`~/.catalogo3d/`). Un id de canal es el id de la publicación
(«MLM6674992760») o, si la publicación tiene variantes, «MLM…#<variation_id>».

Stock: cada publicación (o variante) tiene un user product con hasta dos
orígenes: `meli_facility` (bodega de Full, solo lectura) y `seller_warehouse`
(el depósito propio = las piezas en casa).

Ventas: una venta cuyo envío es `fulfillment` salió de Full y no descuenta del
inventario propio.

Escritura (solo desde `planes.aplicar`, después del «sí»): precio, título,
descripción, fotos (publicación sin variantes), pausar/activar y stock del
depósito propio (`PUT /user-products/{up}/stock/type/seller_warehouse` con el
`x-version` del GET). Full no se toca: lo surte la colecta.
"""

import sys
import time
from pathlib import Path

from .base import Canal, Cambio, Foto, Resultado, Venta, huella

_SCRIPTS_ML = (Path(__file__).resolve().parents[3] / "colecta-full"
               / "scripts")
if str(_SCRIPTS_ML) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ML))

ESTADO_ML = {
    "active": "activo",
    "paused": "pausado",
    "under_review": "pausado",
    "inactive": "pausado",
    "closed": "no_publicado",
}

ESTADO_A_ML = {"activo": "active", "pausado": "paused"}

ORIGEN_FULL = "meli_facility"
ORIGEN_PROPIO = ("seller_warehouse", "selling_address")


def separar(id_canal: str) -> tuple[str, str | None]:
    """«MLM1#99» → («MLM1», «99»); «MLM1» → («MLM1», None)."""
    item, _, var = id_canal.partition("#")
    return item, (var or None)


NOMBRES_COLOR = ("color", "tono", "color principal")


def _color(atributos) -> str | None:
    """El color de una publicación o variante. Casi siempre es el atributo
    `COLOR`; algunas variantes lo traen con otro nombre («Tono»)."""
    atributos = atributos or []
    for a in atributos:
        if a.get("id") == "COLOR":
            return a.get("value_name")
    for a in atributos:
        if (a.get("name") or "").strip().lower() in NOMBRES_COLOR:
            return a.get("value_name")
    return None


class CanalML(Canal):

    nombre = "ml"

    def __init__(self, api=None, pausa=0.15):
        if api is None:
            import ml_api as api
        self.api = api
        self.pausa = pausa
        self._seller = None

    # -- utilidades --------------------------------------------------------

    def seller(self) -> int:
        if self._seller is None:
            self._seller = self.api.pedir("/users/me")["id"]
        return self._seller

    def _items(self, ids: list[str]) -> dict:
        """Publicaciones por id. Usa la consulta de 20 en 20 mientras ML la
        permita; desde 12-2026 la responde con 403 «ResourceDeprecated», y
        entonces se piden una por una."""
        salida = {}
        if not getattr(self, "_uno_por_uno", False):
            try:
                for i in range(0, len(ids), 20):
                    r = self.api.pedir("/items",
                                       {"ids": ",".join(ids[i:i + 20])})
                    for e in r:
                        if e.get("code") == 200 and e.get("body"):
                            salida[e["body"]["id"]] = e["body"]
                    time.sleep(self.pausa)
                return salida
            except self.api.ErrorML:
                self._uno_por_uno = True
        for item_id in ids:
            if item_id in salida:
                continue
            try:
                salida[item_id] = self.api.pedir(f"/items/{item_id}")
            except self.api.ErrorML:
                pass                              # no existe o no es nuestra
            time.sleep(self.pausa)
        return salida

    def _stock(self, user_product_id) -> tuple[int | None, int | None]:
        if not user_product_id:
            return None, None
        try:
            s = self.api.pedir(f"/user-products/{user_product_id}/stock")
        except self.api.ErrorML:
            return None, None
        propio = full = None
        for loc in s.get("locations") or []:
            q = int(loc.get("quantity") or 0)
            if loc.get("type") == ORIGEN_FULL:
                full = (full or 0) + q
            elif loc.get("type") in ORIGEN_PROPIO:
                propio = (propio or 0) + q
        return propio, full

    def _descripcion(self, item_id) -> str | None:
        try:
            return self.api.pedir(f"/items/{item_id}/description").get(
                "plain_text")
        except self.api.ErrorML:
            return None

    # -- interfaz ----------------------------------------------------------

    def disponible(self):
        try:
            self.seller()
            return True, ""
        except Exception as e:                       # token, red, permisos
            return False, f"ML no se leyó: {str(e).splitlines()[0][:160]}"

    def listar(self, estados=("active", "paused")) -> list[str]:
        """Ids de las publicaciones del vendedor en esos estados (para la carga
        inicial)."""
        ids = []
        for estado in estados:
            offset = 0
            while True:
                r = self.api.pedir(f"/users/{self.seller()}/items/search",
                                   {"status": estado, "limit": 100,
                                    "offset": offset})
                ids += r.get("results") or []
                offset += 100
                if offset >= int((r.get("paging") or {}).get("total") or 0):
                    break
        return ids

    def leer(self, ids):
        por_item = {}
        for i in ids:
            item, var = separar(i)
            por_item.setdefault(item, []).append((i, var))
        items = self._items(list(por_item))
        salida = {}
        for item_id, pedidos in por_item.items():
            it = items.get(item_id)
            desc = self._descripcion(item_id) if it else None
            for id_canal, var in pedidos:
                if it is None:
                    salida[id_canal] = Foto()
                    continue
                salida[id_canal] = self._foto(it, var, desc)
        return salida

    def _foto(self, it: dict, var: str | None, desc: str | None) -> Foto:
        precio, up, color = it.get("price"), it.get("user_product_id"), \
            _color(it.get("attributes"))
        fotos = [p.get("id") for p in it.get("pictures") or []]
        if var is not None:
            v = next((v for v in it.get("variations") or []
                      if str(v.get("id")) == str(var)), None)
            if v is None:
                return Foto()
            precio = v.get("price", precio)
            up = v.get("user_product_id") or up
            color = _color(v.get("attribute_combinations")) or color
            ids_v = v.get("picture_ids")
            if ids_v:
                fotos = list(ids_v)
        propio, full = self._stock(up)
        envio = it.get("shipping") or {}
        return Foto(
            titulo=it.get("title"),
            precio=precio,
            estado=ESTADO_ML.get(it.get("status"), "pausado"),
            stock_propio=propio,
            stock_full=full,
            fotos=fotos,
            huella_descripcion=huella(desc) if desc is not None else None,
            extra={"estado_ml": it.get("status"),
                   "sub_status": it.get("sub_status") or [],
                   "logistic_type": envio.get("logistic_type"),
                   "user_product_id": up,
                   "color": color,
                   "family_name": it.get("family_name"),
                   "categoria": it.get("category_id"),
                   "disponible": it.get("available_quantity"),
                   "permalink": it.get("permalink")})

    def ventas_desde(self, cursor):
        """Pedidos pagados desde `cursor` (ISO de `date_created`; None = últimos
        7 días). El cursor nuevo es la fecha del pedido más reciente visto.
        Un mismo pedido puede volver a salir en el borde: quien descuenta debe
        llevar la cuenta de pedidos ya contados."""
        if cursor is None:
            desde = time.strftime("%Y-%m-%dT%H:%M:%S.000-00:00",
                                  time.gmtime(time.time() - 7 * 86400))
        else:
            desde = cursor
        ventas, nuevo, offset = [], cursor, 0
        envios = {}
        while True:
            r = self.api.pedir("/orders/search", {
                "seller": self.seller(), "order.status": "paid",
                "order.date_created.from": desde, "sort": "date_asc",
                "offset": offset, "limit": 50})
            lote = r.get("results") or []
            for o in lote:
                envio_id = (o.get("shipping") or {}).get("id")
                if envio_id and envio_id not in envios:
                    try:
                        envios[envio_id] = self.api.pedir(
                            f"/shipments/{envio_id}").get("logistic_type")
                    except self.api.ErrorML:
                        envios[envio_id] = None
                full = envios.get(envio_id) == "fulfillment"
                for li in o.get("order_items") or []:
                    item = li.get("item") or {}
                    var = item.get("variation_id")
                    ventas.append(Venta(
                        canal="ml", pedido=str(o["id"]),
                        id_canal=(f"{item.get('id')}#{var}" if var
                                  else item.get("id")),
                        cantidad=int(li.get("quantity") or 0),
                        fecha=o.get("date_created"), desde_full=full,
                        variacion=str(var) if var else None))
                nuevo = max(nuevo or "", o.get("date_created") or "") or nuevo
            offset += 50
            if not lote or offset >= int((r.get("paging") or {}).get("total")
                                         or 0):
                break
            time.sleep(self.pausa)
        return ventas, nuevo

    # -- escritura (tarea 7) -------------------------------------------------

    def _up_de(self, item_id: str, var: str | None) -> str | None:
        it = self.api.pedir(f"/items/{item_id}")
        if var is None:
            return it.get("user_product_id")
        for v in it.get("variations") or []:
            if str(v.get("id")) == str(var):
                return v.get("user_product_id") or it.get("user_product_id")
        return None

    def respaldar(self, ids):
        """Publicación cruda, descripción y stock por origen, tal como los da
        ML, para poder regresar a mano lo que se cambió."""
        salida = {}
        for id_canal in ids:
            item_id, var = separar(id_canal)
            it = self.api.pedir(f"/items/{item_id}")
            up = it.get("user_product_id")
            if var is not None:
                v = next((v for v in it.get("variations") or []
                          if str(v.get("id")) == str(var)), {})
                up = v.get("user_product_id") or up
            try:
                stock = self.api.pedir(f"/user-products/{up}/stock") \
                    if up else None
            except self.api.ErrorML:
                stock = None
            salida[id_canal] = {"item": it,
                                "descripcion": self._descripcion(item_id),
                                "stock": stock}
        return salida

    def aplicar(self, cambio: Cambio) -> Resultado:
        item_id, var = separar(cambio.id_canal)
        v = cambio.despues
        try:
            if cambio.campo == "precio":
                cuerpo = ({"price": v} if var is None else
                          {"variations": [{"id": int(var), "price": v}]})
                r = self.api.enviar("PUT", f"/items/{item_id}", cuerpo)
            elif cambio.campo == "titulo":
                r = self.api.enviar("PUT", f"/items/{item_id}", {"title": v})
            elif cambio.campo == "descripcion":
                r = self.api.enviar("PUT", f"/items/{item_id}/description",
                                    {"plain_text": v})
            elif cambio.campo == "fotos":
                if var is not None:
                    return Resultado(False, "fotos por variante: hazlo a mano "
                                     "en ML")
                r = self.api.enviar("PUT", f"/items/{item_id}", {
                    "pictures": [{"id": i} for i in v]})
            elif cambio.campo == "estado":
                r = self.api.enviar("PUT", f"/items/{item_id}",
                                    {"status": ESTADO_A_ML[v]})
            elif cambio.campo == "stock_propio":
                r = self._poner_deposito(item_id, var, int(v))
            else:
                return Resultado(False, f"{cambio.campo} no aplica en ML")
        except self.api.ErrorML as e:
            return Resultado(False, str(e).splitlines()[-1].strip()[:300])
        return Resultado(True, "ok", crudo=_recorte(r))

    def _poner_deposito(self, item_id, var, cantidad):
        up = self._up_de(item_id, var)
        if not up:
            raise self.api.ErrorML(f"{item_id}: sin user product")
        stock, cab = self.api.pedir_con_encabezados(
            f"/user-products/{up}/stock")
        loc = next((l for l in stock.get("locations") or []
                    if l.get("type") in ORIGEN_PROPIO), None)
        if loc is None:
            raise self.api.ErrorML(f"{item_id}: sin depósito propio")
        version = {k.lower(): v for k, v in cab.items()}.get("x-version")
        cuerpo = {"locations": [{"store_id": loc.get("store_id"),
                                 "network_node_id": loc.get("network_node_id"),
                                 "quantity": cantidad}]}
        return self.api.enviar(
            "PUT", f"/user-products/{up}/stock/type/{loc['type']}", cuerpo,
            encabezados={"x-version": str(version)} if version else None)


def _recorte(r) -> dict:
    """Lo útil de la respuesta para el plan (no la publicación entera)."""
    if not isinstance(r, dict):
        return {}
    return {k: r[k] for k in ("id", "price", "title", "status",
                              "available_quantity") if k in r}
