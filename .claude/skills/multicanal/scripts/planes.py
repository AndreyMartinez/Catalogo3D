# -*- coding: utf-8 -*-
"""Planes: la única puerta para escribir en un canal.

Un plan es la lista de cambios que se harían, con lo que hay hoy (`antes`) y
lo que quedaría (`despues`). Se arma, se muestra con `resumen`, el usuario
dice «sí» y entonces `aplicar`:

1. Rechaza un plan ya aplicado o de más de 24 h (el canal pudo cambiar).
2. Vuelve a leer cada canal; si el `antes` ya no coincide con lo que hay,
   ese cambio se salta: alguien movió el canal entre el plan y el «sí».
3. Respalda el estado crudo de todo lo que va a tocar en
   `respaldos/<plan>.json`, antes de la primera escritura. Un canal que no
   se puede respaldar no se toca.
4. Aplica cambio por cambio; uno que falla no detiene los demás (Req. 3.3).
5. Anota cada resultado en la bitácora y guarda el plan con su resultado.

No hay cambio de tipo borrar (Req. 8.1): lo más que se hace es pausar.

Los planes viven en `~/.catalogo3d/multicanal/planes/`.
"""

import re
import time

import bitacora
import privado
from canales.base import Cambio, Foto, huella
from comparar import _igual

VIGENCIA = 24 * 3600
AVISO_MAS_DE = 5                 # publicaciones (Req. 8.2)
ESTADOS_PERMITIDOS = ("activo", "pausado")


class ErrorPlan(Exception):
    pass


# -- crear y mostrar ---------------------------------------------------------

def _slug(texto: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")
    return s[:40] or "plan"


def crear(cambios: list[Cambio], motivo: str, origen="usuario",
          ahora: float = None) -> dict:
    if not cambios:
        raise ErrorPlan("un plan necesita al menos un cambio")
    for c in cambios:
        if c.campo == "estado" and c.despues not in ESTADOS_PERMITIDOS:
            raise ErrorPlan(f"estado «{c.despues}» no permitido: lo más que "
                            "se hace es pausar")
    t = time.time() if ahora is None else ahora
    marca = time.strftime("%Y-%m-%dT%H-%M-%S", time.localtime(t))
    return {"id": f"{marca}_{_slug(motivo)}",
            "creado": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)),
            "creado_ts": t, "motivo": motivo, "origen": origen,
            "cambios": [c.a_dict() for c in cambios]}


def ruta_de(plan_id: str) -> str:
    return f"planes/{plan_id}.json"


def guardar(plan: dict):
    return privado.guardar_json(ruta_de(plan["id"]), plan)


def leer(id_o_ruta: str) -> dict:
    """Acepta el id, «planes/<id>.json» o la ruta completa."""
    nombre = id_o_ruta
    if not nombre.endswith(".json"):
        nombre = ruta_de(nombre)
    plan = privado.leer_json(nombre)
    if plan is None:
        raise ErrorPlan(f"no existe el plan {id_o_ruta}")
    return plan


def publicaciones(plan: dict) -> int:
    return len({(c["canal"], c["id_canal"]) for c in plan["cambios"]})


def _txt(campo, v) -> str:
    if v is None:
        return "—"
    if campo == "precio":
        return f"${float(v):g}"
    s = str(v)
    return s if len(s) <= 40 else s[:37] + "…"


def resumen(plan: dict) -> str:
    n = publicaciones(plan)
    out = []
    if n > AVISO_MAS_DE:
        out.append(f"> ⚠ Este plan toca **{n} publicaciones** a la vez.\n")
    out.append(f"**Plan** `{plan['id']}` — {plan['motivo']}\n")
    out.append("| Canal | Publicación | SKU | Campo | Hoy | Queda |")
    out.append("|---|---|---|---|---|---|")
    for c in plan["cambios"]:
        out.append(f"| {c['canal']} | {c['id_canal']} | {c['sku']} | "
                   f"{c['campo']} | {_txt(c['campo'], c['antes'])} | "
                   f"{_txt(c['campo'], c['despues'])} |")
    if plan.get("aplicado"):
        out.append(f"\nAplicado el {plan['aplicado']}.")
    return "\n".join(out)


# -- aplicar -----------------------------------------------------------------

def valor_actual(foto: Foto, campo: str):
    """Lo que hay hoy en el canal para `campo`, en la misma forma que
    `antes`."""
    if campo == "descripcion":
        return foto.huella_descripcion
    if campo == "publicar":
        return foto.estado
    if campo == "inventario_seguido":
        return foto.extra.get("inventario_seguido")
    return getattr(foto, campo)


def coincide(campo: str, antes, hoy) -> bool:
    if campo == "descripcion":
        return huella(antes) == hoy if antes is not None else hoy is None
    if campo in ("precio", "titulo"):
        return _igual(campo, antes, hoy)
    return antes == hoy


def _vencido(plan: dict, ahora: float) -> bool:
    return ahora - float(plan.get("creado_ts") or 0) > VIGENCIA


def aplicar(plan: dict, canales: dict, aprobo="usuario",
            ahora: float = None) -> dict:
    """Ejecuta un plan aprobado. Devuelve el plan con `resultados` y
    `aplicado`. Lanza ErrorPlan si no se debe aplicar en absoluto."""
    t = time.time() if ahora is None else ahora
    if plan.get("aplicado"):
        raise ErrorPlan(f"el plan ya se aplicó el {plan['aplicado']}")
    if _vencido(plan, t):
        raise ErrorPlan("el plan tiene más de 24 h: vuelve a correr `estado` "
                        "y arma uno nuevo")

    fecha = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))
    resultados = [None] * len(plan["cambios"])

    def cerrar(i, resultado, mensaje="", mutacion=None):
        resultados[i] = {"resultado": resultado, "mensaje": mensaje}
        if mutacion is not None:
            resultados[i]["mutacion"] = mutacion
        bitacora.anotar_cambio(plan["cambios"][i], plan=plan["id"],
                               resultado=resultado, mensaje=mensaje,
                               aprobo=aprobo, fecha=fecha)

    por_canal: dict[str, list[int]] = {}
    for i, c in enumerate(plan["cambios"]):
        por_canal.setdefault(c["canal"], []).append(i)

    # 1) Releer y decidir qué sigue en pie. 2) Respaldar todo antes de
    # escribir nada.
    vigentes: dict[str, list[int]] = {}
    respaldo = {}
    for nombre, idx in por_canal.items():
        canal = canales.get(nombre)
        if canal is None:
            for i in idx:
                cerrar(i, "fallo", f"canal {nombre} no configurado")
            continue
        try:
            ok, motivo = canal.disponible()
        except Exception as e:                          # noqa: BLE001
            ok, motivo = False, str(e)
        if not ok:
            for i in idx:
                cerrar(i, "fallo", f"{nombre} no disponible: {motivo}")
            continue
        ids = sorted({plan["cambios"][i]["id_canal"] for i in idx})
        try:
            hoy = canal.leer(ids)
        except Exception as e:                          # noqa: BLE001
            for i in idx:
                cerrar(i, "fallo", f"no se pudo releer {nombre}: {e}")
            continue
        quedan = []
        for i in idx:
            c = plan["cambios"][i]
            actual = valor_actual(hoy.get(c["id_canal"]) or Foto(), c["campo"])
            if coincide(c["campo"], c["antes"], actual):
                quedan.append(i)
            else:
                cerrar(i, "saltado", f"en {nombre} ya no estaba "
                       f"{_txt(c['campo'], c['antes'])} sino "
                       f"{_txt(c['campo'], actual)}: rehaz el plan")
        if not quedan:
            continue
        ids_q = sorted({plan["cambios"][i]["id_canal"] for i in quedan})
        try:
            respaldo[nombre] = canal.respaldar(ids_q)
        except Exception as e:                          # noqa: BLE001
            for i in quedan:
                cerrar(i, "fallo", f"sin respaldo de {nombre}, no se tocó: "
                       f"{e or type(e).__name__}")
            continue
        vigentes[nombre] = quedan

    if respaldo:
        privado.guardar_json(f"respaldos/{plan['id']}.json",
                             {"plan": plan["id"], "fecha": fecha,
                              "canales": respaldo})

    # 3) Escribir, uno por uno.
    for nombre, idx in vigentes.items():
        canal = canales[nombre]
        for i in idx:
            cambio = Cambio.de_dict(plan["cambios"][i])
            try:
                r = canal.aplicar(cambio)
                if getattr(r, "pendiente", False):
                    cerrar(i, "en_chat", r.mensaje, mutacion=r.crudo)
                else:
                    cerrar(i, "ok" if r.ok else "fallo", r.mensaje)
            except Exception as e:                      # noqa: BLE001
                cerrar(i, "fallo", f"{type(e).__name__}: {e}")

    plan = dict(plan, aplicado=fecha, aprobo=aprobo, resultados=resultados,
                respaldo=bool(respaldo))
    guardar(plan)
    return plan


_MARCA = {"ok": "✓", "fallo": "✗", "saltado": "↷", "en_chat": "⧗"}


def en_chat(plan: dict) -> list[tuple[int, dict, dict]]:
    """[(número, cambio, mutación)] de lo que quedó para correr en el chat.
    El número empieza en 1, como lo muestra el reporte."""
    return [(n, c, r.get("mutacion"))
            for n, (c, r) in enumerate(zip(plan["cambios"],
                                           plan.get("resultados") or []), 1)
            if r["resultado"] == "en_chat"]


def confirmar(plan: dict, numero: int, ok=True, mensaje="",
              aprobo="usuario") -> dict:
    """Cierra un cambio que quedó «en el chat» después de correrlo con el
    conector: lo deja en ok o fallo y lo anota en la bitácora."""
    res = plan.get("resultados") or []
    if not 1 <= numero <= len(res):
        raise ErrorPlan(f"el plan no tiene cambio {numero}")
    if res[numero - 1]["resultado"] != "en_chat":
        raise ErrorPlan(f"el cambio {numero} no está pendiente en el chat "
                        f"({res[numero - 1]['resultado']})")
    resultado = "ok" if ok else "fallo"
    mensaje = mensaje or ("hecho con el conector" if ok else "falló en el chat")
    res[numero - 1] = dict(res[numero - 1], resultado=resultado,
                           mensaje=mensaje)
    bitacora.anotar_cambio(plan["cambios"][numero - 1], plan=plan["id"],
                           resultado=resultado, mensaje=mensaje,
                           aprobo=aprobo)
    plan = dict(plan, resultados=res)
    guardar(plan)
    return plan


def reporte(plan: dict) -> str:
    """Qué pasó con cada cambio de un plan aplicado."""
    res = plan.get("resultados") or []
    cuenta = {k: sum(1 for r in res if r["resultado"] == k) for k in _MARCA}
    linea = (f"**Plan** `{plan['id']}` aplicado el {plan.get('aplicado')}: "
             f"{cuenta['ok']} ✓ · {cuenta['fallo']} ✗ · "
             f"{cuenta['saltado']} saltados")
    if cuenta["en_chat"]:
        linea += f" · {cuenta['en_chat']} ⧗ para correr en el chat"
    out = [linea + "\n",
           "| # | | Canal | Publicación | Campo | Hoy → Queda | Nota |",
           "|---|---|---|---|---|---|---|"]
    for n, (c, r) in enumerate(zip(plan["cambios"], res), 1):
        out.append(f"| {n} | {_MARCA[r['resultado']]} | {c['canal']} | "
                   f"{c['id_canal']} | {c['campo']} | "
                   f"{_txt(c['campo'], c['antes'])} → "
                   f"{_txt(c['campo'], c['despues'])} | {r['mensaje']} |")
    if plan.get("respaldo"):
        out.append(f"\nRespaldo: `respaldos/{plan['id']}.json`.")
    if cuenta["fallo"] or cuenta["saltado"]:
        out.append("Lo que no quedó sigue en pendientes del tablero.")
    if cuenta["en_chat"]:
        out.append("Los ⧗ se corren con el conector de Shopify y se cierran "
                   "con `confirmar <plan> <#>`.")
    return "\n".join(out)
