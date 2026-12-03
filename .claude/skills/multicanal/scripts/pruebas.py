#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas de la sincronización multicanal. Solo biblioteca estándar.

    python3 .claude/skills/multicanal/scripts/pruebas.py

Corren en frío: sin red, sin tokens y sin tocar `~/.catalogo3d` de verdad.
Cada prueba apunta `HOME` a una carpeta temporal y usa el canal falso.
"""

import json
import os
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import privado                                          # noqa: E402
from canales.base import Cambio, Foto, Venta, huella     # noqa: E402
from canales.falso import CanalFalso                     # noqa: E402
import comparar                                          # noqa: E402


def _modo(ruta) -> int:
    return stat.S_IMODE(os.stat(ruta).st_mode)


class ConHomeTemporal(unittest.TestCase):
    """Base: cada prueba con su propio HOME vacío."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._home = os.environ.get("HOME")
        os.environ["HOME"] = self._tmp.name

    def tearDown(self):
        if self._home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self._home
        self._tmp.cleanup()


class Privado(ConHomeTemporal):

    def test_carpeta_en_home_con_700(self):
        c = privado.carpeta()
        self.assertEqual(c, Path(self._tmp.name) / ".catalogo3d" / "multicanal")
        self.assertEqual(_modo(c), 0o700)
        self.assertEqual(_modo(c.parent), 0o700)

    def test_guardar_y_leer_json_en_600(self):
        datos = {"producto": "Portacontroles Japandi", "precio": 219}
        ruta = privado.guardar_json("catalogo.json", datos)
        self.assertEqual(_modo(ruta), 0o600)
        self.assertEqual(privado.leer_json("catalogo.json"), datos)
        # Sin archivos temporales colgando.
        self.assertEqual([p.name for p in ruta.parent.iterdir()],
                         ["catalogo.json"])

    def test_subcarpetas_nacen_privadas(self):
        ruta = privado.guardar_json("planes/p1.json", {"x": 1})
        self.assertEqual(_modo(ruta), 0o600)
        self.assertEqual(_modo(ruta.parent), 0o700)

    def test_leer_lo_que_no_existe_da_defecto(self):
        self.assertIsNone(privado.leer_json("nada.json"))
        self.assertEqual(privado.leer_json("nada.json", {}), {})
        self.assertEqual(privado.leer_lineas("bitacora.jsonl"), [])

    def test_bitacora_agrega_lineas_en_600(self):
        privado.agregar_linea("bitacora.jsonl", {"n": 1, "txt": "ñandú"})
        ruta = privado.agregar_linea("bitacora.jsonl", {"n": 2})
        self.assertEqual(_modo(ruta), 0o600)
        self.assertEqual(privado.leer_lineas("bitacora.jsonl"),
                         [{"n": 1, "txt": "ñandú"}, {"n": 2}])

    def test_no_se_sale_de_la_carpeta_privada(self):
        with self.assertRaises(privado.ErrorPrivado):
            privado.guardar_json("../fuera.json", {})
        with self.assertRaises(privado.ErrorPrivado):
            privado.guardar_json(Path(self._tmp.name) / "fuera.json", {})

    def test_se_niega_a_escribir_dentro_de_un_repo(self):
        # Un HOME que cae dentro de un checkout de git.
        repo = Path(self._tmp.name) / "repo"
        (repo / ".git").mkdir(parents=True)
        os.environ["HOME"] = str(repo / "casa")
        (repo / "casa").mkdir()
        with self.assertRaises(privado.ErrorPrivado):
            privado.guardar_json("catalogo.json", {})
        with self.assertRaises(privado.ErrorPrivado):
            privado.agregar_linea("bitacora.jsonl", {})

    def test_el_repo_real_tampoco(self):
        este_repo = Path(__file__).resolve()
        with self.assertRaises(privado.ErrorPrivado):
            privado.resolver(este_repo.parent / "prueba.json")


class Base(unittest.TestCase):

    def test_huella_ignora_espacios_y_mayusculas(self):
        self.assertEqual(huella("Hola   Mundo\n"), huella("hola mundo"))
        self.assertNotEqual(huella("hola"), huella("adiós"))
        self.assertEqual(huella(None), huella(""))

    def test_foto_ida_y_vuelta(self):
        f = Foto(titulo="A", precio=219, estado="activo", fotos=["a", "b"])
        self.assertEqual(Foto.de_dict(json.loads(json.dumps(f.a_dict()))), f)

    def test_estado_desconocido_se_rechaza(self):
        with self.assertRaises(ValueError):
            Foto(estado="vendido")

    def test_no_existe_el_cambio_de_borrar(self):
        with self.assertRaises(ValueError):
            Cambio("ml", "MLM1", "SR-PC-001", "borrar", True, False)

    def test_cambio_ida_y_vuelta(self):
        c = Cambio("ml", "MLM1", "SR-PC-001", "precio", 219, 229)
        self.assertEqual(Cambio.de_dict(c.a_dict()), c)


class Falso(unittest.TestCase):

    def setUp(self):
        self.c = CanalFalso("ml", {
            "MLM1": Foto(titulo="Japandi", precio=219, estado="activo"),
        }, ventas=[
            Venta("ml", "P1", "MLM1", 1, "2026-12-01"),
            Venta("ml", "P2", "MLM1", 2, "2026-12-01", desde_full=True),
        ])

    def test_leer_copia_y_no_publicado(self):
        r = self.c.leer(["MLM1", "MLM9"])
        self.assertEqual(r["MLM1"].precio, 219)
        self.assertEqual(r["MLM9"].estado, "no_publicado")
        r["MLM1"].precio = 1
        self.assertEqual(self.c.fotos["MLM1"].precio, 219)

    def test_aplicar_y_fallar(self):
        ok = self.c.aplicar(Cambio("ml", "MLM1", "S", "precio", 219, 229))
        self.assertTrue(ok.ok)
        self.assertEqual(self.c.fotos["MLM1"].precio, 229)
        self.c.fallar.add("MLM1")
        mal = self.c.aplicar(Cambio("ml", "MLM1", "S", "precio", 229, 239))
        self.assertFalse(mal.ok)
        self.assertEqual(self.c.fotos["MLM1"].precio, 229)
        self.assertEqual(len(self.c.escrituras), 1)

    def test_caido(self):
        self.c.caido = True
        self.assertEqual(self.c.disponible()[0], False)
        with self.assertRaises(ConnectionError):
            self.c.leer(["MLM1"])

    def test_ventas_con_cursor(self):
        v, cur = self.c.ventas_desde(None)
        self.assertEqual([x.pedido for x in v], ["P1", "P2"])
        self.c.ventas.append(Venta("ml", "P3", "MLM1", 1, "2026-12-02"))
        v, cur = self.c.ventas_desde(cur)
        self.assertEqual([x.pedido for x in v], ["P3"])

    def test_respaldo(self):
        self.assertEqual(self.c.respaldar(["MLM1", "MLM9"])["MLM1"]["precio"],
                         219)


FICHA = {
    "nombre": "Portacontroles Japandi",
    "precio": 219,
    "titulo": "Portacontroles Japandi 3 Espacios",
    "descripcion": "Organizador minimalista.",
    "canales": {"ml": {}, "amazon": {}, "shopify": {}},
}


def _foto(**kw):
    base = dict(titulo="Portacontroles Japandi 3 Espacios", precio=219,
                estado="activo", stock_propio=2,
                huella_descripcion=huella("Organizador minimalista."))
    base.update(kw)
    return Foto(**base)


class Comparar(unittest.TestCase):

    def _difs(self, foto, visto, ficha=FICHA, canal="ml"):
        return comparar.comparar(comparar.esperado_para(ficha, canal), foto,
                                 visto, canal=canal, id_canal="X", sku="S")

    # Las cuatro filas de la tabla de origen.

    def test_iguales_no_da_nada(self):
        self.assertEqual(self._difs(_foto(), _foto()), [])

    def test_cambio_en_el_canal(self):
        # Antes ML tenía 219 (igual a la ficha); ahora tiene 229 → lo subieron
        # en ML.
        d, = self._difs(_foto(precio=229), _foto(precio=219))
        self.assertEqual((d.campo, d.ficha, d.en_canal, d.origen),
                         ("precio", 219.0, 229, "canal"))

    def test_cambio_en_la_ficha(self):
        # ML sigue en 219 como la última vez; la ficha ya dice 229.
        ficha = dict(FICHA, precio=229)
        d, = self._difs(_foto(), _foto(), ficha)
        self.assertEqual((d.campo, d.origen), ("precio", "ficha"))

    def test_sin_visto_es_desconocido(self):
        d, = self._difs(_foto(precio=229), None)
        self.assertEqual(d.origen, "desconocido")

    def test_campo_nuevo_en_visto_es_desconocido(self):
        d, = self._difs(_foto(titulo="Otro"), _foto(titulo=None))
        self.assertEqual((d.campo, d.origen), ("titulo", "desconocido"))

    # Valores por canal y canales que no van.

    def test_precio_por_canal_a_proposito(self):
        ficha = dict(FICHA, precio_canal={"amazon": 249})
        self.assertEqual(self._difs(_foto(precio=249), _foto(precio=249),
                                    ficha, "amazon"), [])
        # En ML sigue mandando el precio general.
        d, = self._difs(_foto(precio=249), _foto(precio=249), ficha, "ml")
        self.assertEqual(d.ficha, 219.0)

    def test_titulo_por_canal(self):
        ficha = dict(FICHA, titulo_canal={"amazon": "Savia Raíz – Japandi"})
        self.assertEqual(self._difs(_foto(titulo="Savia Raíz – Japandi"),
                                    None, ficha, "amazon"), [])

    def test_no_va_no_genera_pendiente(self):
        ficha = dict(FICHA, canales={"amazon": {"no_va": True}})
        self.assertIsNone(comparar.esperado_para(ficha, "amazon"))
        self.assertEqual(self._difs(Foto(), None, ficha, "amazon"), [])

    def test_falta_en_el_canal(self):
        d, = self._difs(Foto(), None)
        self.assertEqual((d.campo, d.origen), ("falta", "ficha"))

    def test_lo_que_la_ficha_no_sabe_no_se_compara(self):
        ficha = {"precio": 219, "canales": {"ml": {}}}
        self.assertEqual(self._difs(_foto(titulo="Lo que sea"), None, ficha),
                         [])

    def test_descripcion_por_huella(self):
        d, = self._difs(_foto(huella_descripcion=huella("otra")),
                        _foto(huella_descripcion=huella("otra")))
        self.assertEqual((d.campo, d.origen), ("descripcion", "ficha"))

    def test_fotos_solo_si_la_ficha_las_registra(self):
        self.assertEqual(self._difs(_foto(fotos=["a"]), None), [])
        ficha = dict(FICHA, canales={"ml": {"fotos": ["a", "b"]}})
        d, = self._difs(_foto(fotos=["b", "a"]), _foto(fotos=["a", "b"]),
                        ficha)
        self.assertEqual((d.campo, d.origen), ("fotos", "canal"))

    def test_precio_con_centavos_de_redondeo(self):
        self.assertEqual(self._difs(_foto(precio=219.001), _foto()), [])

    def test_sin_stock(self):
        d, = self._difs(_foto(stock_propio=0), _foto())
        self.assertEqual(d.campo, "sin_stock")
        # Con piezas en Full no falta nada.
        self.assertEqual(self._difs(_foto(stock_propio=0, stock_full=4),
                                    _foto()), [])
        # Pausado sin stock no es «pierde ventas por stock».
        d, = self._difs(_foto(stock_propio=0, estado="pausado"), _foto())
        self.assertEqual(d.campo, "estado")

    def test_orden_de_pendientes(self):
        D = comparar.Diferencia
        lista = [D("titulo", "a", "b", "ficha", sku="S1"),
                 D("falta", "activo", "no_publicado", "ficha", sku="S1"),
                 D("precio", 219, 229, "canal", sku="S2"),
                 D("sin_stock", None, 0, "canal", sku="S3"),
                 D("estado", "activo", "pausado", "canal", sku="S1")]
        orden = [d.campo for d in comparar.pendientes(lista)]
        self.assertEqual(orden, ["estado", "sin_stock", "precio", "falta",
                                 "titulo"])


class APIMLFalsa:
    """Responde rutas de ML desde un diccionario, sin red."""

    class ErrorML(Exception):
        pass

    def __init__(self, rutas):
        self.rutas = rutas
        self.envios = []             # (metodo, ruta, cuerpo, encabezados)
        self.fallar_envio = None     # texto del error en el próximo envío

    def enviar(self, metodo, ruta, cuerpo=None, encabezados=None):
        if self.fallar_envio:
            raise self.ErrorML(f"{metodo} {ruta}\n  -> 400: "
                               f"{self.fallar_envio}")
        self.envios.append((metodo, ruta, cuerpo, encabezados))
        return {"id": ruta.split("/")[2], "status": "active"}

    def pedir_con_encabezados(self, ruta, params=None):
        return self.pedir(ruta, params), {"X-Version": "7"}

    def pedir(self, ruta, params=None):
        if ruta == "/items":
            return [{"code": 200, "body": self.rutas[f"/items/{i}"]}
                    for i in params["ids"].split(",")
                    if f"/items/{i}" in self.rutas]
        if ruta not in self.rutas:
            raise self.ErrorML(ruta)
        return self.rutas[ruta]


class AdaptadorML(unittest.TestCase):

    def setUp(self):
        from canales.ml import CanalML
        item = {
            "id": "MLM1", "title": "Portacontroles", "price": 199,
            "status": "active", "user_product_id": "UP1",
            "pictures": [{"id": "p1"}, {"id": "p2"}],
            "attributes": [{"id": "COLOR", "value_name": "Negro"}],
            "shipping": {"logistic_type": "fulfillment"},
            "variations": [{"id": 77, "price": 209, "user_product_id": "UP2",
                            "picture_ids": ["p2"],
                            "attribute_combinations": [
                                {"id": "COLOR", "value_name": "Gris"}]}]}
        self.api = APIMLFalsa({
            "/users/me": {"id": 5},
            "/items/MLM1": item,
            "/items/MLM1/description": {"plain_text": "Hola"},
            "/user-products/UP1/stock": {"locations": [
                {"type": "meli_facility", "quantity": 4},
                {"type": "seller_warehouse", "quantity": 2}]},
            "/user-products/UP2/stock": {"locations": [
                {"type": "seller_warehouse", "quantity": 1, "store_id": "S1",
                 "network_node_id": "N1"}]},
            "/orders/search": {"paging": {"total": 2}, "results": [
                {"id": 10, "date_created": "2026-12-01T10:00:00.000-06:00",
                 "shipping": {"id": 900},
                 "order_items": [{"item": {"id": "MLM1"}, "quantity": 1}]},
                {"id": 11, "date_created": "2026-12-01T11:00:00.000-06:00",
                 "shipping": {"id": 901},
                 "order_items": [{"item": {"id": "MLM1", "variation_id": 77},
                                  "quantity": 2}]}]},
            "/shipments/900": {"logistic_type": "fulfillment"},
            "/shipments/901": {"logistic_type": "self_service"},
        })
        self.c = CanalML(api=self.api, pausa=0)

    def test_leer_item_variante_y_ausente(self):
        r = self.c.leer(["MLM1", "MLM1#77", "MLM1#999", "MLM9"])
        a = r["MLM1"]
        self.assertEqual((a.precio, a.estado, a.stock_propio, a.stock_full),
                         (199, "activo", 2, 4))
        self.assertEqual(a.huella_descripcion, huella("hola"))
        self.assertEqual(a.extra["color"], "Negro")
        v = r["MLM1#77"]
        self.assertEqual((v.precio, v.stock_propio, v.stock_full, v.fotos,
                          v.extra["color"]), (209, 1, None, ["p2"], "Gris"))
        self.assertEqual(r["MLM1#999"].estado, "no_publicado")
        self.assertEqual(r["MLM9"].estado, "no_publicado")

    def test_ventas_marca_las_de_full(self):
        ventas, cursor = self.c.ventas_desde("2026-12-01T00:00:00.000-06:00")
        self.assertEqual([(v.id_canal, v.cantidad, v.desde_full)
                          for v in ventas],
                         [("MLM1", 1, True), ("MLM1#77", 2, False)])
        self.assertEqual(cursor, "2026-12-01T11:00:00.000-06:00")

    def test_sin_consulta_multiple_pide_una_por_una(self):
        original = self.api.pedir

        def sin_multiple(ruta, params=None):
            if ruta == "/items":
                raise self.api.ErrorML("403 ResourceDeprecated")
            return original(ruta, params)
        self.api.pedir = sin_multiple
        r = self.c.leer(["MLM1", "MLM1#77", "MLM9"])
        self.assertEqual(r["MLM1"].precio, 199)
        self.assertEqual(r["MLM1#77"].precio, 209)
        self.assertEqual(r["MLM9"].estado, "no_publicado")

    def test_sin_token_no_esta_disponible(self):
        self.api.rutas.pop("/users/me")
        ok, motivo = self.c.disponible()
        self.assertFalse(ok)
        self.assertIn("ML no se leyó", motivo)


class AdaptadorAmazon(unittest.TestCase):

    def test_foto_desde_listing(self):
        from canales.amazon import CanalAmazon
        it = {"summaries": [{"asin": "B0X", "itemName": "Olas",
                             "status": ["DISCOVERABLE", "BUYABLE"]}],
              "attributes": {
                  "purchasable_offer": [{"our_price": [{"schedule": [
                      {"value_with_tax": 209}]}]}],
                  "product_description": [{"value": "Hola"}],
                  "main_product_image_locator": [{"media_location": "u1"}],
                  "other_product_image_locator_1": [{"media_location": "u2"}]},
              "fulfillmentAvailability": [
                  {"fulfillmentChannelCode": "DEFAULT", "quantity": 3}]}
        f = CanalAmazon(cliente=object())._foto(it)
        self.assertEqual((f.titulo, f.precio, f.estado, f.stock_propio,
                          f.fotos), ("Olas", 209.0, "activo", 3, ["u1", "u2"]))
        it["summaries"][0]["status"] = ["DISCOVERABLE"]
        self.assertEqual(CanalAmazon(cliente=object())._foto(it).estado,
                         "pausado")


class AdaptadorShopify(ConHomeTemporal):

    def test_sin_claves_es_modo_conector(self):
        from canales.shopify import CanalShopify
        ok, motivo = CanalShopify().disponible()
        self.assertFalse(ok)
        self.assertTrue(motivo.startswith("modo conector"))
        ruta = Path(self._tmp.name) / ".catalogo3d"
        ruta.mkdir(exist_ok=True)
        (ruta / "shopify_credenciales.json").write_text(json.dumps({
            "tienda": "x.myshopify.com", "client_id": "PEGA_AQUI_EL_ID",
            "client_secret": "PEGA_AQUI_EL_SECRET"}))
        ok, motivo = CanalShopify().disponible()
        self.assertFalse(ok)
        self.assertTrue(motivo.startswith("modo conector"))

    def test_foto_desde_variante(self):
        from canales.shopify import CanalShopify, texto_de_html
        v = {"id": "gid://shopify/ProductVariant/1", "title": "Negro",
             "price": "219.00", "inventoryQuantity": 2,
             "inventoryItem": {"tracked": False},
             "selectedOptions": [{"name": "Color", "value": "Negro"}],
             "product": {"id": "gid://shopify/Product/9", "title": "Japandi",
                         "status": "ACTIVE",
                         "descriptionHtml": "<p>Hola&nbsp;mundo</p>",
                         "onlineStoreUrl": "https://x",
                         "media": {"nodes": [{"id": "m1"}]}}}
        f = CanalShopify()._foto(v)
        self.assertEqual((f.titulo, f.precio, f.estado, f.fotos),
                         ("Japandi", 219.0, "activo", ["m1"]))
        # Sin seguimiento de inventario el stock no se conoce.
        self.assertIsNone(f.stock_propio)
        self.assertEqual(f.huella_descripcion, huella("hola mundo"))
        self.assertEqual(texto_de_html("<p>a</p><p>b</p>").split(), ["a", "b"])


class AdaptadorInstagram(ConHomeTemporal):

    def test_lee_del_registro_de_contenido(self):
        from canales.instagram import CanalInstagram
        privado.guardar_json("contenido.json", {"piezas": {
            "c1": {"destinos": {"instagram": {"estado": "subido",
                                              "url": "https://ig/p/1"}}},
            "c2": {"destinos": {"instagram": {"estado": "preparado"}}}}})
        r = CanalInstagram().leer(["c1", "c2", "c3"])
        self.assertEqual([r[i].estado for i in ("c1", "c2", "c3")],
                         ["activo", "borrador", "no_publicado"])
        self.assertEqual(CanalInstagram().disponible(), (False, "manual"))


# -- catálogo ------------------------------------------------------------------

def _item(id_, color, familia=None, fecha="2026-08-01", precio=199,
          status="active", variaciones=None, titulo=None):
    it = {"id": id_, "title": titulo or f"Organizador {id_} Más Regalos",
          "status": status, "family_name": familia,
          "date_created": fecha + "T00:00:00.000-04:00", "price": precio,
          "attributes": [{"id": "COLOR", "value_name": color}]}
    if variaciones:
        it["variations"] = [
            {"id": vid, "price": precio,
             "attribute_combinations": [{"id": "COLOR", "value_name": c}]}
            for vid, c in variaciones]
    return it


class Catalogo(ConHomeTemporal):

    def setUp(self):
        super().setUp()
        import catalogo
        self.c = catalogo
        self.items = {
            "MLM1": _item("MLM1", "Negro", "Loop", "2026-07-01"),
            "MLM2": _item("MLM2", "Gris", "Loop", "2026-08-01"),
            # Mismo producto, color nuevo, solo en ML (sin mapa de Shopify).
            "MLM3": _item("MLM3", "Morado luz/ azul en lo oscuro", "Loop",
                          "2026-08-20", precio=209),
            # Misma familia y color repetido: no se adivina.
            "MLM4": _item("MLM4", "Negro", "Loop", "2026-09-05"),
            # Publicación con variantes.
            "MLM5": _item("MLM5", None, None, "2026-06-01",
                          variaciones=[(11, "Negro"), (12, "gris claro")]),
            # Cubiertos que solo está en ML.
            "MLM6": _item("MLM6", "Negro", "Cubiertos Olas", "2026-10-01",
                          precio=219,
                          titulo="Organizador De Cubiertos Olas Más Obsequios"),
        }
        self.shopify = [
            {"titulo": "Portacontroles Loop", "tipo": "Portacontroles",
             "precio": 199, "shopify_id": 100,
             "ml": {"Negro": "MLM1", "Gris": "MLM2"}},
            {"titulo": "Portacontroles Arco", "tipo": "Portacontroles",
             "precio": 199, "shopify_id": 200,
             "ml": {"Negro": "MLM5", "Gris claro": "MLM5"}},
        ]
        self.sh_var = {"gid://shopify/Product/100": [
            {"id": "gid://shopify/ProductVariant/1", "color": "Negro"},
            {"id": "gid://shopify/ProductVariant/2", "color": "Gris"}]}
        self.amazon = {
            "5Z-A": {"mlm": "MLM1", "variacion": None, "asin": "B01"},
            "SR-ARCO-GRI": {"mlm": "MLM5", "variacion": 12, "asin": "B02"},
            "SR-VIEJO": {"mlm": "MLM999", "variacion": None, "asin": "B03"},
        }

    def _cargar(self, cat=None):
        cat = cat if cat is not None else self.c.vacio()
        res = self.c.cargar(cat, self.items, self.shopify, self.amazon,
                            self.sh_var, hoy="2026-11-30")
        return cat, res

    def _por_nombre(self, cat, nombre):
        return next((s, f) for s, f in cat["productos"].items()
                    if f["nombre"] == nombre)

    def test_dos_colores_una_ficha(self):
        cat, _ = self._cargar()
        sku, f = self._por_nombre(cat, "Portacontroles Loop")
        self.assertEqual(sorted(v["color"] for v in f["variantes"].values()),
                         ["Gris", "Morado luz/ azul en lo oscuro", "Negro"])
        self.assertEqual(f["canales"]["ml"]["NEG"], {"id": "MLM1"})
        self.assertEqual(f["canales"]["ml"]["MOR"], {"id": "MLM3"})
        self.assertEqual(f["canales"]["shopify"]["producto"],
                         "gid://shopify/Product/100")
        self.assertEqual(f["canales"]["shopify"]["GRI"],
                         {"variante": "gid://shopify/ProductVariant/2"})
        self.assertEqual(f["canales"]["amazon"]["NEG"],
                         {"sku": "5Z-A", "asin": "B01"})
        self.assertEqual(f["variantes"]["NEG"]["stock"],
                         {"modo": "sobre_pedido", "fijo": 2})

    def test_variantes_de_una_publicacion(self):
        cat, _ = self._cargar()
        _, f = self._por_nombre(cat, "Portacontroles Arco")
        self.assertEqual(f["canales"]["ml"],
                         {"NEG": {"id": "MLM5#11"}, "GCL": {"id": "MLM5#12"}})
        self.assertEqual(f["canales"]["amazon"]["GCL"]["sku"], "SR-ARCO-GRI")

    def test_lo_que_no_casa_va_a_sin_asociar(self):
        cat, res = self._cargar()
        ids = {s["id"]: s for s in cat["sin_asociar"]}
        self.assertEqual(set(ids), {"MLM4", "SR-VIEJO"})
        sku_loop, _ = self._por_nombre(cat, "Portacontroles Loop")
        self.assertEqual(ids["MLM4"]["sugerencia"], sku_loop)
        self.assertEqual(res["sin_asociar"], 2)

    def test_solo_en_ml_abre_ficha_con_categoria(self):
        cat, _ = self._cargar()
        sku, f = self._por_nombre(cat, "Cubiertos Olas")
        self.assertTrue(sku.startswith("SR-PU-"))
        self.assertEqual((f["precio"], f["estado"]), (219, "activo"))

    def test_sku_por_orden_de_alta(self):
        cat, _ = self._cargar()
        # Arco (junio) es más vieja que Loop (julio).
        self.assertEqual(self._por_nombre(cat, "Portacontroles Arco")[0],
                         "SR-PC-001")
        self.assertEqual(self._por_nombre(cat, "Portacontroles Loop")[0],
                         "SR-PC-002")

    def test_dos_cargas_mismos_sku(self):
        cat, _ = self._cargar()
        primera = json.loads(json.dumps(cat["productos"]))
        cat["productos"]["SR-PC-002"]["nombre"] = "Loop renombrado"
        cat["productos"]["SR-PC-002"]["precio"] = 249
        primera["SR-PC-002"].update(nombre="Loop renombrado", precio=249)
        cat, res = self._cargar(cat)
        self.assertEqual(res["nuevas"], [])
        self.assertEqual(cat["productos"], primera)

    def test_publicacion_nueva_en_segunda_carga(self):
        cat, _ = self._cargar()
        self.items["MLM7"] = _item("MLM7", "Gris", "Cubiertos Olas",
                                   "2026-11-10")
        cat, res = self._cargar(cat)
        self.assertEqual(res["nuevas"], [])
        _, f = self._por_nombre(cat, "Cubiertos Olas")
        self.assertEqual(f["canales"]["ml"]["GRI"], {"id": "MLM7"})

    def test_asociar_e_ignorar(self):
        cat, _ = self._cargar()
        with self.assertRaises(self.c.ErrorAsociar):
            # Ese color ya tiene publicación en ML.
            self.c.asociar(cat, "MLM4", "SR-PC-002")
        txt = self.c.asociar(cat, "MLM4", "nuevo", hoy="2026-11-30")
        self.assertIn("SR-PC-003", txt)
        self.c.asociar(cat, "SR-VIEJO", "ignorar")
        self.assertEqual(cat["sin_asociar"], [])
        cat, res = self._cargar(cat)
        self.assertEqual((res["nuevas"], cat["sin_asociar"]), ([], []))

    def test_guarda_privado(self):
        cat, _ = self._cargar()
        self.c.guardar(cat)
        ruta = Path(self._tmp.name) / ".catalogo3d" / "multicanal" / "catalogo.json"
        self.assertEqual(_modo(ruta), 0o600)
        self.assertEqual(self.c.leer()["productos"].keys(),
                         cat["productos"].keys())

    def test_publicacion_con_colores_repetidos_sale_una_vez(self):
        self.items = {"MLM9": _item("MLM9", None, None, "2026-04-01",
                                    status="paused",
                                    variaciones=[(1, "Beige"), (2, "Beige"),
                                                 (3, "Beige")])}
        self.shopify, self.amazon = [], {}
        cat, _ = self._cargar()
        self.assertEqual([s["id"] for s in cat["sin_asociar"]], ["MLM9"])
        self.c.asociar(cat, "MLM9", "ignorar")
        cat, _ = self._cargar(cat)
        self.assertEqual(cat["sin_asociar"], [])

    def test_precio_de_las_activas(self):
        self.items["MLM8"] = _item("MLM8", "Blanco", "Cubiertos Olas",
                                   "2026-07-01", precio=198, status="paused")
        cat, _ = self._cargar()
        self.assertEqual(self._por_nombre(cat, "Cubiertos Olas")[1]["precio"],
                         219)

    def test_gemela_comparte_variante(self):
        cat, _ = self._cargar()
        txt = self.c.asociar(cat, "MLM4", "SR-PC-002", duplicada=True)
        self.assertIn("gemela", txt)
        _, f = self._por_nombre(cat, "Portacontroles Loop")
        self.assertEqual(f["canales"]["ml"]["NEG"],
                         {"id": "MLM1", "otras": ["MLM4"]})
        self.assertIn(("NEG", "MLM4"), self.c.ids_de(f, "ml"))
        cat, res = self._cargar(cat)
        self.assertNotIn("MLM4", [s["id"] for s in cat["sin_asociar"]])

    def test_ficha_nueva_desde_amazon(self):
        cat, _ = self._cargar()
        with self.assertRaises(self.c.ErrorAsociar):
            self.c.asociar(cat, "SR-VIEJO", "nuevo")
        self.c.asociar(cat, "SR-VIEJO", "nuevo", color="Negro",
                       nombre="Portacontroles Trueno", hoy="2026-11-30")
        sku, f = self._por_nombre(cat, "Portacontroles Trueno")
        self.assertEqual(sku, "SR-PC-003")
        self.assertEqual(f["canales"]["amazon"]["NEG"],
                         {"sku": "SR-VIEJO", "asin": "B03"})

    def test_amazon_retirada_no_cuenta(self):
        cat, _ = self._cargar()
        _, f = self._por_nombre(cat, "Portacontroles Loop")
        self.assertIn("NEG", f["canales"]["amazon"])
        self.amazon["5Z-A"]["retirado"] = "2026-12-01"
        self.amazon["SR-VIEJO"]["retirado"] = "2026-12-01"
        cat, _ = self._cargar(cat)
        _, f = self._por_nombre(cat, "Portacontroles Loop")
        self.assertNotIn("NEG", f["canales"]["amazon"])
        self.assertNotIn("SR-VIEJO", [s["id"] for s in cat["sin_asociar"]])

    def test_color_en_tono(self):
        it = _item("MLM5", None, None, "2026-06-01")
        it["variations"] = [{"id": 1, "price": 198, "attribute_combinations":
                             [{"id": "x", "name": "Tono", "value_name": "Gris"}]}]
        self.assertEqual(self.c.unidades_ml({"MLM5": it})[0]["color"], "Gris")

    def test_color_exacto_antes_que_aproximado(self):
        v = {"GRI": {"color": "Gris"}, "GCL": {"color": "Gris claro"}}
        self.assertEqual(self.c.buscar_variante(v, "gris claro"), "GCL")
        self.assertEqual(self.c.buscar_variante(v, "Gris"), "GRI")
        self.assertEqual(self.c.codigo_color("Gris", v), "GRI2")


def _ficha(nombre, precio, variantes, canales, estado="activo"):
    return {"nombre": nombre, "categoria": "portacontroles", "precio": precio,
            "estado": estado, "variantes": {c: {"color": col} for c, col in
                                            variantes.items()},
            "canales": canales}


class Tablero(ConHomeTemporal):
    """Tarea 5: `estado` con canales falsos."""

    def setUp(self):
        super().setUp()
        import tablero
        self.t = tablero
        self.cat = {"productos": {
            "SR-PC-001": _ficha("Arco", 219, {"NEG": "Negro", "GRI": "Gris"}, {
                "ml": {"NEG": {"id": "MLM1"}, "GRI": {"id": "MLM2"}},
                "amazon": {"NEG": {"sku": "A-NEG"}},
                "shopify": {"producto": "P1", "NEG": {"variante": "V1"}}}),
            "SR-PC-002": _ficha("Loop", 199, {"NEG": "Negro"}, {
                "ml": {"NEG": {"id": "MLM3", "otras": ["MLM4"]}},
                "amazon": {"no_va": True}}),
        }, "sin_asociar": [], "ignorados": []}
        act = dict(estado="activo", stock_propio=2)
        self.ml = CanalFalso("ml", {
            "MLM1": Foto(precio=219, **act), "MLM2": Foto(precio=219, **act),
            "MLM3": Foto(precio=199, estado="activo", stock_propio=0,
                         stock_full=5),
            "MLM4": Foto(precio=199, estado="activo", stock_propio=0)})
        self.amz = CanalFalso("amazon", {"A-NEG": Foto(precio=209, **act)})
        self.sh = CanalFalso("shopify", {"V1": Foto(precio=219, **act)})

    def _armar(self, visto=None, **kw):
        return self.t.armar(self.cat, {"ml": self.ml, "amazon": self.amz,
                                       "shopify": self.sh}, visto or {}, **kw)

    def _campos(self, t):
        return [(d.campo, d.sku, d.canal) for d in t["diferencias"]]

    def test_canal_caido_no_tumba_el_tablero(self):
        self.amz.caido = True
        t = self._armar()
        self.assertIn("amazon", t["no_leidos"])
        self.assertEqual(t["celdas"]["SR-PC-001"]["amazon"]["estado"],
                         "no_leido")
        self.assertEqual(t["celdas"]["SR-PC-001"]["ml"]["estado"], "leido")
        md = self.t.markdown(t, self.cat)
        self.assertIn("Amazon no se leyó", md)
        self.assertNotIn("amazon", [d.canal for d in t["diferencias"]])

    def test_leer_que_revienta_cuenta_como_caido(self):
        def revienta(ids):
            raise ConnectionError("se cayó la red")
        self.sh.leer = revienta
        t = self._armar()
        self.assertIn("se cayó la red", t["no_leidos"]["shopify"])

    def test_precio_distinto_y_origen_con_visto(self):
        t = self._armar()
        precio = [d for d in t["diferencias"] if d.campo == "precio"]
        self.assertEqual([(d.sku, d.canal, d.origen) for d in precio],
                         [("SR-PC-001-NEG", "amazon", "desconocido")])
        t2 = self._armar(t["visto"])
        d = [d for d in t2["diferencias"] if d.campo == "precio"][0]
        self.assertEqual(d.origen, "ficha")
        self.amz.fotos["A-NEG"].precio = 229
        t3 = self._armar(t2["visto"])
        d = [d for d in t3["diferencias"] if d.campo == "precio"][0]
        self.assertEqual(d.origen, "canal")

    def test_falta_por_variante_y_por_producto(self):
        t = self._armar()
        faltas = [(d.sku, d.canal) for d in t["diferencias"]
                  if d.campo == "falta"]
        # Arco gris no está en Amazon ni en Shopify; Loop no está en Shopify
        # (una sola línea por producto) y en Amazon «no va».
        self.assertEqual(sorted(faltas), [("SR-PC-001-GRI", "amazon"),
                                          ("SR-PC-001-GRI", "shopify"),
                                          ("SR-PC-002", "shopify")])
        self.assertEqual(t["celdas"]["SR-PC-002"]["amazon"]["estado"], "no_va")
        self.assertEqual(self.t.texto_celda(
            t["celdas"]["SR-PC-002"]["amazon"]), "no va")

    def test_orden_y_gemela_sin_stock(self):
        t = self._armar()
        campos = [d.campo for d in t["diferencias"]]
        self.assertEqual(campos[0], "sin_stock")
        self.assertLess(campos.index("precio"), campos.index("falta"))
        # MLM3 tiene 5 en Full: no pierde ventas; su gemela MLM4 sí.
        sin = [d.id_canal for d in t["diferencias"] if d.campo == "sin_stock"]
        self.assertEqual(sin, ["MLM4"])
        celda = self.t.texto_celda(t["celdas"]["SR-PC-002"]["ml"])
        self.assertEqual(celda, "2 act · $199 · 0 + 5 Full")

    def test_filtros(self):
        t = self._armar(solo_canal="ml", solo_sku="SR-PC-001")
        self.assertEqual(list(t["celdas"]), ["SR-PC-001"])
        self.assertEqual(t["canales"], ["ml"])
        self.assertEqual(t["diferencias"], [])

    def test_publicacion_borrada_en_canal(self):
        del self.ml.fotos["MLM2"]
        t = self._armar()
        self.assertIn(("falta", "SR-PC-001-GRI", "ml"), self._campos(t))
        self.assertIn("1 no está",
                      self.t.texto_celda(t["celdas"]["SR-PC-001"]["ml"]))

    def test_cmd_estado_guarda_visto_privado(self):
        import multicanal
        from types import SimpleNamespace
        privado.guardar_json("catalogo.json", self.cat)
        args = SimpleNamespace(canal=None, sku=None, json=False)
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            multicanal.cmd_estado(args, {"ml": self.ml, "amazon": self.amz,
                                         "shopify": self.sh})
        self.assertIn("Pendientes", salida.getvalue())
        ruta = privado.resolver("visto.json")
        self.assertEqual(_modo(ruta), 0o600)
        visto = privado.leer_json("visto.json")
        self.assertEqual(visto["fotos"]["amazon"]["A-NEG"]["foto"]["precio"],
                         209)

    def test_shopify_por_conector(self):
        from canales.shopify import CanalShopify

        class SinClaves:
            def configurado(self):
                return False
        nodo = {"id": "V1", "price": "199.00", "inventoryQuantity": 3,
                "inventoryItem": {"tracked": True},
                "product": {"id": "P1", "title": "Arco", "status": "ACTIVE"}}
        hoy = time.strftime("%Y-%m-%dT%H:%M:%S")
        c = CanalShopify(SinClaves(), leido={"fecha": hoy, "nodos": [nodo]})
        self.assertEqual(c.disponible(), (True, ""))
        self.assertIn("conector", c.nota)
        f = c.leer(["V1", "V9"])
        self.assertEqual((f["V1"].precio, f["V1"].stock_propio,
                          f["V1"].estado), (199.0, 3, "activo"))
        self.assertIsNone(f["V1"].fotos)
        self.assertIsNone(f["V1"].huella_descripcion)
        self.assertEqual(f["V9"].estado, "no_publicado")
        viejo = CanalShopify(SinClaves(), leido={
            "fecha": "2026-01-01T00:00:00", "nodos": [nodo]})
        self.assertFalse(viejo.disponible()[0])


class Planes(ConHomeTemporal):
    """Tarea 6: planes, respaldos y bitácora contra el canal falso."""

    def setUp(self):
        super().setUp()
        import bitacora
        import planes
        self.p, self.b = planes, bitacora
        act = dict(estado="activo", stock_propio=2)
        self.ml = CanalFalso("ml", {f"MLM{i}": Foto(precio=219, **act)
                                    for i in range(1, 8)})
        self.amz = CanalFalso("amazon", {"A1": Foto(precio=209, **act)})
        self.canales = {"ml": self.ml, "amazon": self.amz}

    def _precio(self, canal, id_canal, antes, despues, sku="SR-PC-001-NEG"):
        return Cambio(canal, id_canal, sku, "precio", antes, despues)

    def _plan(self, cambios=None, **kw):
        cambios = cambios or [self._precio("ml", "MLM1", 219, 229),
                              self._precio("amazon", "A1", 209, 229)]
        plan = self.p.crear(cambios, "subir a 229", **kw)
        self.p.guardar(plan)
        return plan

    def test_aplica_y_anota(self):
        plan = self.p.aplicar(self._plan(), self.canales)
        self.assertEqual([r["resultado"] for r in plan["resultados"]],
                         ["ok", "ok"])
        self.assertEqual(self.ml.fotos["MLM1"].precio, 229)
        self.assertEqual(self.amz.fotos["A1"].precio, 229)
        hist = self.b.historia("SR-PC-001")
        self.assertEqual([(h["canal"], h["antes"], h["despues"], h["aprobo"])
                          for h in hist],
                         [("ml", 219, 229, "usuario"),
                          ("amazon", 209, 229, "usuario")])
        self.assertEqual(self.b.historia("SR-PC-0"), [])
        guardado = self.p.leer(plan["id"])
        self.assertTrue(guardado["aplicado"])
        for nombre in (f"planes/{plan['id']}.json",
                       f"respaldos/{plan['id']}.json", "bitacora.jsonl"):
            self.assertEqual(_modo(privado.resolver(nombre)), 0o600)

    def test_respalda_antes_de_escribir(self):
        plan = self._plan()
        ruta = privado.resolver(f"respaldos/{plan['id']}.json")
        original = self.ml.aplicar
        vistos = []

        def espia(cambio):
            vistos.append(ruta.exists())
            return original(cambio)
        self.ml.aplicar = espia
        self.p.aplicar(plan, self.canales)
        self.assertEqual(vistos, [True])
        resp = privado.leer_json(f"respaldos/{plan['id']}.json")
        self.assertEqual(resp["canales"]["ml"]["MLM1"]["precio"], 219)
        self.assertEqual(resp["canales"]["amazon"]["A1"]["precio"], 209)

    def test_un_fallo_no_detiene_el_resto(self):
        self.ml.fallar.add("MLM1")
        plan = self.p.aplicar(self._plan(), self.canales)
        self.assertEqual([r["resultado"] for r in plan["resultados"]],
                         ["fallo", "ok"])
        self.assertEqual(self.amz.fotos["A1"].precio, 229)
        self.assertIn("1 ✗", self.p.reporte(plan))

    def test_excepcion_al_escribir_cuenta_como_fallo(self):
        def revienta(cambio):
            raise TimeoutError("la API no contestó")
        self.amz.aplicar = revienta
        plan = self.p.aplicar(self._plan(), self.canales)
        self.assertEqual(plan["resultados"][1]["resultado"], "fallo")
        self.assertIn("no contestó", plan["resultados"][1]["mensaje"])
        self.assertEqual(self.ml.fotos["MLM1"].precio, 229)

    def test_plan_viejo_o_ya_aplicado(self):
        viejo = self._plan(ahora=time.time() - 25 * 3600)
        with self.assertRaises(self.p.ErrorPlan):
            self.p.aplicar(viejo, self.canales)
        self.assertEqual(self.ml.escrituras, [])
        plan = self.p.aplicar(self._plan(), self.canales)
        with self.assertRaises(self.p.ErrorPlan):
            self.p.aplicar(plan, self.canales)

    def test_antes_desfasado_se_salta(self):
        plan = self._plan()
        self.ml.fotos["MLM1"].precio = 239          # alguien lo movió
        plan = self.p.aplicar(plan, self.canales)
        r = plan["resultados"][0]
        self.assertEqual(r["resultado"], "saltado")
        self.assertIn("$239", r["mensaje"])
        self.assertEqual(self.ml.fotos["MLM1"].precio, 239)
        self.assertEqual(self.ml.escrituras, [])
        self.assertEqual(plan["resultados"][1]["resultado"], "ok")

    def test_aviso_de_mas_de_5(self):
        cinco = [self._precio("ml", f"MLM{i}", 219, 229) for i in range(1, 6)]
        self.assertNotIn("⚠", self.p.resumen(self.p.crear(cinco, "x")))
        # Dos cambios en la misma publicación cuentan una vez.
        cinco.append(Cambio("ml", "MLM1", "SR-PC-001-NEG", "titulo", "A", "B"))
        self.assertNotIn("⚠", self.p.resumen(self.p.crear(cinco, "x")))
        seis = cinco + [self._precio("ml", "MLM6", 219, 229)]
        self.assertIn("6 publicaciones", self.p.resumen(self.p.crear(seis,
                                                                     "x")))

    def test_ningun_cambio_borra(self):
        with self.assertRaises(ValueError):
            Cambio("ml", "MLM1", "SR-PC-001-NEG", "borrar", None, None)
        for estado in ("no_publicado", "cerrado", "borrador"):
            with self.assertRaises(self.p.ErrorPlan):
                self.p.crear([Cambio("ml", "MLM1", "SR-PC-001-NEG", "estado",
                                     "activo", estado)], "x")
        plan = self.p.crear([Cambio("ml", "MLM1", "SR-PC-001-NEG", "estado",
                                    "activo", "pausado")], "pausar")
        self.p.aplicar(plan, self.canales)
        self.assertEqual(self.ml.fotos["MLM1"].estado, "pausado")

    def test_canal_caido_no_escribe(self):
        self.amz.caido = True
        plan = self.p.aplicar(self._plan(), self.canales)
        self.assertEqual(plan["resultados"][1]["resultado"], "fallo")
        self.assertIn("no disponible", plan["resultados"][1]["mensaje"])
        self.assertEqual(plan["resultados"][0]["resultado"], "ok")

    def test_sin_respaldo_no_se_toca(self):
        def no_sabe(ids):
            raise NotImplementedError
        self.ml.respaldar = no_sabe
        plan = self.p.aplicar(self._plan(), self.canales)
        self.assertEqual(plan["resultados"][0]["resultado"], "fallo")
        self.assertIn("sin respaldo", plan["resultados"][0]["mensaje"])
        self.assertEqual(self.ml.escrituras, [])
        self.assertEqual(plan["resultados"][1]["resultado"], "ok")

    def test_descripcion_se_compara_por_huella(self):
        self.ml.fotos["MLM1"].huella_descripcion = huella("Hola  mundo")
        plan = self.p.crear([Cambio("ml", "MLM1", "SR-PC-001-NEG",
                                    "descripcion", "hola mundo", "Nuevo")],
                            "texto")
        plan = self.p.aplicar(plan, self.canales)
        self.assertEqual(plan["resultados"][0]["resultado"], "ok")
        self.assertEqual(self.ml.fotos["MLM1"].huella_descripcion,
                         huella("Nuevo"))

    def test_cmd_aplicar_ver_no_escribe(self):
        import contextlib
        import io
        from types import SimpleNamespace
        import multicanal
        plan = self._plan()
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            multicanal.cmd_aplicar(SimpleNamespace(plan=plan["id"], ver=True),
                                   self.canales)
        self.assertIn("subir a 229", salida.getvalue())
        self.assertEqual(self.ml.escrituras, [])
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            multicanal.cmd_aplicar(SimpleNamespace(plan=plan["id"], ver=False),
                                   self.canales)
        self.assertIn("2 ✓", salida.getvalue())
        with self.assertRaises(SystemExit):
            multicanal.cmd_aplicar(SimpleNamespace(plan=plan["id"], ver=False),
                                   self.canales)


class Escritura(ConHomeTemporal):
    """Tarea 7: `aplicar` y `respaldar` de cada adaptador, sin red."""

    def _ml(self):
        t = AdaptadorML()
        t.setUp()
        return t.api, t.c

    def _cambio(self, canal, id_canal, campo, antes, despues):
        return Cambio(canal, id_canal, "SR-PC-001-NEG", campo, antes, despues)

    # -- ML ----------------------------------------------------------------

    def test_ml_precio_item_y_variante(self):
        api, c = self._ml()
        self.assertTrue(c.aplicar(self._cambio("ml", "MLM1", "precio", 199,
                                               229)).ok)
        self.assertTrue(c.aplicar(self._cambio("ml", "MLM1#77", "precio", 209,
                                               229)).ok)
        self.assertEqual(api.envios[0][1:3], ("/items/MLM1", {"price": 229}))
        self.assertEqual(api.envios[1][2],
                         {"variations": [{"id": 77, "price": 229}]})

    def test_ml_estado_texto_y_fotos(self):
        api, c = self._ml()
        c.aplicar(self._cambio("ml", "MLM1", "estado", "activo", "pausado"))
        c.aplicar(self._cambio("ml", "MLM1", "descripcion", "Hola", "Nueva"))
        c.aplicar(self._cambio("ml", "MLM1", "fotos", ["p1"], ["p2", "p1"]))
        self.assertEqual([e[1:3] for e in api.envios], [
            ("/items/MLM1", {"status": "paused"}),
            ("/items/MLM1/description", {"plain_text": "Nueva"}),
            ("/items/MLM1", {"pictures": [{"id": "p2"}, {"id": "p1"}]})])
        r = c.aplicar(self._cambio("ml", "MLM1#77", "fotos", [], ["p1"]))
        self.assertFalse(r.ok)

    def test_ml_stock_deposito_con_version(self):
        api, c = self._ml()
        r = c.aplicar(self._cambio("ml", "MLM1#77", "stock_propio", 1, 3))
        self.assertTrue(r.ok, r.mensaje)
        metodo, ruta, cuerpo, cab = api.envios[0]
        self.assertEqual((metodo, ruta), (
            "PUT", "/user-products/UP2/stock/type/seller_warehouse"))
        self.assertEqual(cuerpo, {"locations": [
            {"store_id": "S1", "network_node_id": "N1", "quantity": 3}]})
        self.assertEqual(cab, {"x-version": "7"})

    def test_ml_error_de_api_es_fallo(self):
        api, c = self._ml()
        api.fallar_envio = "price not modifiable"
        r = c.aplicar(self._cambio("ml", "MLM1", "precio", 199, 229))
        self.assertFalse(r.ok)
        self.assertIn("price not modifiable", r.mensaje)

    def test_ml_respaldo(self):
        api, c = self._ml()
        r = c.respaldar(["MLM1", "MLM1#77"])
        self.assertEqual(r["MLM1"]["item"]["price"], 199)
        self.assertEqual(r["MLM1"]["descripcion"], "Hola")
        self.assertEqual(r["MLM1#77"]["stock"]["locations"][0]["quantity"], 1)

    # -- Amazon ------------------------------------------------------------

    def _oferta(self):
        return {"purchasable_offer": [
            {"currency": "MXN", "audience": "ALL",
             "minimum_seller_allowed_price": [{"schedule": [
                 {"value_with_tax": 159.0}]}],
             "maximum_seller_allowed_price": [{"schedule": [
                 {"value_with_tax": 259.0}]}],
             "our_price": [{"schedule": [{"value_with_tax": 198.0}]}],
             "marketplace_id": "A1AM78C64UM0Y8"},
            {"currency": "MXN", "audience": "B2B",
             "our_price": [{"schedule": [{"value_with_tax": 198.0}]}],
             "quantity_discount_plan": [{"schedule": [{"levels": [
                 {"lower_bound": 5, "value": 178.0}]}]}],
             "marketplace_id": "A1AM78C64UM0Y8"}]}

    def test_amazon_precio_conserva_b2b_y_limites(self):
        from canales.amazon import parche_de
        attrs = self._oferta()
        p = parche_de(self._cambio("amazon", "A", "precio", 198, 229), attrs)
        self.assertEqual(p["path"], "/attributes/purchasable_offer")
        general, b2b = p["value"]
        self.assertEqual(general["our_price"][0]["schedule"][0]
                         ["value_with_tax"], 229.0)
        self.assertEqual(general["minimum_seller_allowed_price"],
                         attrs["purchasable_offer"][0]
                         ["minimum_seller_allowed_price"])
        self.assertEqual(b2b, attrs["purchasable_offer"][1])
        # Lo leído no se modificó en sitio.
        self.assertEqual(attrs["purchasable_offer"][0]["our_price"][0]
                         ["schedule"][0]["value_with_tax"], 198.0)
        tope = parche_de(self._cambio("amazon", "A", "precio", 198, 299),
                         attrs)
        self.assertFalse(tope.ok)
        self.assertIn("máximo", tope.mensaje)

    def test_amazon_aplicar_y_rechazo(self):
        from canales.amazon import CanalAmazon

        class SP:
            seller = "S"

            def __init__(self, respuesta):
                self.respuesta, self.llamadas = respuesta, []

            def llamar(s, metodo, ruta, params=None, cuerpo=None):
                s.llamadas.append((metodo, cuerpo))
                if metodo == "GET":
                    return {"summaries": [{"productType": "CADDY"}],
                            "attributes": self._oferta()}
                return s.respuesta
        sp = SP({"status": "ACCEPTED", "submissionId": "x1", "issues": []})
        r = CanalAmazon(cliente=sp).aplicar(
            self._cambio("amazon", "SKU-1", "stock_propio", 5, 3))
        self.assertTrue(r.ok)
        metodo, cuerpo = sp.llamadas[-1]
        self.assertEqual(metodo, "PATCH")
        self.assertEqual(cuerpo["productType"], "CADDY")
        self.assertEqual(cuerpo["patches"][0]["value"][0]["quantity"], 3)
        sp = SP({"status": "INVALID", "issues": [
            {"severity": "ERROR", "message": "precio fuera de rango"}]})
        r = CanalAmazon(cliente=sp).aplicar(
            self._cambio("amazon", "SKU-1", "precio", 198, 229))
        self.assertFalse(r.ok)
        self.assertIn("fuera de rango", r.mensaje)
        r = CanalAmazon(cliente=sp).aplicar(
            self._cambio("amazon", "SKU-1", "estado", "activo", "pausado"))
        self.assertFalse(r.ok)

    # -- Shopify -----------------------------------------------------------

    def _shopify_conector(self):
        from canales.shopify import CanalShopify

        class SinClaves:
            def configurado(self):
                return False
        nodo = {"id": "V1", "price": "199.00", "inventoryQuantity": 0,
                "inventoryItem": {"tracked": False},
                "product": {"id": "P1", "title": "Arco", "status": "ACTIVE"}}
        return CanalShopify(SinClaves(), leido={
            "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"), "nodos": [nodo]})

    def test_shopify_conector_deja_la_mutacion(self):
        import planes
        c = self._shopify_conector()
        plan = planes.crear([self._cambio("shopify", "V1", "precio", 199,
                                          209)], "prueba")
        plan = planes.aplicar(plan, {"shopify": c})
        r = plan["resultados"][0]
        self.assertEqual(r["resultado"], "en_chat")
        self.assertIn("productVariantsBulkUpdate", r["mutacion"]["query"])
        self.assertEqual(r["mutacion"]["variables"], {
            "productId": "P1", "variants": [{"id": "V1", "price": "209.00"}]})
        resp = privado.leer_json(f"respaldos/{plan['id']}.json")
        self.assertEqual(resp["canales"]["shopify"]["origen"], "conector")
        self.assertIn("⧗", planes.reporte(plan))
        plan = planes.confirmar(plan, 1)
        self.assertEqual(plan["resultados"][0]["resultado"], "ok")
        with self.assertRaises(planes.ErrorPlan):
            planes.confirmar(plan, 1)
        hist = [h["resultado"] for h in
                __import__("bitacora").historia("SR-PC-001")]
        self.assertEqual(hist, ["en_chat", "ok"])

    def test_shopify_mutaciones_de_producto(self):
        from canales.shopify import html_de_texto, mutacion_de
        q, v = mutacion_de(self._cambio("shopify", "V1", "estado", "activo",
                                        "pausado"), "P1")
        self.assertIn("productUpdate", q)
        self.assertEqual(v, {"product": {"id": "P1", "status": "DRAFT"}})
        _, v = mutacion_de(self._cambio("shopify", "V1", "descripcion", "",
                                        "Hola <3\nmundo\n\nAdiós"), "P1")
        self.assertEqual(v["product"]["descriptionHtml"],
                         "<p>Hola &lt;3<br>mundo</p><p>Adiós</p>")
        r = mutacion_de(self._cambio("shopify", "V1", "fotos", [], ["a"]),
                        "P1")
        self.assertFalse(r.ok)

    def test_shopify_con_claves_reporta_userErrors(self):
        from canales.shopify import CanalShopify

        class ConClaves:
            def configurado(self):
                return True

            def graphql(self, consulta, variables=None):
                return {"productVariantsBulkUpdate": {"userErrors": [
                    {"field": ["price"], "message": "Price is invalid"}]}}
        c = CanalShopify(ConClaves())
        c._producto["V1"] = "P1"
        r = c.aplicar(self._cambio("shopify", "V1", "precio", 199, -1))
        self.assertFalse(r.ok)
        self.assertIn("Price is invalid", r.mensaje)


if __name__ == "__main__":
    unittest.main(verbosity=2)
