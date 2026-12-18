#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas de la galería (catalog3d.py): etapas, mover y deshacer, y del
registro de compras (finanzas.py).

    python3 pruebas_galeria.py

Solo biblioteca estándar. Todo pasa en carpetas temporales y con un HOME
temporal: nunca toca «~/Desktop/own design 3d» ni «~/.catalogo3d».
"""

import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_HOME_REAL = os.environ.get("HOME")
_HOME_PRUEBA = tempfile.mkdtemp(prefix="galeria_home_")
os.environ["HOME"] = _HOME_PRUEBA

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog3d as g  # noqa: E402


def tocar(ruta: Path, contenido=b"x"):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido)
    return ruta


class ConCarpeta(unittest.TestCase):
    """Cada prueba arranca con una carpeta de diseños nueva, parecida a la
    real: raíz, una subcarpeta de producto, pruebas, corporativo y una de
    trastienda."""

    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp(prefix="galeria_disenos_"))
        c = self.carpeta
        tocar(c / "gato.3mf", b"gato")
        tocar(c / "gato.png")
        tocar(c / "gato.stl")
        tocar(c / "gato.3mf.bak")
        tocar(c / "gato.3mf.v2.bak")
        tocar(c / "gato.v2.3mf", b"otro")         # otro diseño, no es hermano
        tocar(c / "gatopardo.3mf")                # empieza igual, no es hermano
        tocar(c / "portacubiertos" / "oleaje.3mf")
        tocar(c / "Pruebas de productos" / "huevo.3mf")
        tocar(c / "Corporativo" / "Stratboost" / "esfera.3mf")
        tocar(c / "_originales" / "viejo.3mf")

    def tearDown(self):
        shutil.rmtree(self.carpeta, ignore_errors=True)

    def existe(self, rel):
        return (self.carpeta / rel).exists()


# ----------------------------------------------------------
#  1.1 Etapas y destinos
# ----------------------------------------------------------
class EtapasYDestinos(ConCarpeta):

    def test_etapa_de(self):
        self.assertEqual(g.etapa_de(""), "cargados")
        self.assertEqual(g.etapa_de("portacubiertos"), "cargados")
        self.assertEqual(g.etapa_de("Pruebas de productos"), "prueba")
        self.assertEqual(g.etapa_de("Corporativo"), "empresarial")
        self.assertEqual(g.etapa_de("Corporativo/Stratboost"), "empresarial")
        self.assertEqual(g.etapa_de("Desahuciados"), "desahuciados")
        self.assertEqual(g.etapa_de("desahuciados"), "desahuciados")
        # una subcarpeta de producto que se llame parecido no es etapa
        self.assertEqual(g.etapa_de("portacubiertos/Desahuciados"), "cargados")

    def test_destinos(self):
        lista = g.destinos(self.carpeta)
        rutas = [d["ruta"] for d in lista]
        self.assertEqual(rutas[0], "")
        self.assertIn("portacubiertos", rutas)
        self.assertIn("Pruebas de productos", rutas)
        self.assertIn("Corporativo", rutas)
        self.assertIn("Desahuciados", rutas)
        self.assertNotIn("_originales", rutas)
        # las etapas aparecen una vez, con su etiqueta de pantalla
        por_ruta = {d["ruta"]: d for d in lista}
        self.assertEqual(rutas.count("Corporativo"), 1)
        self.assertEqual(por_ruta["Corporativo"]["etiqueta"], "Empresarial")
        self.assertEqual(por_ruta["portacubiertos"]["etapa"], "cargados")
        self.assertFalse(por_ruta["Desahuciados"]["existe"])
        self.assertTrue(por_ruta["Pruebas de productos"]["existe"])

    def test_escanear_trae_etapa(self):
        etapas = {d["archivo"]: d["etapa"] for d in g.escanear(self.carpeta)}
        self.assertEqual(etapas["gato.3mf"], "cargados")
        self.assertEqual(etapas["portacubiertos/oleaje.3mf"], "cargados")
        self.assertEqual(etapas["Pruebas de productos/huevo.3mf"], "prueba")
        self.assertEqual(etapas["Corporativo/Stratboost/esfera.3mf"], "empresarial")
        self.assertNotIn("_originales/viejo.3mf", etapas)


# ----------------------------------------------------------
#  1.2 Mover, deshacer y datos que siguen al diseño
# ----------------------------------------------------------
class Mover(ConCarpeta):

    def test_se_lleva_los_hermanos_y_crea_desahuciados(self):
        ok, msg, final, movidos = g.mover_diseno(self.carpeta, "gato.3mf", "Desahuciados")
        self.assertTrue(ok, msg)
        self.assertEqual(final, "Desahuciados/gato.3mf")
        self.assertEqual(msg, "Movido a Desahuciados")
        for nombre in ("gato.3mf", "gato.png", "gato.stl", "gato.3mf.bak",
                       "gato.3mf.v2.bak"):
            self.assertTrue(self.existe("Desahuciados/" + nombre), nombre)
            self.assertFalse(self.existe(nombre), nombre)
        # los que solo empiezan igual se quedan
        self.assertTrue(self.existe("gato.v2.3mf"))
        self.assertTrue(self.existe("gatopardo.3mf"))
        self.assertEqual(len(movidos), 5)
        self.assertIn(["gato.png", "Desahuciados/gato.png"], movidos)

    def test_a_subcarpeta_y_a_la_raiz(self):
        ok, _, final, _ = g.mover_diseno(self.carpeta, "Pruebas de productos/huevo.3mf",
                                         "portacubiertos")
        self.assertTrue(ok)
        self.assertEqual(final, "portacubiertos/huevo.3mf")
        ok, msg, final, _ = g.mover_diseno(self.carpeta, final, "")
        self.assertTrue(ok, msg)
        self.assertEqual(final, "huevo.3mf")

    def test_choque_no_mueve_nada(self):
        tocar(self.carpeta / "Desahuciados" / "gato.png", b"otro")
        ok, msg, final, movidos = g.mover_diseno(self.carpeta, "gato.3mf", "Desahuciados")
        self.assertFalse(ok)
        self.assertIn("gato.png", msg)
        self.assertIn("Desahuciados", msg)
        self.assertEqual(movidos, [])
        self.assertTrue(self.existe("gato.3mf"))
        self.assertTrue(self.existe("gato.stl"))
        self.assertEqual((self.carpeta / "Desahuciados" / "gato.png").read_bytes(), b"otro")

    def test_rutas_fuera_o_invalidas(self):
        afuera = Path(tempfile.mkdtemp(prefix="galeria_afuera_"))
        try:
            for destino in ("../", "../" + afuera.name, str(afuera), "_originales",
                            "portacubiertos/../../x", "no_existe", "gato.png"):
                ok, msg, _, _ = g.mover_diseno(self.carpeta, "gato.3mf", destino)
                self.assertFalse(ok, destino)
                self.assertEqual(msg, "Ruta no válida", destino)
            ok, msg, _, _ = g.mover_diseno(self.carpeta, "../x.3mf", "Desahuciados")
            self.assertFalse(ok)
            self.assertEqual(list(afuera.iterdir()), [])
            self.assertTrue(self.existe("gato.3mf"))
        finally:
            shutil.rmtree(afuera, ignore_errors=True)

    def test_ya_esta_ahi(self):
        ok, msg, _, _ = g.mover_diseno(self.carpeta, "Pruebas de productos/huevo.3mf",
                                       "Pruebas de productos")
        self.assertFalse(ok)
        self.assertEqual(msg, "Ya está en En prueba")

    def test_lote_sigue_aunque_uno_falle(self):
        tocar(self.carpeta / "Desahuciados" / "gatopardo.3mf")
        res = g.mover_lote(self.carpeta, ["gato.3mf", "gatopardo.3mf",
                                          "portacubiertos/oleaje.3mf"], "Desahuciados")
        self.assertEqual([r["ok"] for r in res], [True, False, True])
        self.assertTrue(self.existe("gatopardo.3mf"))
        self.assertTrue(self.existe("Desahuciados/oleaje.3mf"))

    def test_deshacer_regresa_todo(self):
        _, _, _, movidos = g.mover_diseno(self.carpeta, "gato.3mf", "Desahuciados")
        res = g.deshacer_movidos(self.carpeta, movidos)
        self.assertTrue(all(r["ok"] for r in res))
        for nombre in ("gato.3mf", "gato.png", "gato.stl", "gato.3mf.bak",
                       "gato.3mf.v2.bak"):
            self.assertTrue(self.existe(nombre), nombre)
        self.assertEqual(list((self.carpeta / "Desahuciados").iterdir()), [])

    def test_deshacer_no_pisa_el_origen(self):
        _, _, _, movidos = g.mover_diseno(self.carpeta, "gato.3mf", "Desahuciados")
        tocar(self.carpeta / "gato.png", b"nuevo")
        res = {r["archivo"]: r for r in g.deshacer_movidos(self.carpeta, movidos)}
        self.assertFalse(res["gato.png"]["ok"])
        self.assertIn("origen", res["gato.png"]["mensaje"])
        self.assertTrue(res["gato.3mf"]["ok"])
        self.assertEqual((self.carpeta / "gato.png").read_bytes(), b"nuevo")
        self.assertTrue(self.existe("Desahuciados/gato.png"))

    def test_deshacer_rechaza_rutas_fuera(self):
        res = g.deshacer_movidos(self.carpeta, [["../fuera.3mf", "gato.3mf"],
                                               "basura", ["a"]])
        self.assertEqual(len(res), 1)
        self.assertFalse(res[0]["ok"])
        self.assertTrue(self.existe("gato.3mf"))

    def test_datos_siguen_al_diseno(self):
        c = self.carpeta
        g.guardar_ml(c, {"gato.3mf": {"link": "https://ml/x", "peso_g": 95}})
        (c / g.NOMBRE_ARCHIVO_NEGOCIO).write_text(json.dumps({
            "2026-11": {"gastos": [], "ventas": [
                {"archivo": "gato.3mf", "nombre": "gato", "unidades": 2,
                 "retorno": 100, "costo": 30},
                {"archivo": "gatopardo.3mf", "nombre": "gatopardo", "unidades": 1,
                 "retorno": 90, "costo": 30}]}}), encoding="utf-8")

        _, _, _, movidos = g.mover_diseno(c, "gato.3mf", "Desahuciados")
        ml = g.cargar_ml(c)
        self.assertNotIn("gato.3mf", ml)
        self.assertEqual(ml["Desahuciados/gato.3mf"]["peso_g"], 95)
        ventas = g.cargar_negocio(c)["2026-11"]["ventas"]
        self.assertEqual(ventas[0]["archivo"], "Desahuciados/gato.3mf")
        self.assertEqual(ventas[1]["archivo"], "gatopardo.3mf")

        g.deshacer_movidos(c, movidos)
        self.assertIn("gato.3mf", g.cargar_ml(c))
        self.assertEqual(g.cargar_negocio(c)["2026-11"]["ventas"][0]["archivo"],
                         "gato.3mf")

    def test_renombrar_y_eliminar_migran(self):
        c = self.carpeta
        g.guardar_ml(c, {"gato.3mf": {"link": "https://ml/x"}})
        (c / g.NOMBRE_ARCHIVO_NEGOCIO).write_text(json.dumps({
            "2026-12": {"gastos": [], "ventas": [
                {"archivo": "gato.3mf", "nombre": "gato", "retorno": 100}]}}),
            encoding="utf-8")
        g.migrar_datos(c, "gato.3mf", "michi.3mf")
        self.assertIn("michi.3mf", g.cargar_ml(c))
        self.assertEqual(g.cargar_negocio(c)["2026-12"]["ventas"][0]["archivo"],
                         "michi.3mf")
        # eliminar quita el vínculo pero no reescribe ventas pasadas
        g.migrar_datos(c, "michi.3mf", "")
        self.assertNotIn("michi.3mf", g.cargar_ml(c))
        self.assertEqual(g.cargar_negocio(c)["2026-12"]["ventas"][0]["archivo"],
                         "michi.3mf")

    def test_a_pruebas_lleva_los_hermanos(self):
        ok, msg, final, _ = g.mover_diseno(self.carpeta, "gato.3mf", "Pruebas de productos")
        self.assertTrue(ok, msg)
        self.assertEqual(final, "Pruebas de productos/gato.3mf")
        self.assertTrue(self.existe("Pruebas de productos/gato.png"))


class Subcarpetas(ConCarpeta):

    def test_crea_una_valida(self):
        ok, msg, ruta = g.crear_subcarpeta(self.carpeta, "  macetas ")
        self.assertTrue(ok, msg)
        self.assertEqual(ruta, "macetas")
        self.assertTrue((self.carpeta / "macetas").is_dir())
        self.assertIn("macetas", [d["ruta"] for d in g.destinos(self.carpeta)])

    def test_rechaza_nombres(self):
        antes = sorted(p.name for p in self.carpeta.iterdir())
        for nombre in ("", "   ", "../x", "a/b", "a\\b", "_oculta", ".oculta",
                       "Desahuciados", "corporativo", "Pruebas de productos",
                       'mal"nombre', "x" * 81, None, 5):
            ok, msg, ruta = g.crear_subcarpeta(self.carpeta, nombre)
            self.assertFalse(ok, nombre)
            self.assertEqual(msg, "Ese nombre no se puede usar", nombre)
        self.assertEqual(sorted(p.name for p in self.carpeta.iterdir()), antes)

    def test_no_duplica(self):
        ok, msg, _ = g.crear_subcarpeta(self.carpeta, "portacubiertos")
        self.assertFalse(ok)
        self.assertIn("Ya existe", msg)


# ----------------------------------------------------------
#  1.3 Rutas HTTP
# ----------------------------------------------------------
class RutasHTTP(ConCarpeta):

    def setUp(self):
        super().setUp()
        g.Handler.carpeta = self.carpeta
        g.Handler.carpeta_descargas = self.carpeta / "_descargas"
        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), g.Handler)
        self.base = "http://127.0.0.1:%d" % self.servidor.server_address[1]
        self.hilo = threading.Thread(target=self.servidor.serve_forever, daemon=True)
        self.hilo.start()

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        super().tearDown()

    def get(self, ruta):
        with urllib.request.urlopen(self.base + ruta, timeout=10) as r:
            return r.status, r.headers.get("Content-Type"), r.read()

    def post(self, ruta, cuerpo):
        pedido = urllib.request.Request(
            self.base + ruta, data=json.dumps(cuerpo).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(pedido, timeout=10) as r:
            return json.loads(r.read())

    def test_designs_trae_destinos_y_etapas(self):
        _, _, cuerpo = self.get("/api/designs")
        datos = json.loads(cuerpo)
        self.assertEqual(datos["etapas"]["empresarial"], "Corporativo")
        self.assertIn("Desahuciados", [d["ruta"] for d in datos["destinos"]])
        etapas = {d["archivo"]: d["etapa"] for d in datos["disenos"]}
        self.assertEqual(etapas["Pruebas de productos/huevo.3mf"], "prueba")

    def test_mover_y_deshacer(self):
        r = self.post("/api/mover_a", {"archivos": ["gato.3mf", "gatopardo.3mf"],
                                       "destino": "Desahuciados"})
        self.assertTrue(r["ok"])
        self.assertEqual([x["ok"] for x in r["resultados"]], [True, True])
        self.assertTrue(self.existe("Desahuciados/gato.stl"))
        movidos = [p for x in r["resultados"] for p in x["movidos"]]
        d = self.post("/api/deshacer_mover", {"movidos": movidos})
        self.assertTrue(all(x["ok"] for x in d["resultados"]))
        self.assertTrue(self.existe("gato.stl"))
        self.assertTrue(self.existe("gatopardo.3mf"))

    def test_mover_destino_invalido(self):
        r = self.post("/api/mover_a", {"archivos": ["gato.3mf"], "destino": "../"})
        self.assertFalse(r["resultados"][0]["ok"])
        r = self.post("/api/mover_a", {"archivos": ["gato.3mf"], "destino": 3})
        self.assertFalse(r["ok"])
        self.assertTrue(self.existe("gato.3mf"))

    def test_carpeta_nueva(self):
        r = self.post("/api/carpeta_nueva", {"nombre": "macetas"})
        self.assertTrue(r["ok"])
        self.assertEqual(r["ruta"], "macetas")
        r = self.post("/api/carpeta_nueva", {"nombre": "../macetas"})
        self.assertFalse(r["ok"])

    def test_mover_pruebas_ya_no_existe(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post("/api/mover_pruebas", {"archivo": "gato.3mf"})
        self.assertEqual(e.exception.code, 404)
        e.exception.close()
        self.assertTrue(self.existe("gato.3mf"))

    def test_pagina_trae_las_etapas(self):
        _, _, cuerpo = self.get("/")
        html = cuerpo.decode("utf-8")
        for clave in ("tab-cargados", "tab-prueba", "tab-empresarial",
                      "tab-desahuciados", "modalMover", "barraMoverA",
                      "galeria.vista", "tab-finanzas", "panelFinanzas",
                      "finGuardar", "/api/finanzas/csv"):
            self.assertIn(clave, html)
        self.assertNotIn("moverAPruebas", html)
        self.assertNotIn("tab-pendientes", html)

    def test_logo(self):
        if not g.LOGO_MARCA.exists():
            self.skipTest("no hay marca/logo_oficial.jpg en este checkout")
        estado, tipo, cuerpo = self.get("/marca/logo")
        self.assertEqual(estado, 200)
        self.assertEqual(tipo, "image/jpeg")
        self.assertTrue(cuerpo.startswith(b"\xff\xd8"))


# ----------------------------------------------------------
#  FINANZAS: registro de compras en ~/.catalogo3d/finanzas (HOME temporal)
# ----------------------------------------------------------
import base64  # noqa: E402
import csv  # noqa: E402
import io  # noqa: E402
import stat  # noqa: E402

import finanzas  # noqa: E402


def compra(**cambios):
    c = {"fecha": "2026-12-04", "proveedor": "MercadoLibre", "categoria": "Filamento",
         "concepto": "PLA Bambu negro mate 4 rollos", "cantidad": 4, "unidad": "kg",
         "monto": 1249, "factura": True, "nota": ""}
    c.update(cambios)
    return c


def permisos(ruta: Path) -> int:
    return stat.S_IMODE(ruta.stat().st_mode)


class ConFinanzas(unittest.TestCase):
    def setUp(self):
        self.assertTrue(str(finanzas.directorio()).startswith(_HOME_PRUEBA))
        shutil.rmtree(finanzas.directorio(), ignore_errors=True)


class RegistroDeCompras(ConFinanzas):

    def test_sin_registro_esta_vacio(self):
        datos = finanzas.cargar()
        self.assertEqual(datos["compras"], [])
        self.assertFalse(datos["pendiente"])

    def test_faltan_fecha_concepto_y_monto(self):
        ok, c, errores = finanzas.guardar_compra(compra(fecha="", concepto="  ", monto=""))
        self.assertFalse(ok)
        self.assertIsNone(c)
        self.assertEqual(set(errores), {"fecha", "concepto", "monto"})
        self.assertFalse(finanzas.ruta_registro().exists())

    def test_monto_cero_negativo_o_texto(self):
        for monto, motivo in ((0, "mayor a cero"), (-10, "mayor a cero"),
                              ("abc", "número"), ("0", "mayor a cero"), (True, "número")):
            ok, _, errores = finanzas.guardar_compra(compra(monto=monto))
            self.assertFalse(ok, monto)
            self.assertIn(motivo, errores["monto"], monto)

    def test_fecha_y_listas_invalidas(self):
        _, _, errores = finanzas.guardar_compra(
            compra(fecha="2026-13-40", proveedor="Liverpool", categoria="Comida",
                   cantidad=-1, unidad="litro"))
        self.assertEqual(set(errores), {"fecha", "proveedor", "categoria", "cantidad", "unidad"})

    def test_alta_limpia_los_datos(self):
        ok, c, errores = finanzas.guardar_compra(
            compra(monto="$1,249.50", proveedor="mercadolibre", categoria="paqueteria",
                   unidad="", cantidad="", factura="sí"))
        self.assertTrue(ok, errores)
        self.assertRegex(c["id"], r"^c_[0-9a-f]{10}$")
        self.assertEqual(c["monto"], 1249.5)
        self.assertEqual(c["proveedor"], "MercadoLibre")
        self.assertEqual(c["categoria"], "Paquetería")
        self.assertIsNone(c["cantidad"])
        self.assertIsNone(c["unidad"])
        self.assertTrue(c["factura"])
        self.assertIsNotNone(c["creada"])
        self.assertIsNone(c["editada"])
        datos = finanzas.cargar()
        self.assertTrue(datos["pendiente"])
        self.assertEqual([x["id"] for x in datos["compras"]], [c["id"]])

    def test_filamento_sin_unidad_va_en_kg(self):
        _, c, _ = finanzas.guardar_compra(compra(unidad=None))
        self.assertEqual(c["unidad"], "kg")

    def test_edicion_conserva_id_y_creada(self):
        _, c, _ = finanzas.guardar_compra(compra())
        ok, e, _ = finanzas.guardar_compra(dict(c, monto=1300, concepto="PLA gris"))
        self.assertTrue(ok)
        self.assertEqual(e["id"], c["id"])
        self.assertEqual(e["creada"], c["creada"])
        self.assertIsNotNone(e["editada"])
        compras = finanzas.cargar()["compras"]
        self.assertEqual(len(compras), 1)
        self.assertEqual((compras[0]["monto"], compras[0]["concepto"]), (1300, "PLA gris"))

    def test_editar_una_que_ya_no_existe(self):
        ok, _, errores = finanzas.guardar_compra(compra(id="c_0123456789"))
        self.assertFalse(ok)
        self.assertIn("id", errores)

    def test_ordenadas_por_fecha(self):
        for f in ("2026-12-20", "2026-12-01", "2026-11-30"):
            finanzas.guardar_compra(compra(fecha=f))
        self.assertEqual([c["fecha"] for c in finanzas.cargar()["compras"]],
                         ["2026-11-30", "2026-12-01", "2026-12-20"])

    def test_permisos_600_y_700(self):
        finanzas.guardar_compra(compra())
        self.assertEqual(permisos(finanzas.directorio()), 0o700)
        self.assertEqual(permisos(finanzas.ruta_registro()), 0o600)
        self.assertEqual(list(finanzas.directorio().glob("*.tmp")), [])

    def test_borrar(self):
        _, c, _ = finanzas.guardar_compra(compra())
        self.assertTrue(finanzas.borrar_compra(c["id"]))
        self.assertFalse(finanzas.borrar_compra(c["id"]))
        self.assertEqual(finanzas.cargar()["compras"], [])

    def test_registro_danado_no_se_pisa(self):
        finanzas.directorio().mkdir(parents=True)
        finanzas.ruta_registro().write_text("{roto", encoding="utf-8")
        with self.assertRaises(finanzas.RegistroDanado):
            finanzas.guardar_compra(compra())
        self.assertEqual(finanzas.ruta_registro().read_text(encoding="utf-8"), "{roto")


class ComprobantesResumenYCsv(ConFinanzas):

    def test_comprobante_se_guarda_y_se_borra_con_la_compra(self):
        _, c, _ = finanzas.guardar_compra(compra())
        b64 = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4 hola").decode()
        ok, msg = finanzas.guardar_comprobante(c["id"], "factura.PDF", b64)
        self.assertTrue(ok, msg)
        ruta, tipo = finanzas.ruta_comprobante(c["id"])
        self.assertEqual((ruta.name, tipo), (c["id"] + ".pdf", "application/pdf"))
        self.assertEqual(ruta.read_bytes(), b"%PDF-1.4 hola")
        self.assertEqual(permisos(ruta), 0o600)
        # otro comprobante reemplaza al anterior
        ok, _ = finanzas.guardar_comprobante(c["id"], "foto.jpeg",
                                             base64.b64encode(b"\xff\xd8jpg").decode())
        self.assertTrue(ok)
        self.assertFalse(ruta.exists())
        self.assertEqual(finanzas.ruta_comprobante(c["id"])[0].name, c["id"] + ".jpg")
        finanzas.borrar_compra(c["id"])
        self.assertEqual(list(finanzas.carpeta_comprobantes().iterdir()), [])

    def test_comprobante_tipo_y_tamano_rechazados(self):
        _, c, _ = finanzas.guardar_compra(compra())
        poco = base64.b64encode(b"x").decode()
        self.assertEqual(finanzas.guardar_comprobante(c["id"], "virus.exe", poco),
                         (False, finanzas.MSG_COMPROBANTE))
        grande = base64.b64encode(b"\0" * (finanzas.MAX_COMPROBANTE + 1)).decode()
        self.assertEqual(finanzas.guardar_comprobante(c["id"], "foto.png", grande),
                         (False, finanzas.MSG_COMPROBANTE))
        self.assertFalse(finanzas.guardar_comprobante(c["id"], "foto.png", "no es base64!")[0])
        self.assertFalse(finanzas.guardar_comprobante("c_0123456789", "foto.png", poco)[0])
        self.assertIsNone(finanzas.ruta_comprobante(c["id"]))
        self.assertIsNone(finanzas.ruta_comprobante("../compras.json"))

    def test_resumen_del_mes(self):
        finanzas.guardar_compra(compra(monto=1000, cantidad=4))
        finanzas.guardar_compra(compra(monto=500, cantidad=1))
        finanzas.guardar_compra(compra(categoria="Paquetería", unidad="paquete",
                                       cantidad=100, monto=240.5))
        finanzas.guardar_compra(compra(fecha="2026-11-30", monto=999))
        r = finanzas.resumen_mes(finanzas.cargar()["compras"], "2026-12")
        self.assertEqual(r["n"], 3)
        self.assertEqual(r["total"], 1740.5)
        self.assertEqual(r["por_categoria"], {"Filamento": 1500, "Paquetería": 240.5})
        self.assertEqual(r["filamento_kg"], 5)
        self.assertEqual(r["precio_kg"], 300)
        vacio = finanzas.resumen_mes([], "2026-12")
        self.assertEqual((vacio["total"], vacio["precio_kg"]), (0, None))

    def test_csv_legible_en_excel(self):
        finanzas.guardar_compra(compra(concepto="=HYPERLINK(\"x\")", nota="pagó, con «tarjeta»"))
        texto = finanzas.a_csv(finanzas.cargar()["compras"])
        self.assertTrue(texto.startswith("﻿"))
        filas = list(csv.reader(io.StringIO(texto[1:])))
        self.assertEqual(filas[0], finanzas.COLUMNAS_CSV)
        fila = dict(zip(filas[0], filas[1]))
        self.assertEqual(fila["Monto"], "1249.00")
        self.assertEqual(fila["Cantidad"], "4")
        self.assertEqual(fila["Factura"], "Sí")
        self.assertEqual(fila["Nota"], "pagó, con «tarjeta»")
        self.assertTrue(fila["Concepto"].startswith("'="))


class ServidorFinanzas(ConFinanzas):
    """El mismo servidor de RutasHTTP, sin repetir sus pruebas."""
    get = RutasHTTP.get
    post = RutasHTTP.post

    def setUp(self):
        super().setUp()
        ConCarpeta.setUp(self)      # una carpeta de diseños temporal
        g.Handler.carpeta = self.carpeta
        g.Handler.carpeta_descargas = self.carpeta / "_descargas"
        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), g.Handler)
        self.base = "http://127.0.0.1:%d" % self.servidor.server_address[1]
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        shutil.rmtree(self.carpeta, ignore_errors=True)


class FinanzasHTTP(ServidorFinanzas):

    def test_alta_edicion_y_borrado(self):
        r = self.post("/api/finanzas/guardar", {"compra": compra(monto="")})
        self.assertFalse(r["ok"])
        self.assertIn("monto", r["errores"])

        r = self.post("/api/finanzas/guardar", {"compra": compra()})
        self.assertTrue(r["ok"])
        ident = r["compra"]["id"]
        r = self.post("/api/finanzas/guardar", {"compra": dict(r["compra"], monto=1500)})
        self.assertTrue(r["ok"])
        self.assertEqual(r["compra"]["id"], ident)

        _, _, cuerpo = self.get("/api/finanzas")
        datos = json.loads(cuerpo)
        self.assertTrue(datos["ok"])
        self.assertEqual([(c["id"], c["monto"]) for c in datos["compras"]], [(ident, 1500)])
        self.assertTrue(datos["pendiente"])
        self.assertIn("Filamento", datos["catalogos"]["categorias"])

        r = self.post("/api/finanzas/borrar", {"id": ident})
        self.assertTrue(r["ok"])
        self.assertEqual(json.loads(self.get("/api/finanzas")[2])["compras"], [])

    def test_comprobante_y_csv(self):
        ident = self.post("/api/finanzas/guardar", {"compra": compra()})["compra"]["id"]
        r = self.post("/api/finanzas/comprobante",
                      {"id": ident, "nombre": "ticket.png",
                       "base64": base64.b64encode(b"\x89PNG prueba").decode()})
        self.assertTrue(r["ok"], r)
        estado, tipo, cuerpo = self.get("/api/finanzas/comprobante?id=" + ident)
        self.assertEqual((estado, tipo, cuerpo), (200, "image/png", b"\x89PNG prueba"))
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.get("/api/finanzas/comprobante?id=../compras.json")
        self.assertEqual(e.exception.code, 404)
        e.exception.close()

        estado, tipo, cuerpo = self.get("/api/finanzas/csv")
        self.assertEqual(estado, 200)
        self.assertTrue(tipo.startswith("text/csv"))
        self.assertTrue(cuerpo.startswith("﻿".encode("utf-8")))
        self.assertIn(ident, cuerpo.decode("utf-8"))


# ----------------------------------------------------------
#  GOOGLE SHEETS, con una hoja de mentiras (sin red)
# ----------------------------------------------------------
URL_HOJA = "https://script.google.com/macros/s/AKfycbPrueba_123-abc/exec"


class _Respuesta:
    def __init__(self, texto):
        self.texto = texto.encode("utf-8")

    def read(self):
        return self.texto

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class HojaFalsa:
    """Se porta como finanzas_sheets.gs: valida la clave, contesta «leer»
    con sus filas y, al «reemplazar», queda con las compras (con id) y las
    filas por revisar (sin id), como la hoja de verdad."""

    def __init__(self, clave, filas=None, version=finanzas.VERSION_SCRIPT):
        self.clave = clave
        self.filas = list(filas or [])
        self.version = version        # None = script de antes de la versión 2
        self.sin_red = False
        self.cruda = None
        self.acciones = []
        self.compras = None
        self.por_revisar = None
        self.deuda = None
        self.pestanas = {}            # nombre → valores, para la acción «valores»
        self.escrituras = []          # pedidos «semanas» y «facturas»

    def __call__(self, pedido, timeout=None):
        assert timeout == finanzas.TIEMPO_ESPERA
        assert pedido.get_method() == "POST"
        if self.sin_red:
            raise urllib.error.URLError("sin red")
        if self.cruda is not None:
            return _Respuesta(self.cruda)
        cuerpo = json.loads(pedido.data)
        self.acciones.append(cuerpo.get("accion"))
        if cuerpo.get("secreto") != self.clave:
            resp = {"ok": False, "error": "clave"}
        elif cuerpo["accion"] == "leer":
            resp = {"ok": True, "filas": [dict(f) for f in self.filas]}
        elif cuerpo["accion"] == "valores":
            if self.version is None:
                resp = {"ok": False, "error": "accion"}
            elif cuerpo.get("hoja") in self.pestanas:
                resp = {"ok": True, "valores": json.loads(json.dumps(self.pestanas[cuerpo["hoja"]]))}
            else:
                resp = {"ok": False, "error": "hoja", "pestanas": list(self.pestanas)}
        elif cuerpo["accion"] in ("semanas", "facturas"):
            if self.version is None or self.version < 4:
                resp = {"ok": False, "error": "accion"}
            else:
                self.escrituras.append(cuerpo)
                if cuerpo["accion"] == "semanas":
                    for nombre, llave in (("Semanas", "semanas"), ("Ventas por semana", "ventas"),
                                          ("Opiniones", "opiniones")):
                        quedan = [f for f in self.pestanas.get(nombre, [])
                                  if f[0] not in cuerpo["claves"]]
                        self.pestanas[nombre] = cuerpo[llave] + quedan
                else:
                    quedan = [f for f in self.pestanas.get("Facturas", []) if f[0] != cuerpo["mes"]]
                    self.pestanas["Facturas"] = cuerpo["filas"] + quedan
                resp = {"ok": True}
        else:
            self.compras = cuerpo["compras"]
            self.por_revisar = cuerpo["por_revisar"]
            self.deuda = cuerpo.get("deuda")
            self.filas = [dict(c) for c in self.compras] + [dict(f) for f in self.por_revisar]
            resp = {"ok": True}
        if self.version is not None:
            resp["version"] = self.version
        return _Respuesta(json.dumps(resp))


class SincronizarConSheets(ConFinanzas):

    def setUp(self):
        super().setUp()
        self._abrir_real = finanzas._abrir

    def tearDown(self):
        finanzas._abrir = self._abrir_real

    def conectar(self, filas=None):
        self.hoja = HojaFalsa(finanzas.secreto(), filas)
        finanzas._abrir = self.hoja
        r = finanzas.guardar_conexion(URL_HOJA)
        self.assertTrue(r["ok"], r)
        return r

    def test_sin_conectar(self):
        r = finanzas.sincronizar()
        self.assertEqual((r["ok"], r["conectado"]), (False, False))
        self.assertIsNone(finanzas.leer_conexion())

    def test_url_que_no_es_del_script(self):
        finanzas._abrir = HojaFalsa(finanzas.secreto())
        for url in ("https://evil.com/macros/s/x/exec", "http://script.google.com/macros/s/x/exec",
                    "https://script.google.com/macros/s/x/edit", ""):
            r = finanzas.guardar_conexion(url)
            self.assertFalse(r["ok"], url)
            self.assertEqual(r["mensaje"], finanzas.MSG_URL)
        self.assertIsNone(finanzas.leer_conexion())
        self.assertTrue(finanzas.RE_URL_SCRIPT.match(
            "https://script.google.com/a/saviaraiz.com/macros/s/AKfy-cb_1/exec"))

    def test_conectar_manda_todo_y_guarda_la_clave_en_600(self):
        _, a, _ = finanzas.guardar_compra(compra())
        _, b, _ = finanzas.guardar_compra(compra(concepto="Bolsas", categoria="Paquetería"))
        r = self.conectar()
        self.assertIn("2 compras", r["mensaje"])
        self.assertEqual(self.hoja.acciones, ["leer", "leer", "reemplazar"])
        self.assertEqual(sorted(c["id"] for c in self.hoja.compras), sorted([a["id"], b["id"]]))
        self.assertNotIn("creada", self.hoja.compras[0])     # solo lo que va en la hoja
        self.assertFalse(finanzas.cargar()["pendiente"])
        self.assertIsNotNone(finanzas.cargar()["ultima_sync"])
        self.assertEqual(finanzas.leer_conexion()["url"], URL_HOJA)
        self.assertEqual(permisos(finanzas.ruta_conexion()), 0o600)

    def test_sin_red_queda_pendiente_y_se_manda_despues(self):
        self.conectar()
        finanzas.guardar_compra(compra())
        self.hoja.sin_red = True
        r = finanzas.sincronizar()
        self.assertFalse(r["ok"])
        self.assertTrue(r["sin_red"])
        self.assertIn("pendiente", r["mensaje"])
        self.assertTrue(finanzas.cargar()["pendiente"])
        self.hoja.sin_red = False
        r = finanzas.sincronizar()
        self.assertTrue(r["ok"], r)
        self.assertFalse(finanzas.cargar()["pendiente"])
        self.assertEqual(len(self.hoja.compras), 1)

    def test_fila_nueva_de_la_hoja_entra_y_la_repetida_se_salta(self):
        _, a, _ = finanzas.guardar_compra(compra())
        self.conectar()
        self.hoja.filas += [
            {"fecha": "4/12/2026", "proveedor": "Liverpool", "categoria": "paqueteria",
             "concepto": "Cinta canela", "cantidad": 6, "unidad": "rollos",
             "monto": "$120.50", "factura": "Sí", "nota": "", "id": ""},
            {"fecha": a["fecha"], "proveedor": "MercadoLibre", "categoria": "Filamento",
             "concepto": a["concepto"].upper(), "monto": a["monto"], "id": ""},
        ]
        r = finanzas.sincronizar()
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["entraron"], r["saltadas"], r["por_revisar"]), (1, 1, 0))
        self.assertIn("1 entró de la hoja", r["mensaje"])
        nueva = next(c for c in finanzas.cargar()["compras"] if c["concepto"] == "Cinta canela")
        self.assertEqual((nueva["fecha"], nueva["proveedor"], nueva["categoria"], nueva["monto"]),
                         ("2026-12-04", "Otro", "Paquetería", 120.5))
        self.assertEqual(nueva["nota"], "Proveedor: Liverpool · Unidad: rollos")
        self.assertTrue(nueva["factura"])
        # la hoja quedó con las dos compras, ya con id; la repetida desapareció
        self.assertEqual(len(self.hoja.compras), 2)
        self.assertTrue(all(c["id"] for c in self.hoja.filas))
        r = finanzas.sincronizar()
        self.assertEqual((r["entraron"], r["saltadas"]), (0, 0))
        self.assertEqual(len(finanzas.cargar()["compras"]), 2)

    def test_lo_cambiado_en_la_hoja_sobre_filas_con_id_se_pisa(self):
        _, a, _ = finanzas.guardar_compra(compra())
        self.conectar()
        self.hoja.filas[0]["monto"] = 1
        finanzas.sincronizar()
        self.assertEqual(self.hoja.compras[0]["monto"], a["monto"])
        self.assertEqual(len(finanzas.cargar()["compras"]), 1)

    def test_fila_que_no_se_puede_tomar_no_se_pierde(self):
        self.conectar()
        self.hoja.filas.append({"fecha": "2026-12-04", "concepto": "Lija", "monto": "", "id": ""})
        r = finanzas.sincronizar()
        self.assertEqual((r["entraron"], r["por_revisar"]), (0, 1))
        self.assertIn("Falta el monto", self.hoja.por_revisar[0]["motivo"])
        self.assertEqual(finanzas.cargar()["compras"], [])
        # sigue en la hoja (pestaña «Por revisar») en la siguiente vuelta
        r = finanzas.sincronizar()
        self.assertEqual(r["por_revisar"], 1)
        # se corrige en la hoja y entra
        self.hoja.filas[-1]["monto"] = 85
        r = finanzas.sincronizar()
        self.assertEqual((r["entraron"], r["por_revisar"]), (1, 0))
        self.assertEqual(self.hoja.por_revisar, [])

    def test_clave_rechazada(self):
        finanzas._abrir = HojaFalsa("otra-clave-que-no-es-la-buena")
        r = finanzas.guardar_conexion(URL_HOJA)
        self.assertFalse(r["ok"])
        self.assertIn("rechazó la clave", r["mensaje"])
        self.assertIsNone(finanzas.leer_conexion())

    def test_respuesta_que_no_es_json(self):
        hoja = HojaFalsa(finanzas.secreto())
        hoja.cruda = "<html>Inicia sesión</html>"
        finanzas._abrir = hoja
        r = finanzas.guardar_conexion(URL_HOJA)
        self.assertFalse(r["ok"])
        self.assertIn("Cualquier usuario", r["mensaje"])

    def test_script_trae_la_clave_y_el_repo_no(self):
        clave = finanzas.secreto()
        self.assertGreaterEqual(len(clave), 20)
        script = finanzas.script_apps()
        self.assertIn("const SECRETO = '%s';" % clave, script)
        self.assertNotIn("__SECRETO__", script)
        self.assertIn("__SECRETO__", finanzas.ARCHIVO_SCRIPT.read_text(encoding="utf-8"))
        self.assertEqual(finanzas.secreto(), clave)     # no cambia de una vez a otra

    def test_por_http(self):
        hoja = HojaFalsa(finanzas.secreto())
        finanzas._abrir = hoja
        g.Handler.carpeta = Path(tempfile.mkdtemp(prefix="galeria_disenos_"))
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), g.Handler)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % servidor.server_address[1]

        def post(ruta, cuerpo):
            pedido = urllib.request.Request(base + ruta, data=json.dumps(cuerpo).encode(),
                                            headers={"Content-Type": "application/json"})
            with self._abrir_real(pedido, timeout=10) as r:
                return json.loads(r.read())
        try:
            with self._abrir_real(base + "/api/finanzas/conexion", timeout=10) as r:
                datos = json.loads(r.read())
            self.assertFalse(datos["conectado"])
            self.assertIn(finanzas.secreto(), datos["script"])
            post("/api/finanzas/guardar", {"compra": compra()})
            r = post("/api/finanzas/conexion", {"url": URL_HOJA})
            self.assertTrue(r["ok"], r)
            self.assertEqual(len(hoja.compras), 1)
            r = post("/api/finanzas/sincronizar", {})
            self.assertTrue(r["ok"], r)
            with self._abrir_real(base + "/api/finanzas", timeout=10) as resp:
                datos = json.loads(resp.read())
            self.assertTrue(datos["conectado"])
            self.assertFalse(datos["pendiente"])
        finally:
            servidor.shutdown()
            servidor.server_close()
            shutil.rmtree(g.Handler.carpeta, ignore_errors=True)


class HojaVersion2(SincronizarConSheets):
    """Estado, abonado y saldo en la hoja, la pestaña Deuda, filas
    pendientes desde la hoja y el aviso de script viejo (Req. 7.12, 7.13)."""

    def bloque(self, titulo):
        return next(b for b in self.hoja.deuda["bloques"] if b["titulo"].startswith(titulo))

    def test_script_viejo_no_conecta_ni_escribe(self):
        finanzas.guardar_compra(compra())
        finanzas._abrir = HojaFalsa(finanzas.secreto(), version=None)
        r = finanzas.guardar_conexion(URL_HOJA)
        self.assertFalse(r["ok"])
        self.assertTrue(r["viejo"])
        self.assertIn("script de la hoja es viejo", r["mensaje"])
        self.assertIsNone(finanzas.leer_conexion())
        # ya conectado y alguien pega encima el script de antes
        self.conectar()
        finanzas.guardar_compra(compra(concepto="Bolsas"))
        self.hoja.version = None
        self.hoja.acciones = []
        r = finanzas.sincronizar()
        self.assertEqual((r["ok"], r["viejo"]), (False, True))
        self.assertEqual(self.hoja.acciones, ["leer"])          # no escribió
        self.assertTrue(finanzas.cargar()["pendiente"])
        # la versión 2 tampoco: borraba filas escritas durante la sincronización
        self.hoja.version = 2
        self.assertTrue(finanzas.sincronizar()["viejo"])
        self.hoja.version = finanzas.VERSION_SCRIPT
        self.assertTrue(finanzas.sincronizar()["ok"])

    def test_filas_llevan_estado_abonado_y_saldo(self):
        _, pagada, _ = finanzas.guardar_compra(compra())
        _, cajas, _ = finanzas.guardar_compra(compra(fecha="2026-11-01", concepto="Cajas",
                                                     monto=900, credito=True))
        _, impresora, _ = finanzas.guardar_compra(compra(fecha="2026-11-10", concepto="Impresora",
                                                         monto=12000, credito=True, meses=12))
        finanzas.abonar("2026-12-05", 300, "ML")
        finanzas.abonar("2026-12-05", 1000, "", compra=impresora["id"])
        self.conectar()
        por_id = {c["id"]: c for c in self.hoja.compras}
        self.assertEqual({k: por_id[pagada["id"]][k] for k in ("estado", "abonado", "saldo", "meses")},
                         {"estado": "Pagada", "abonado": None, "saldo": 0, "meses": None})
        self.assertEqual({k: por_id[cajas["id"]][k] for k in ("estado", "abonado", "saldo")},
                         {"estado": "Pendiente", "abonado": 300, "saldo": 600})
        self.assertEqual(por_id[impresora["id"]]["meses"], 12)
        self.assertNotIn("creada", por_id[cajas["id"]])
        # la pestaña Deuda llega calculada
        self.assertEqual(self.bloque("Lo que debes")["filas"][0], ["Total", 11600])
        self.assertEqual(self.bloque("Lo que debes")["filas"][1][1], "Cajas · 1 nov")
        self.assertEqual(self.bloque("Fila de pago")["filas"],
                         [[1, "2026-11-01", "Cajas", 900, 300, 600]])
        self.assertEqual(self.bloque("A meses")["filas"],
                         [["2026-11-10", "Impresora", 12000, 12, 1000, 1, 11, 11000]])
        self.assertEqual([f[3] for f in self.bloque("Abonos del día")["filas"]],
                         ["Cajas 1 nov $300", "Impresora 10 nov $1,000"])
        cierre = self.bloque("Cierre por mes")["filas"]
        self.assertEqual(cierre[0], ["2026-11", 12900, 0, 12900])
        self.assertEqual(cierre[1][0], "2026-12")
        self.assertEqual(cierre[1][3], 11600)
        # cada bloque es parejo: el script escribe rectángulos
        for b in self.hoja.deuda["bloques"]:
            for f in b["filas"]:
                self.assertEqual(len(f), len(b["columnas"]) or 2, b["titulo"])

    def test_pagar_toda_una_compra_la_deja_pagada_en_la_hoja(self):
        _, cajas, _ = finanzas.guardar_compra(compra(concepto="Cajas", monto=900, credito=True))
        finanzas.abonar("2026-12-05", 900)
        self.conectar()
        c = self.hoja.compras[0]
        self.assertEqual((c["estado"], c["abonado"], c["saldo"]), ("Pagada", 900, 0))
        self.assertEqual(self.bloque("Fila de pago")["filas"], [])

    def test_fila_pendiente_de_la_hoja_entra_con_su_abono(self):
        self.conectar()
        self.hoja.filas += [
            {"fecha": "2026-11-20", "concepto": "Tarros", "monto": 1500, "estado": "Pendiente",
             "abonado": 400, "id": ""},
            {"fecha": "2026-11-21", "concepto": "Impresora", "monto": "12000", "estado": "pendiente",
             "abonado": "", "meses": 6, "id": ""},
            {"fecha": "2026-11-22", "concepto": "Cinta", "monto": 80, "estado": "Pagada",
             "abonado": 80, "id": ""},
        ]
        r = finanzas.sincronizar()
        self.assertEqual((r["entraron"], r["por_revisar"]), (3, 0), r)
        datos = finanzas.cargar()
        por_concepto = {c["concepto"]: c for c in datos["compras"]}
        s = finanzas.saldos(datos)
        tarros = por_concepto["Tarros"]
        self.assertTrue(tarros["credito"])
        self.assertEqual(s[tarros["id"]]["saldo"], 1100)
        self.assertEqual(len(datos["abonos"]), 1)
        self.assertEqual((datos["abonos"][0]["fecha"], datos["abonos"][0]["nota"]),
                         ("2026-11-20", "desde la hoja"))
        self.assertEqual(por_concepto["Impresora"]["meses"], 6)
        self.assertFalse(por_concepto["Cinta"]["credito"])
        # de vuelta en la hoja ya traen id, estado y saldo; la siguiente vuelta no duplica
        tarros_hoja = next(c for c in self.hoja.compras if c["concepto"] == "Tarros")
        self.assertEqual((tarros_hoja["estado"], tarros_hoja["saldo"]), ("Pendiente", 1100))
        r = finanzas.sincronizar()
        self.assertEqual(r["entraron"], 0)
        self.assertEqual(len(finanzas.cargar()["abonos"]), 1)

    def test_fila_marcada_como_leida_sigue_siendo_nueva(self):
        # una sincronización que leyó (y marcó) pero no llegó a escribir
        self.conectar()
        self.hoja.filas.append({"fecha": "2026-11-20", "concepto": "Arena", "monto": 90,
                                "id": finanzas.MARCA_LEIDA})
        r = finanzas.sincronizar()
        self.assertEqual(r["entraron"], 1, r)
        self.assertTrue(all(c["id"].startswith("c_") for c in self.hoja.compras))

    def test_fila_con_deuda_dudosa_se_queda_por_revisar(self):
        self.conectar()
        self.hoja.filas += [
            {"fecha": "2026-11-20", "concepto": "Tarros", "monto": 500, "estado": "Pendiente",
             "abonado": 800, "id": ""},
            {"fecha": "2026-11-20", "concepto": "Arena", "monto": 300, "estado": "a medias",
             "id": ""},
            {"fecha": "2026-11-20", "concepto": "Humus", "monto": 300, "estado": "Pendiente",
             "abonado": "mitad", "id": ""},
            {"fecha": "2026-11-20", "concepto": "Impresora", "monto": 9000, "estado": "Pendiente",
             "meses": 1, "id": ""},
        ]
        r = finanzas.sincronizar()
        self.assertEqual((r["entraron"], r["por_revisar"]), (0, 4))
        motivos = [f["motivo"] for f in self.hoja.por_revisar]
        self.assertIn("pasa del monto", motivos[0])
        self.assertIn("Pagada o Pendiente", motivos[1])
        self.assertIn("número", motivos[2])
        self.assertIn("meses", motivos[3])
        # lo escrito se conserva tal cual para corregirlo
        self.assertEqual((self.hoja.por_revisar[0]["estado"], self.hoja.por_revisar[0]["abonado"]),
                         ("Pendiente", 800))
        self.assertEqual(finanzas.cargar()["compras"], [])


# Forma de «Salvia gastos» con cifras y conceptos INVENTADOS: bloques con
# encabezado «Compra», subtotales sin concepto, un segundo encabezado que
# dice «Abril» pero trae fechas de mayo, una compra sin fecha, abono parcial,
# una fila «No» con saldo (descuadra) y una sin precio.
_E = [""] * 10
_ENC = ["Compra ", "Precio", "Fecha", "Pendiente de pago", "Abono de dinero", "Saldo pendiente",
        "", "", "Ventas concretadas"]
HISTORIAL_INVENTADO = [
    ["", "", "", "", "", "Total Deuda General", "$2.950,00", "", "Marzo", ""] + _ENC,
    _E + ["Lápices", "$100,00", "10/mar/2026", "No", "$100,00", "$0,00", "", "", "$900,00"],
    _E + ["Filamento x2", 400, "2026-03-12", "Si", 150, 250],
    _E + ["", "$500,00"],
    _E + ["Cajas", 200, "", "Si", "", 200],
    _E + ["", "$700,00"],
    [""] * 12,
    ["", "", "", "", "", "", "", "", "Abril", ""] + _ENC,
    _E + ["Impresora 3D", "$2.000,00", "02/abr/2026", "Si", "", "$2.000,00"],
    _E + ["Bolsas", 300, "03/abr/2026", "No", 100, 200],
    ["", "", "", "", "", "", "", "", "Abril", ""] + _ENC,
    _E + ["Tierra", 300, "01/may/2026", "Sí", "", 300],
    _E + ["Sin precio", "", "02/may/2026", "No"],
]


class Historial(ConFinanzas):
    """leer_historial: la hoja de gastos de siempre → compras propuestas
    (Req. 8.3–8.6)."""

    def leer(self, valores=HISTORIAL_INVENTADO, existentes=()):
        return finanzas.leer_historial(valores, existentes, "2026-12-06")

    def test_montos_y_fechas_como_vengan(self):
        for v, n in (("$2.471,00", 2471), ("$12.345,50", 12345.5), ("1,249.50", 1249.5),
                     ("$415,00", 415), ("-$4.210,00", -4210), (735, 735), ("", None), ("hola", None)):
            self.assertEqual(finanzas._monto_hoja(v), n, v)
        for v, iso in (("25/may/2026", "2026-05-25"), ("05/Jun/2026", "2026-06-05"),
                       ("5/6/2026", "2026-06-05"), ("2026-06-05", "2026-06-05"),
                       ("", None), ("ayer", None), ("31/feb/2026", None)):
            self.assertEqual(finanzas._fecha_historial(v), iso, v)

    def test_bloques_subtotales_y_mes_por_fechas(self):
        r = self.leer()
        self.assertEqual([c["concepto"] for c in r["compras"]],
                         ["Lápices", "Filamento x2", "Cajas", "Impresora 3D", "Bolsas", "Tierra"])
        # el segundo «Abril» trae fechas de mayo: va en mayo
        self.assertEqual([(m["mes"], m["n"], m["total"], m["deuda"]) for m in r["meses"]],
                         [("2026-03", 3, 700, 450), ("2026-04", 2, 2300, 2000), ("2026-05", 1, 300, 300)])
        self.assertEqual(r["avisos"], [{"fila": 13, "concepto": "Sin precio", "motivo": "no tiene precio"}])

    def test_sin_fecha_si_no_y_abono(self):
        c = {x["concepto"]: x for x in self.leer()["compras"]}
        self.assertEqual((c["Cajas"]["fecha"], c["Cajas"]["sin_fecha"]), ("2026-03-01", True))
        self.assertIn("sin fecha en la hoja", c["Cajas"]["nota"])
        self.assertIn("fila 5", c["Cajas"]["nota"])
        self.assertEqual((c["Filamento x2"]["credito"], c["Filamento x2"]["abonado"],
                          c["Filamento x2"]["saldo"]), (True, 150, 250))
        self.assertEqual((c["Lápices"]["credito"], c["Lápices"]["saldo"]), (False, 0))
        self.assertTrue(c["Tierra"]["credito"])             # «Sí» con acento
        self.assertEqual({k: v["categoria"] for k, v in c.items()},
                         {"Lápices": "Otro", "Filamento x2": "Filamento", "Cajas": "Paquetería",
                          "Impresora 3D": "Equipo", "Bolsas": "Paquetería", "Tierra": "Insumos"})

    def test_cuadre_dice_la_diferencia_y_por_que(self):
        r = self.leer()
        self.assertEqual((r["deuda"], r["total_hoja"], r["diferencia"], r["cuadra"]), (2750, 2950, 200, False))
        self.assertIn("diferencia de $200", r["frase"])
        self.assertEqual([(x["fila"], x["concepto"]) for x in r["causas"]], [(10, "Bolsas")])
        self.assertIn("dice «No»", r["causas"][0]["motivo"])
        # con la fila corregida (la hoja ya no le cuenta saldo), cuadra
        valores = json.loads(json.dumps(HISTORIAL_INVENTADO))
        valores[9][15] = 0
        valores[0][6] = "$2.750,00"
        r = self.leer(valores)
        self.assertTrue(r["cuadra"], r["frase"])
        self.assertIn("cuadra", r["frase"])
        # un peso abonado de más en una fila «No» se dice como tal
        valores[9][15] = -1
        self.assertIn("$1 pagado de más", self.leer(valores)["causas"][0]["motivo"])
        valores[9][15] = 0
        # sin «Total Deuda General» no inventa el cuadre
        r = self.leer(valores[1:])
        self.assertIsNone(r["total_hoja"])
        self.assertIn("no tiene «Total Deuda General»", r["frase"])

    def test_marca_las_que_ya_estan(self):
        ya = [{"fecha": "2026-04-02", "concepto": "impresora 3d", "monto": 2000}]
        r = self.leer(existentes=ya)
        self.assertEqual((r["nuevas"], r["duplicadas"]), (5, 1))
        # lo que entraría ya no cuenta la repetida; el cuadre sí (la hoja la cuenta)
        self.assertEqual((r["total_nuevas"], r["deuda_nuevas"], r["deuda"]), (1300, 750, 2750))
        self.assertTrue(next(c for c in r["compras"] if c["concepto"] == "Impresora 3D")["duplicada"])

    def test_hoja_sin_bloques(self):
        r = self.leer([["Concepto", "Costo"], ["PLA", 300]])
        self.assertEqual((r["n"], r["compras"]), (0, []))


class HistorialConHoja(SincronizarConSheets):
    """Ver e importar contra la hoja simulada (Req. 8.5–8.8)."""

    def conectar(self, filas=None):
        r = super().conectar(filas)
        self.hoja.pestanas = {"Salvia gastos": HISTORIAL_INVENTADO, "Costos": [["a"]]}
        return r

    def test_ver_no_guarda_nada(self):
        self.conectar()
        r = finanzas.historial("ver", "Salvia gastos")
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["n"], r["nuevas"], r["hoja"]), (6, 6, "Salvia gastos"))
        self.assertEqual(finanzas.cargar()["compras"], [])
        self.assertEqual(self.hoja.pestanas["Salvia gastos"], HISTORIAL_INVENTADO)

    def test_importar_con_categorias_elegidas_y_no_duplica(self):
        self.conectar()
        r = finanzas.historial("importar", "Salvia gastos",
                               {"2": "Insumos", "3": "no-existe", "x": "Equipo"})
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["importadas"], r["saltadas"]), (6, 0))
        self.assertIn("6 compras entraron", r["mensaje"])
        datos = finanzas.cargar()
        c = {x["concepto"]: x for x in datos["compras"]}
        self.assertEqual(c["Lápices"]["categoria"], "Insumos")          # la elegida
        self.assertEqual(c["Filamento x2"]["categoria"], "Filamento")   # inválida → propuesta
        self.assertEqual((c["Cajas"]["proveedor"], c["Cajas"]["credito"]), ("Otro", True))
        self.assertEqual(len(datos["abonos"]), 1)
        self.assertEqual((datos["abonos"][0]["fecha"], datos["abonos"][0]["nota"],
                          datos["abonos"][0]["partes"][0]["monto"]), ("2026-03-12", "historial", 150))
        self.assertEqual(finanzas.deuda(datos)["total"], 2750)
        self.assertEqual(finanzas.resumen_mes(datos["compras"], "2026-03")["total"], 700)
        # ya se mandaron a la hoja
        self.assertEqual(len(self.hoja.compras), 6)
        self.assertFalse(datos["pendiente"])
        # la segunda vez no duplica
        r = finanzas.historial("importar", "Salvia gastos", {})
        self.assertEqual((r["importadas"], r["saltadas"]), (0, 6))
        self.assertEqual(len(finanzas.cargar()["compras"]), 6)
        self.assertEqual(finanzas.historial("ver", "Salvia gastos")["nuevas"], 0)

    def test_pestana_que_no_existe_y_script_viejo(self):
        self.conectar()
        r = finanzas.historial("ver", "Gastos 2025")
        self.assertFalse(r["ok"])
        self.assertIn("No encontré la pestaña «Gastos 2025»", r["mensaje"])
        self.assertIn("Salvia gastos", r["mensaje"])
        self.hoja.version = None
        r = finanzas.historial("ver", "Salvia gastos")
        self.assertEqual((r["ok"], r["viejo"]), (False, True))
        self.assertEqual(finanzas.historial("borrar", "x")["ok"], False)

    def test_sin_conectar(self):
        r = finanzas.historial("ver")
        self.assertEqual((r["ok"], r["conectado"]), (False, False))

    def test_por_http(self):
        self.conectar()
        g.Handler.carpeta = Path(tempfile.mkdtemp(prefix="galeria_disenos_"))
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), g.Handler)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % servidor.server_address[1]

        def post(cuerpo):
            pedido = urllib.request.Request(base + "/api/finanzas/historial",
                                            data=json.dumps(cuerpo).encode(),
                                            headers={"Content-Type": "application/json"})
            with self._abrir_real(pedido, timeout=10) as r:
                return json.loads(r.read())
        try:
            r = post({"accion": "ver", "hoja": "Salvia gastos"})
            self.assertEqual((r["ok"], r["nuevas"]), (True, 6))
            r = post({"accion": "importar", "hoja": "Salvia gastos", "categorias": {"5": "Insumos"}})
            self.assertEqual(r["importadas"], 6)
            cajas = next(c for c in finanzas.cargar()["compras"] if c["concepto"] == "Cajas")
            self.assertEqual(cajas["categoria"], "Insumos")
        finally:
            servidor.shutdown()
            servidor.server_close()
            shutil.rmtree(g.Handler.carpeta, ignore_errors=True)


class ScriptDeLaHoja(unittest.TestCase):
    """finanzas_sheets.gs corrido en node contra una hoja de mentiras
    (pruebas_script_hoja.js): pestañas ajenas intactas, nombre alterno,
    columnas por encabezado, Deuda y «valores» de solo lectura (Req. 8.1, 8.2)."""

    def test_script_en_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("sin node: no se puede correr el script de la hoja")
        import subprocess
        aqui = Path(__file__).resolve().parent
        r = subprocess.run([node, str(aqui / "pruebas_script_hoja.js"),
                            str(aqui / "finanzas_sheets.gs")],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("todo bien", r.stdout)

    def test_misma_version_en_script_y_galeria(self):
        texto = finanzas.ARCHIVO_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("const VERSION = %d;" % finanzas.VERSION_SCRIPT, texto)


class Deuda(ConFinanzas):
    """Compras a crédito y abonos del día en cascada (Req. 7)."""

    def credito(self, fecha, concepto, monto, **extra):
        ok, c, errores = finanzas.guardar_compra(
            compra(fecha=fecha, concepto=concepto, monto=monto, credito=True,
                   categoria="Paquetería", cantidad="", unidad="", **extra))
        self.assertTrue(ok, errores)
        return c["id"]

    def saldo(self, ident):
        return finanzas.saldos(finanzas.cargar())[ident]

    def test_cascada_termina_la_primera_y_empieza_la_siguiente(self):
        vieja = self.credito("2026-11-01", "Cajas", 900)
        nueva = self.credito("2026-11-29", "Filamento", 500)
        r = finanzas.abonar("2026-12-01", 700)            # la más vieja primero
        self.assertTrue(r["ok"], r)
        self.assertEqual([(p["compra"], p["monto"]) for p in r["partes"]], [(vieja, 700)])
        # ahora la que ya tiene abonos va primero, aunque se marque otra
        r = finanzas.abonar("2026-12-05", 300, "depósito ML")
        self.assertEqual([(p["compra"], p["monto"], p["termina"], p["empieza"]) for p in r["partes"]],
                         [(vieja, 200, True, False), (nueva, 100, False, True)])
        self.assertEqual(r["sobrante"], 0)
        self.assertEqual(self.saldo(vieja), {"abonado": 900, "saldo": 0, "pagada_el": "2026-12-05"})
        self.assertEqual(self.saldo(nueva)["saldo"], 400)
        d = finanzas.deuda(finanzas.cargar(), hoy="2026-12-05")
        self.assertEqual(d["total"], 400)
        self.assertEqual(d["terminando"]["id"], nueva)
        self.assertEqual(d["abonos"][0]["nota"], "depósito ML")
        self.assertEqual([p["concepto"] for p in d["abonos"][0]["partes"]], ["Cajas", "Filamento"])

    def test_vista_previa_no_guarda(self):
        ident = self.credito("2026-11-01", "Cajas", 900)
        r = finanzas.abonar("2026-12-05", 300, vista_previa=True)
        self.assertTrue(r["ok"])
        self.assertEqual(r["partes"][0]["compra"], ident)
        self.assertIsNone(r["abono"])
        self.assertEqual(finanzas.cargar()["abonos"], [])

    def test_sobrante_y_fila_vacia(self):
        self.credito("2026-11-01", "Cajas", 100)
        r = finanzas.abonar("2026-12-05", 250)
        self.assertEqual((r["partes"][0]["monto"], r["sobrante"]), (100, 150))
        self.assertEqual(sum(p["monto"] for p in finanzas.cargar()["abonos"][0]["partes"]), 100)
        r = finanzas.abonar("2026-12-06", 50)
        self.assertFalse(r["ok"])
        self.assertIn("No hay compras pendientes", r["errores"]["monto"])

    def test_pagar_primero(self):
        vieja = self.credito("2026-11-01", "Cajas", 900)
        nueva = self.credito("2026-11-29", "Filamento", 500)
        otra = self.credito("2026-11-30", "Etiquetas", 80)
        self.assertTrue(finanzas.pagar_primero(nueva))
        self.assertTrue(finanzas.pagar_primero(otra))      # la última marcada va al frente
        orden = [c["id"] for c in finanzas.fila_de_pago(finanzas.cargar())]
        self.assertEqual(orden, [otra, nueva, vieja])
        self.assertFalse(finanzas.pagar_primero("c_0000000000"))

    def test_ordenar_la_fila(self):
        x = self.credito("2026-11-01", "Cajas", 900)
        y = self.credito("2026-11-05", "Bolsas", 300)
        z = self.credito("2026-11-09", "Tierra", 200)
        orden = lambda: [c["id"] for c in finanzas.deuda(finanzas.cargar())["fila"]]
        self.assertEqual(orden(), [x, y, z])
        self.assertTrue(finanzas.ordenar_fila([z, x]))         # y queda al final
        self.assertEqual(orden(), [z, x, y])
        p, _ = finanzas.repartir(finanzas.cargar(), 250)
        self.assertEqual([(q["compra"], q["monto"]) for q in p], [(z, 200), (x, 50)])
        # una compra nueva va después de las ya ordenadas
        w = self.credito("2026-10-01", "Vieja", 100)
        self.assertEqual(orden(), [z, x, y, w])
        self.assertFalse(finanzas.ordenar_fila(["c_noexiste00"]))
        self.assertFalse(finanzas.ordenar_fila("x"))
        self.assertTrue(finanzas.cargar()["pendiente"])

    def test_a_meses_fuera_de_la_cascada(self):
        maquina = self.credito("2026-06-05", "Impresora 3D", 24000, meses=12)
        cajas = self.credito("2026-11-01", "Cajas", 900)
        r = finanzas.abonar("2026-12-05", 300)
        self.assertEqual([p["compra"] for p in r["partes"]], [cajas])
        self.assertFalse(finanzas.pagar_primero(maquina))
        # la mensualidad va directo
        r = finanzas.abonar("2026-12-05", 6000, compra=maquina)
        self.assertTrue(r["ok"], r)
        m = finanzas.deuda(finanzas.cargar())["a_meses"][0]
        self.assertEqual((m["mensualidad"], m["van"], m["faltan"], m["saldo"]), (2000, 3, 9, 18000))

    def test_abono_directo_mayor_al_saldo_y_a_compra_pagada(self):
        ident = self.credito("2026-11-01", "Cajas", 900)
        r = finanzas.abonar("2026-12-05", 1000, compra=ident)
        self.assertFalse(r["ok"])
        self.assertIn("Solo faltan $900", r["errores"]["monto"])
        _, pagada, _ = finanzas.guardar_compra(compra())
        r = finanzas.abonar("2026-12-05", 10, compra=pagada["id"])
        self.assertIn("ya está pagada", r["errores"]["compra"])
        for monto in (0, -5, "abc", ""):
            self.assertFalse(finanzas.abonar("2026-12-05", monto)["ok"], monto)

    def test_borrar_abono_regresa_a_pendiente(self):
        ident = self.credito("2026-11-01", "Cajas", 900)
        abono = finanzas.abonar("2026-12-05", 900)["abono"]
        self.assertEqual(self.saldo(ident)["pagada_el"], "2026-12-05")
        self.assertTrue(finanzas.borrar_abono(abono["id"]))
        self.assertEqual(self.saldo(ident), {"abonado": 0, "saldo": 900, "pagada_el": None})
        self.assertFalse(finanzas.borrar_abono(abono["id"]))

    def test_editar_bajo_lo_abonado_o_marcar_pagada_se_rechaza(self):
        ident = self.credito("2026-11-01", "Cajas", 900)
        finanzas.abonar("2026-12-05", 600)
        c = next(x for x in finanzas.cargar()["compras"] if x["id"] == ident)
        ok, _, errores = finanzas.guardar_compra(dict(c, monto=500))
        self.assertFalse(ok)
        self.assertIn("Ya abonaste $600", errores["monto"])
        ok, _, errores = finanzas.guardar_compra(dict(c, credito=False))
        self.assertFalse(ok)
        self.assertIn("credito", errores)
        ok, editada, _ = finanzas.guardar_compra(dict(c, monto=1000))
        self.assertTrue(ok)
        self.assertEqual(self.saldo(ident)["saldo"], 400)

    def test_borrar_compra_quita_sus_partes(self):
        a = self.credito("2026-11-01", "Cajas", 100)
        b = self.credito("2026-11-02", "Bolsas", 100)
        finanzas.abonar("2026-12-05", 150)
        self.assertTrue(finanzas.borrar_compra(a))
        abonos = finanzas.cargar()["abonos"]
        self.assertEqual([(p["compra"], p["monto"]) for p in abonos[0]["partes"]], [(b, 50)])
        self.assertTrue(finanzas.borrar_compra(b))
        self.assertEqual(finanzas.cargar()["abonos"], [])

    def test_por_mes_con_meses_vacios(self):
        self.credito("2026-09-10", "Cajas", 1000)
        finanzas.guardar_compra(compra(fecha="2026-10-03"))        # pagada: no es deuda
        self.credito("2026-11-20", "Filamento", 500)
        finanzas.abonar("2026-11-25", 300)
        d = finanzas.deuda(finanzas.cargar(), hoy="2026-12-05")
        self.assertEqual([(m["mes"], m["entro"], m["abonado"], m["cierre"]) for m in d["por_mes"]],
                         [("2026-09", 1000, 0, 1000), ("2026-10", 0, 0, 1000),
                          ("2026-11", 500, 300, 1200), ("2026-12", 0, 0, 1200)])
        self.assertEqual(d["total"], 1200)
        # el gasto del mes cuenta la compra completa y no los abonos
        self.assertEqual(finanzas.resumen_mes(finanzas.cargar()["compras"], "2026-11")["total"], 500)

    def test_meses_invalidos(self):
        _, _, errores = finanzas.guardar_compra(compra(credito=True, meses=1))
        self.assertIn("meses", errores)
        ok, c, _ = finanzas.guardar_compra(compra(credito=False, meses=12))
        self.assertTrue(ok)
        self.assertIsNone(c["meses"])           # sin crédito no hay meses

    def test_registro_version_1_se_lee(self):
        viejo = {"version": 1, "pendiente": False, "compras": [
            dict(compra(), id="c_0123456789", creada="2026-12-01T10:00:00", editada=None,
                 comprobante=None)]}
        finanzas._escribir_atomico(finanzas.ruta_registro(), json.dumps(viejo).encode())
        datos = finanzas.cargar()
        self.assertEqual(datos["abonos"], [])
        self.assertFalse(datos["compras"][0]["credito"])
        self.assertEqual(finanzas.deuda(datos)["total"], 0)
        self.assertEqual(finanzas.deuda(datos)["por_mes"], [])


class DeudaHTTP(ServidorFinanzas):
    """Las rutas de abono."""

    def test_abono_por_http(self):
        ident = self.post("/api/finanzas/guardar",
                          {"compra": compra(credito=True, monto=900)})["compra"]["id"]
        r = self.post("/api/finanzas/abono", {"monto": 300, "vista_previa": True})
        self.assertTrue(r["ok"])
        self.assertEqual(json.loads(self.get("/api/finanzas")[2])["deuda"]["total"], 900)
        r = self.post("/api/finanzas/abono", {"fecha": "2026-12-05", "monto": 300, "nota": "ML"})
        self.assertTrue(r["ok"])
        datos = json.loads(self.get("/api/finanzas")[2])
        self.assertEqual(datos["deuda"]["total"], 600)
        self.assertEqual(len(datos["abonos"]), 1)
        self.assertTrue(self.post("/api/finanzas/primero", {"id": ident})["ok"])
        self.assertTrue(self.post("/api/finanzas/abono/borrar", {"id": r["abono"]["id"]})["ok"])
        self.assertEqual(json.loads(self.get("/api/finanzas")[2])["deuda"]["total"], 900)


def tearDownModule():
    shutil.rmtree(_HOME_PRUEBA, ignore_errors=True)
    if _HOME_REAL is not None:
        os.environ["HOME"] = _HOME_REAL


# ==========================================================
#  LA SEMANA (semana_ml.py) — todo inventado, sin red
# ==========================================================
import base64 as _b64          # noqa: E402
import io as _io               # noqa: E402
import zipfile as _zip         # noqa: E402
from datetime import date as _date, datetime as _dt, timezone as _tz  # noqa: E402

import facturas                # noqa: E402
import semana_ml               # noqa: E402

MX = semana_ml.HUSO_MX
LUNES = _date(2026, 11, 30)    # semana 2026-W49: 30 nov – 6 dic


def _cerradas(desde_lunes, n=8):
    return {semana_ml.clave(desde_lunes - semana_ml.timedelta(days=7 * k)): "cerrada"
            for k in range(1, n + 1)}


class SemanaFechas(unittest.TestCase):

    def test_domingo_antes_de_las_20_no_trae_nada(self):
        ahora = _dt(2026, 12, 6, 19, 59, tzinfo=MX)
        self.assertEqual(semana_ml.semanas_que_faltan(ahora, _cerradas(LUNES)), [])

    def test_domingo_a_las_20_trae_la_semana_como_preliminar(self):
        ahora = _dt(2026, 12, 6, 20, 0, tzinfo=MX)
        self.assertEqual(semana_ml.semanas_que_faltan(ahora, _cerradas(LUNES)),
                         [(LUNES, "preliminar")])
        guardadas = dict(_cerradas(LUNES), **{"2026-W49": "preliminar"})
        self.assertEqual(semana_ml.semanas_que_faltan(ahora, guardadas), [])

    def test_el_lunes_la_cierra(self):
        ahora = _dt(2026, 12, 7, 9, 0, tzinfo=MX)
        guardadas = _cerradas(LUNES + semana_ml.timedelta(days=7))
        guardadas["2026-W49"] = "preliminar"
        self.assertEqual(semana_ml.semanas_que_faltan(ahora, guardadas), [(LUNES, "cerrada")])

    def test_un_hueco_de_tres_semanas_trae_tres_la_mas_vieja_primero(self):
        ahora = _dt(2026, 12, 3, 12, 0, tzinfo=MX)
        guardadas = _cerradas(LUNES)
        for c in ("2026-W46", "2026-W47", "2026-W48"):
            del guardadas[c]
        faltan = semana_ml.semanas_que_faltan(ahora, guardadas)
        self.assertEqual([semana_ml.clave(l) for l, _ in faltan], ["2026-W46", "2026-W47", "2026-W48"])
        self.assertTrue(all(e == "cerrada" for _, e in faltan))

    def test_nunca_mas_de_ocho(self):
        faltan = semana_ml.semanas_que_faltan(_dt(2026, 12, 3, tzinfo=MX), {})
        self.assertEqual(len(faltan), semana_ml.MAX_ATRAS)

    def test_cambio_de_anio(self):
        self.assertEqual(semana_ml.clave(_date(2026, 12, 28)), "2026-W53")
        self.assertEqual(semana_ml.lunes_de_clave("2027-W01"), _date(2027, 1, 4))
        self.assertEqual(semana_ml.lunes_de(_dt(2027, 1, 2, 12, tzinfo=MX)), _date(2026, 12, 28))
        self.assertIsNone(semana_ml.lunes_de_clave("../2026-W01"))

    def test_la_hora_utc_se_pasa_a_mexico(self):
        # 01:30 UTC del lunes = domingo 19:30 en México: todavía en curso
        ahora = _dt(2026, 12, 7, 1, 30, tzinfo=_tz.utc)
        self.assertEqual(semana_ml.estado_para(LUNES, ahora), "en_curso")
        self.assertEqual(semana_ml.dia_mx("2026-12-07T05:30:00Z"), "2026-12-06")


def _orden(fecha, items, status="paid"):
    return {"date_created": fecha, "status": status,
            "order_items": [{"item": {"id": i, "title": "Título " + i}, "quantity": q,
                             "unit_price": p} for i, q, p in items]}


def _opinion(ident, fecha, estrellas, item="MLM100000001", texto="Muy bonito"):
    return {"id": ident, "date_created": fecha, "status": "published", "rate": estrellas,
            "title": "", "content": texto, "reviewable_object": {"id": item}}


A, B = "MLM100000001", "MLM100000002"


def crudo_inventado():
    return {
        "ordenes": [
            _orden("2026-12-01T10:00:00.000-04:00", [(A, 2, 229), (B, 1, 219)]),
            _orden("2026-12-07T05:30:00.000Z", [(A, 1, 229)]),        # domingo 23:30 en México
            _orden("2026-12-07T07:00:00.000Z", [(B, 5, 219)]),        # lunes 01:00: otra semana
            _orden("2026-12-02T10:00:00.000-04:00", [(B, 9, 219)], status="cancelled"),
        ],
        "publicaciones": {A: {"titulo": "Producto A", "logistic_type": "fulfillment"},
                          B: {"titulo": "Producto B", "logistic_type": "xd_drop_off"}},
        "publicidad_diaria": [{"date": "2026-11-30", "cost": 100}, {"date": "2026-12-01", "cost": 50},
                              {"date": "2026-12-08", "cost": 999}],
        "campanas": [{"name": "Campaña uno", "status": "active",
                      "metrics": {"cost": 100, "units_quantity": 2, "total_amount": 458}},
                     {"name": "Vacía", "status": "paused", "metrics": {"cost": 0, "units_quantity": 0}}],
        "opiniones": {A: [_opinion(1, "2026-12-02T15:00:00Z", 5),
                          _opinion(2, "2026-12-03T15:00:00Z", 2, texto="Llegó roto")],
                      "MLM100000003": [_opinion(1, "2026-12-02T15:00:00Z", 5)],     # variante: repetida
                      B: [_opinion(3, "2026-11-20T15:00:00Z", 4, item=B)]},        # de otra semana
        "errores": {},
    }


CATALOGO = {A: {"archivo": "a.3mf", "retorno": 150, "costo": 40}}


class ArmarSemana(unittest.TestCase):

    def setUp(self):
        self.s = semana_ml.armar_semana(crudo_inventado(), CATALOGO, LUNES, "cerrada")

    def test_ventas_de_la_semana(self):
        t = self.s["totales"]
        self.assertEqual((t["ordenes"], t["unidades"], t["facturado"]), (2, 4, 906.0))
        self.assertEqual([(v["item"], v["unidades"], v["full"]) for v in self.s["ventas"]],
                         [(A, 3, True), (B, 1, False)])
        self.assertEqual(self.s["ventas"][0]["diseno"], "a.3mf")

    def test_publicidad_con_iva_y_borradas(self):
        self.assertEqual(self.s["totales"]["publicidad"], 174.0)
        c = self.s["publicidad"]
        self.assertEqual(len(c), 2)        # la vacía no sale
        self.assertEqual((c[0]["gasto"], c[0]["ventas"], c[0]["costo_por_venta"]), (116.0, 2, 58.0))
        self.assertEqual(c[0]["roas"], round(458 / 116, 2))
        self.assertEqual((c[1]["campana"], c[1]["gasto"]), (semana_ml.ETIQUETA_BORRADAS, 58.0))

    def test_opiniones_sin_repetir_y_las_bajas_primero(self):
        o = self.s["opiniones"]
        self.assertEqual([x["id"] for x in o], [2, 1])
        self.assertTrue(o[0]["baja"])
        self.assertEqual(self.s["totales"]["estrellas"], 3.5)

    def test_lo_que_quedo_solo_con_todo_el_retorno(self):
        # B no tiene retorno: restar toda la publicidad a lo de A mentiría
        self.assertIsNone(self.s["totales"]["quedo"])
        self.assertEqual(self.s["totales"]["unidades_sin_retorno"], 1)
        catalogo = dict(CATALOGO, **{B: {"archivo": "b.3mf", "retorno": 140, "costo": 35}})
        s = semana_ml.armar_semana(crudo_inventado(), catalogo, LUNES, "cerrada")
        self.assertEqual(s["totales"]["quedo"], (150 - 40) * 3 + (140 - 35) - 174.0)
        self.assertEqual(s["totales"]["unidades_sin_retorno"], 0)

    def test_si_falto_la_publicidad_queda_preliminar(self):
        crudo = dict(crudo_inventado(), publicidad_diaria=None, campanas=None,
                     errores={"publicidad": "No llegó"})
        s = semana_ml.armar_semana(crudo, CATALOGO, LUNES, "cerrada")
        self.assertEqual(s["estado"], "preliminar")
        self.assertIsNone(s["totales"]["publicidad"])
        self.assertIsNone(s["publicidad"])
        self.assertIsNone(s["totales"]["quedo"])

    def test_comparar(self):
        antes = {"totales": {"unidades": 2, "facturado": 1000, "publicidad": 174, "opiniones": 0}}
        c = semana_ml.comparar(self.s, antes)
        self.assertEqual(c["unidades"], {"antes": 2, "cambio": 2, "pct": 100})
        self.assertIsNone(c["opiniones"]["pct"])
        self.assertEqual(semana_ml.comparar(dict(self.s, estado="en_curso"), antes), {})
        self.assertEqual(semana_ml.comparar(self.s, None), {})


class ApiMLFalsa:
    """Contesta como MercadoLibre con lo de crudo_inventado()."""

    def __init__(self):
        self.falla = {}        # prefijo de ruta → excepción
        self.llamadas = []

    def __call__(self, ruta, params=None, ads=False):
        self.llamadas.append(ruta)
        for prefijo, e in self.falla.items():
            if ruta.startswith(prefijo):
                raise e
        c = crudo_inventado()
        if ruta == "/users/me":
            return {"id": 1}
        if ruta == "/orders/search":
            return {"results": c["ordenes"], "paging": {"total": len(c["ordenes"])}}
        if ruta == "/users/1/items/search":
            return {"results": [A, B], "paging": {"total": 2}}
        if ruta == "/items":
            raise AssertionError("multiget: ML lo retiró (403)")
        if ruta.startswith("/items/"):
            i = ruta.rsplit("/", 1)[-1]
            return {"id": i, "title": c["publicaciones"][i]["titulo"],
                    "shipping": {"logistic_type": c["publicaciones"][i]["logistic_type"]}}
        if ruta == "/advertising/advertisers":
            return {"advertisers": [{"advertiser_id": 9}]}
        if ruta.endswith("/ads/search"):
            return {"results": c["publicidad_diaria"]}
        if ruta.endswith("/campaigns/search"):
            return {"results": c["campanas"], "paging": {"total": 2}}
        if ruta.startswith("/reviews/item/"):
            return {"reviews": c["opiniones"].get(ruta.rsplit("/", 1)[-1], [])}
        raise AssertionError("ruta no esperada: " + ruta)


class ConHoja(ConFinanzas):
    """Registro vacío, API de MercadoLibre falsa y la hoja falsa a la mano."""

    def setUp(self):
        super().setUp()
        shutil.rmtree(semana_ml.carpeta(), ignore_errors=True)
        self._get, self._bajar = semana_ml._get, semana_ml._bajar
        self._abrir = finanzas._abrir
        self.api = ApiMLFalsa()
        semana_ml._get = self.api
        semana_ml._ESTADO.update(error=None, trabajando=False)
        semana_ml._OPINIONES.update(cuando=0.0, datos={})
        self._pausas = semana_ml.PAUSAS_429
        semana_ml.PAUSAS_429 = (0, 0)

    def tearDown(self):
        semana_ml._get, semana_ml._bajar = self._get, self._bajar
        semana_ml.PAUSAS_429 = self._pausas
        finanzas._abrir = self._abrir

    def conectar(self, version=finanzas.VERSION_SCRIPT):
        self.hoja = HojaFalsa(finanzas.secreto(), version=version)
        finanzas._abrir = self.hoja
        self.assertTrue(finanzas.guardar_conexion(URL_HOJA)["ok"])


class TraerSemana(ConHoja):

    def test_traer_guarda_fuera_del_repo_y_reemplaza(self):
        r = semana_ml.traer(LUNES, "cerrada")
        self.assertTrue(r["ok"], r)
        ruta = semana_ml.carpeta() / "2026-W49.json"
        self.assertEqual(permisos(ruta), 0o600)
        self.assertEqual(permisos(semana_ml.carpeta()), 0o700)
        self.assertTrue(semana_ml.traer(LUNES, "cerrada")["ok"])
        self.assertEqual(semana_ml.guardadas(), {"2026-W49": "cerrada"})
        s = semana_ml.para_pagina()["semana"]
        self.assertEqual(s["totales"]["unidades"], 4)
        self.assertFalse(s["en_hoja"])            # sin hoja conectada

    def test_sin_sesion_lo_dice_y_deja_lo_guardado(self):
        semana_ml.traer(LUNES, "cerrada")
        self.api.falla["/users/me"] = Exception("No hay sesión. Corre primero: python3 scripts/login.py")
        r = semana_ml.traer(LUNES, "cerrada")
        self.assertEqual((r["ok"], r["mensaje"]), (False, semana_ml.MSG_SIN_SESION))
        self.assertEqual(semana_ml.estado()["error"], semana_ml.MSG_SIN_SESION)
        self.assertIsNotNone(semana_ml.leer("2026-W49"))

    def test_sin_red(self):
        self.api.falla["/users/me"] = urllib.error.URLError("sin red")
        r = semana_ml.traer(LUNES, "cerrada")
        self.assertEqual(r["mensaje"], semana_ml.MSG_SIN_RED)
        self.assertEqual(semana_ml.guardadas(), {})

    def test_si_falla_la_publicidad_se_guarda_preliminar(self):
        self.api.falla["/advertising"] = Exception("GET x -> 500")
        r = semana_ml.traer(LUNES, "cerrada")
        self.assertTrue(r["ok"])
        s = semana_ml.leer("2026-W49")
        self.assertEqual(s["estado"], "preliminar")
        self.assertIn("publicidad", s["errores"])
        self.assertEqual(s["totales"]["unidades"], 4)

    def test_publicacion_vieja_no_tumba_la_semana(self):
        # Si ML no deja leer las publicaciones, se queda con el título de la orden
        self.api.falla["/items/"] = Exception("GET /items/X -> 403: forbidden")
        r = semana_ml.traer(LUNES, "cerrada")
        self.assertTrue(r["ok"], r)
        v = semana_ml.leer("2026-W49")["ventas"]
        self.assertEqual([x["titulo"] for x in v], ["Título " + A, "Título " + B])
        self.assertEqual(semana_ml.mensaje_de(Exception("GET x -> 403: algo")),
                         "MercadoLibre no contestó bien: GET x -> 403: algo")

    def test_opiniones_una_vez_por_corrida_y_paciencia_con_429(self):
        veces = {"n": 0}
        real = self.api.__call__

        def api(ruta, params=None, ads=False):
            if ruta.startswith("/reviews/item/"):
                veces["n"] += 1
                if veces["n"] == 1:
                    raise Exception("GET x -> 429: too many requests")
            return real(ruta, params, ads)
        semana_ml._get = api
        semana_ml.traer(LUNES, "cerrada")
        semana_ml.traer(LUNES - semana_ml.timedelta(days=7), "cerrada")
        self.assertEqual(veces["n"], 3)        # 2 publicaciones + 1 reintento, no 4+
        self.assertEqual(semana_ml.leer("2026-W49")["errores"], {})
        self.assertEqual(semana_ml.mensaje_de(Exception("GET x -> 429: {}")), semana_ml.MSG_PAUSA)

    def test_una_corrida_a_la_vez(self):
        semana_ml._CANDADO.acquire()
        try:
            r = semana_ml.traer(LUNES)
        finally:
            semana_ml._CANDADO.release()
        self.assertTrue(r["ocupado"])
        self.assertEqual(self.api.llamadas, [])

    def test_sube_a_la_hoja_y_no_duplica(self):
        self.conectar()
        semana_ml.traer(LUNES, "cerrada")
        semana_ml.traer(LUNES, "cerrada")
        self.assertEqual([f[0] for f in self.hoja.pestanas["Semanas"]], ["2026-W49"])
        self.assertEqual(len(self.hoja.pestanas["Ventas por semana"]), 2)
        self.assertEqual(len(self.hoja.pestanas["Opiniones"]), 2)
        self.assertTrue(semana_ml.leer("2026-W49")["en_hoja"])

    def test_con_script_viejo_queda_pendiente_y_sube_despues(self):
        self.conectar()
        self.hoja.version = 3
        r = semana_ml.traer(LUNES, "cerrada")
        self.assertTrue(r["hoja"]["viejo"])
        self.assertFalse(semana_ml.leer("2026-W49")["en_hoja"])
        self.assertEqual(semana_ml.estado()["pendientes_hoja"], 1)
        self.hoja.version = 4
        self.assertEqual(semana_ml.subir_pendientes()["subidas"], 1)
        self.assertTrue(semana_ml.leer("2026-W49")["en_hoja"])

    def test_el_reloj_trae_lo_que_falta(self):
        llamado = []
        real = semana_ml.traer_lo_que_falta
        semana_ml.traer_lo_que_falta = lambda **k: llamado.append(k)
        try:
            g.vuelta_del_reloj(Path("/tmp/disenos"), otra_vez=False)
        finally:
            semana_ml.traer_lo_que_falta = real
        self.assertEqual(llamado, [{"carpeta_disenos": Path("/tmp/disenos")}])

    def test_traer_lo_que_falta_sin_red_se_detiene(self):
        self.api.falla["/users/me"] = urllib.error.URLError("sin red")
        hechas = semana_ml.traer_lo_que_falta(ahora=_dt(2026, 12, 3, tzinfo=MX))
        self.assertEqual(len(hechas), 1)


# ==========================================================
#  FACTURAS (facturas.py)
# ==========================================================
RFC_PROPIO = "XAXX010101000"     # genérico del SAT
RFC_EMISOR = "EKU9003173C9"      # el de pruebas del SAT


def cfdi(uuid="11111111-2222-3333-4444-000000000001", fecha="2026-11-20T10:00:00",
         total="116.00", receptor=RFC_PROPIO, version="4"):
    ns = "http://www.sat.gob.mx/cfd/4" if version == "4" else "http://www.sat.gob.mx/cfd/3"
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<cfdi:Comprobante xmlns:cfdi="%s" xmlns:tfd="http://www.sat.gob.mx/TimbreFiscalDigital" '
            'Version="%s.0" Fecha="%s" SubTotal="100.00" Total="%s" Serie="A" Folio="7">'
            '<cfdi:Emisor Rfc="%s" Nombre="PROVEEDOR INVENTADO"/>'
            '<cfdi:Receptor Rfc="%s" Nombre="CLIENTE INVENTADO"/>'
            '<cfdi:Conceptos/><cfdi:Impuestos TotalImpuestosTrasladados="16.00"/>'
            '<cfdi:Complemento><tfd:TimbreFiscalDigital UUID="%s"/></cfdi:Complemento>'
            '</cfdi:Comprobante>' % (ns, version, fecha, total, RFC_EMISOR, receptor, uuid)).encode()


def b64(datos: bytes) -> str:
    return _b64.b64encode(datos).decode()


PDF = b"%PDF-1.4 inventado"


class ConFacturas(ConHoja):
    def setUp(self):
        super().setUp()
        shutil.rmtree(Path.home() / "Desktop", ignore_errors=True)

    def savia(self):
        (Path.home() / "Desktop" / "SAVIA RAIZ").mkdir(parents=True, exist_ok=True)
        return facturas.carpeta_savia()


class LeerCfdi(unittest.TestCase):

    def test_cfdi_4_y_3(self):
        for v in ("4", "3"):
            d = facturas.leer_cfdi(cfdi(version=v))
            self.assertEqual((d["fecha"], d["total"], d["iva"], d["rfc_emisor"], d["rfc_receptor"]),
                             ("2026-11-20", 116.0, 16.0, RFC_EMISOR, RFC_PROPIO), v)
            self.assertEqual(d["uuid"], "11111111-2222-3333-4444-000000000001")
            self.assertEqual(d["emisor"], "PROVEEDOR INVENTADO")

    def test_rechaza_entidades_y_basura(self):
        malo = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "x">]><r>&a;</r>'
        self.assertIsNone(facturas.leer_cfdi(malo))
        self.assertIsNone(facturas.leer_cfdi(b"<no se cierra"))
        self.assertIsNone(facturas.leer_cfdi(b"<Otra/>"))
        self.assertIsNone(facturas.leer_cfdi(b""))


class Facturas(ConFacturas):

    def test_el_mes_sale_de_la_fecha_y_no_se_repite(self):
        r = facturas.subir("compra.xml", b64(cfdi()), "2026-12")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["mes"], "2026-11")
        f = facturas.cargar()["facturas"][0]
        self.assertEqual(permisos(facturas.directorio() / f["archivos"][0]), 0o600)
        r = facturas.subir("otra-copia.xml", b64(cfdi()), "2026-12")
        self.assertTrue(r["repetida"])
        self.assertEqual(len(facturas.cargar()["facturas"]), 1)

    def test_pdf_y_xml_se_juntan(self):
        facturas.subir("F-7.xml", b64(cfdi()), "2026-11")
        r = facturas.subir("F-7.pdf", b64(PDF), "2026-11")
        self.assertTrue(r["juntada"])
        f = facturas.cargar()["facturas"]
        self.assertEqual(len(f), 1)
        self.assertEqual([Path(a).name for a in f[0]["archivos"]], ["F-7.xml", "F-7.pdf"])

    def test_pdf_solo_pide_datos(self):
        r = facturas.subir("ticket.pdf", b64(PDF), "2026-12")
        self.assertTrue(r["pide_datos"])
        self.assertEqual(facturas.cargar()["facturas"], [])
        r = facturas.subir("ticket.pdf", b64(PDF), "2026-12", {"fecha": "2026-12-02", "emisor": "", "total": 0})
        self.assertEqual(set(r["errores"]), {"emisor", "total"})
        r = facturas.subir("ticket.pdf", b64(PDF), "2026-12",
                           {"fecha": "2026-12-02", "emisor": "Papelería", "total": "58.5"})
        self.assertTrue(r["ok"])
        self.assertEqual(facturas.del_mes("2026-12")["suma"], 58.5)

    def test_tipos_tamano_y_nombres_raros(self):
        self.assertFalse(facturas.subir("virus.exe", b64(b"x"), "2026-12")["ok"])
        grande = b64(b"x" * (facturas.MAX_ARCHIVO + 1))
        self.assertEqual(facturas.subir("g.pdf", grande, "2026-12")["mensaje"], facturas.MSG_TIPO)
        self.assertEqual(facturas.subir("x.xml", b64(b"<no"), "2026-12")["mensaje"], facturas.MSG_ILEGIBLE)
        r = facturas.subir("../../../malo.xml", b64(cfdi()), "2026-12")
        rel = facturas.cargar()["facturas"][0]["archivos"][0]
        self.assertEqual(rel, "2026-11/malo.xml")
        self.assertTrue((facturas.directorio() / rel).is_file())
        self.assertIsNone(facturas.ruta("f_0000000000"))
        self.assertIsNone(facturas.ruta(r["id"], 5))
        self.assertEqual(facturas.ruta(r["id"], 0)[2], "malo.xml")

    def test_copia_a_savia_sin_pisar(self):
        r = facturas.subir("a.xml", b64(cfdi()), "2026-11")
        self.assertFalse(r["copia"]["ok"])                 # no hay SAVIA RAIZ
        self.assertFalse((Path.home() / "Desktop" / "SAVIA RAIZ").exists())
        base = self.savia()
        sub = base / "2026-11 Noviembre" / "Subidas"
        sub.mkdir(parents=True)
        (sub / "b.xml").write_bytes(b"otra cosa del usuario")
        r = facturas.subir("b.xml", b64(cfdi(uuid="11111111-2222-3333-4444-000000000002")), "2026-11")
        self.assertTrue(r["copia"]["ok"])
        self.assertEqual((sub / "b.xml").read_bytes(), b"otra cosa del usuario")
        self.assertTrue((sub / "b (2).xml").is_file())

    def test_cambiar_de_mes_ligar_y_borrar(self):
        base = self.savia()
        ok, c, _ = finanzas.guardar_compra(compra(fecha="2026-12-01"))
        r = facturas.subir("a.xml", b64(cfdi()), "2026-11")
        ident = r["id"]
        self.assertFalse(facturas.editar(ident, {"compra": "c_0000000000"})["ok"])
        self.assertTrue(facturas.editar(ident, {"compra": c["id"]})["ok"])
        self.assertTrue(facturas.editar(ident, {"mes": "2026-12"})["ok"])
        f = facturas.cargar()["facturas"][0]
        self.assertEqual(f["archivos"], ["2026-12/a.xml"])
        self.assertTrue((facturas.directorio() / "2026-12" / "a.xml").is_file())
        self.assertFalse((base / "2026-11 Noviembre" / "Subidas" / "a.xml").exists())
        self.assertTrue((base / "2026-12 Diciembre" / "Subidas" / "a.xml").exists())
        self.assertFalse(facturas.editar(ident, {"mes": "2026-13"})["ok"])
        self.assertTrue(facturas.borrar(ident)["ok"])
        self.assertFalse((facturas.directorio() / "2026-12" / "a.xml").exists())
        self.assertFalse((base / "2026-12 Diciembre" / "Subidas" / "a.xml").exists())

    def test_el_mes_trae_comprobantes_y_lo_que_falta(self):
        _, con_archivo, _ = finanzas.guardar_compra(compra(concepto="Cajas", monto=300))
        finanzas.guardar_comprobante(con_archivo["id"], "foto.png", b64(b"png inventado"))
        _, sin_archivo, _ = finanzas.guardar_compra(compra(concepto="Tierra", monto=80))
        _, ligada, _ = finanzas.guardar_compra(compra(concepto="Filamento", monto=500))
        r = facturas.subir("f.pdf", b64(PDF), "2026-12", {"fecha": "2026-12-04", "emisor": "Bambu", "total": 500})
        facturas.editar(r["id"], {"compra": ligada["id"]})
        m = facturas.del_mes("2026-12")
        self.assertEqual(m["cuantas"], 2)          # la subida y el comprobante de «Cajas»
        self.assertEqual(m["suma"], 800.0)
        self.assertEqual([x["compra"] for x in m["faltan"]], [sin_archivo["id"]])

        cuerpo, nombre, faltan = facturas.paquete("2026-12")
        self.assertEqual(nombre, "Facturas 2026-12.zip")
        z = _zip.ZipFile(_io.BytesIO(cuerpo))
        nombres = z.namelist()
        self.assertIn("f.pdf", nombres)
        self.assertTrue(any(n.endswith(".png") and "Cajas" in n for n in nombres))
        resumen = z.read("resumen.csv").decode("utf-8")
        self.assertTrue(resumen.startswith("﻿Fecha,Emisor"))
        self.assertIn("Faltan", resumen)
        self.assertEqual(len(faltan), 1)
        self.assertIsNone(facturas.paquete("../x"))

    def test_rfc(self):
        self.assertFalse(facturas.guardar_rfc("hola")["ok"])
        facturas.subir("a.xml", b64(cfdi(receptor="AAA010101AAA")), "2026-11")
        self.assertTrue(facturas.guardar_rfc(" xaxx010101000 ")["ok"])
        self.assertEqual(permisos(facturas.ruta_config()), 0o600)
        self.assertEqual(facturas.leer_rfc(), RFC_PROPIO)
        self.assertFalse(facturas.cargar()["facturas"][0]["a_tu_nombre"])

    def test_sube_el_mes_a_la_hoja(self):
        self.conectar()
        facturas.subir("a.xml", b64(cfdi()), "2026-11")
        facturas.subir("b.xml", b64(cfdi(uuid="11111111-2222-3333-4444-000000000002")), "2026-11")
        self.assertTrue(facturas.subir_pendientes()["ok"])
        self.assertEqual([f[0] for f in self.hoja.pestanas["Facturas"]], ["2026-11", "2026-11"])
        self.assertEqual(facturas.cargar()["hoja_pendiente"], [])
        self.hoja.version = 3
        facturas.subir("c.xml", b64(cfdi(uuid="11111111-2222-3333-4444-000000000003")), "2026-11")
        self.assertTrue(facturas.subir_pendientes()["viejo"])
        self.assertEqual(facturas.cargar()["hoja_pendiente"], ["2026-11"])


class FacturasDeMercadoLibre(ConFacturas):

    def setUp(self):
        super().setUp()
        docs = {"10": [{"id": "d1", "filename": "F1.xml", "file_type": "application/xml"},
                       {"id": "d2", "filename": "F1.pdf", "file_type": "application/pdf"},
                       {"id": "d3", "filename": "F2.xml", "file_type": "application/xml"},
                       {"id": "d4", "filename": "F2.pdf", "file_type": "application/pdf"}]}
        archivos = {"d1": cfdi(uuid="11111111-2222-3333-4444-0000000000A1"), "d2": PDF,
                    "d3": cfdi(uuid="11111111-2222-3333-4444-0000000000A2", receptor="DEM000101AAA"),
                    "d4": b"%PDF otra"}

        def api(ruta, params=None, ads=False):
            if ruta == "/users/me":
                return {"id": 1}
            if ruta == "/orders/search":
                assert params["buyer"] == 1
                return {"results": [{"id": 10, "pack_id": None, "status": "paid",
                                     "date_created": "2026-11-05T10:00:00.000-04:00",
                                     "order_items": [{"item": {"title": "Cajas"}}], "total_amount": 300},
                                    {"id": 11, "pack_id": None, "status": "paid",
                                     "date_created": "2026-11-06T10:00:00.000-04:00",
                                     "order_items": [{"item": {"title": "Cinta"}}], "total_amount": 90}],
                        "paging": {"total": 2}}
            pack = ruta.split("/")[2]
            if pack not in docs:
                raise Exception("GET x -> 404: not_found")
            return {"fiscal_documents": docs[pack]}

        semana_ml._get = api
        semana_ml._bajar = lambda ruta: archivos[ruta.rsplit("/", 1)[-1]]

    def test_pide_rfc_primero(self):
        self.assertTrue(facturas.traer_ml("2026-11")["pide_rfc"])

    def test_solo_las_de_tu_rfc_y_sin_duplicar(self):
        facturas.guardar_rfc(RFC_PROPIO)
        r = facturas.traer_ml("2026-11")
        self.assertEqual((r["nuevas"], r["ajenas"], r["sin_factura"]), (1, 1, 1), r)
        f = facturas.cargar()["facturas"]
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["origen"], "ml")
        self.assertEqual([Path(a).name for a in f[0]["archivos"]], ["F1.xml", "F1.pdf"])
        m = facturas.del_mes("2026-11")
        self.assertEqual([x["concepto"] for x in m["faltan"]], ["Cinta"])
        r = facturas.traer_ml("2026-11")
        self.assertEqual((r["nuevas"], r["repetidas"]), (0, 1))
        self.assertEqual(len(facturas.cargar()["facturas"]), 1)


class SemanaYFacturasHTTP(ServidorFinanzas):

    def test_semana_vacia_y_facturas_por_http(self):
        shutil.rmtree(semana_ml.carpeta(), ignore_errors=True)
        _, _, cuerpo = self.get("/api/semana")
        r = json.loads(cuerpo)
        self.assertTrue(r["ok"])
        self.assertIsNone(r["semana"])
        r = self.post("/api/facturas/subir", {"nombre": "a.xml", "base64": b64(cfdi()), "mes": "2026-12"})
        self.assertTrue(r["ok"], r)
        _, _, cuerpo = self.get("/api/facturas?mes=2026-11")
        m = json.loads(cuerpo)
        self.assertEqual(m["cuantas"], 1)
        estado, tipo, cuerpo = self.get("/api/facturas/archivo?id=%s&n=0" % r["id"])
        self.assertEqual((estado, tipo), (200, "application/xml"))
        estado, tipo, cuerpo = self.get("/api/facturas/paquete?mes=2026-11")
        self.assertEqual(tipo, "application/zip")
        self.assertIn("a.xml", _zip.ZipFile(_io.BytesIO(cuerpo)).namelist())
        with self.assertRaises(urllib.error.HTTPError):
            self.get("/api/facturas/archivo?id=f_0000000000&n=0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
