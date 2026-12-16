#!/usr/bin/env python3
"""Convierte un análisis (JSON) en un PDF visual (y su HTML), y lo abre.

Uso:
    python3 reporte.py analisis.json salida.pdf     # PDF + HTML al lado, y lo abre
    python3 reporte.py analisis.json salida.html    # solo la página
    --no-abrir                                      # no abrir al terminar

Solo biblioteca estándar. El PDF lo imprime Chrome (o Edge/Brave/Chromium)
sin ventana, desde el HTML; si no hay ninguno, queda el HTML y lo dice.
La página no carga nada de internet: gráficos en HTML/CSS y SVG en línea.

El JSON lleva un título y una lista de bloques; cada bloque tiene «tipo».
Los tipos y sus campos están en ../SKILL.md (sección «Bloques»).
"""

import base64
import html
import mimetypes
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ESTADOS = {  # una palabra con fondo de color: el color nunca va solo
    "bien": "Bien",
    "ojo": "Cuidado",
    "mal": "Mal",
    "neutro": "—",
}
NUMERO = re.compile(r"^[−+\-]?\$?[\d,.]+ ?%?$")
EVIDENCIA = {"medido": "medido", "correlación": "correlación",
             "correlacion": "correlación", "suposición": "suposición",
             "suposicion": "suposición"}


def e(x):
    return html.escape(str(x), quote=True)


def dinero(v, signo=False):
    if v is None:
        return "—"
    s = f"${abs(v):,.0f}"
    if v < 0:
        return "−" + s
    return ("+" + s) if signo else s


def num(v, unidad="", signo=False):
    if v is None:
        return "—"
    if unidad == "$":
        return dinero(v, signo)
    t = f"{abs(v):,.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{abs(v):,}"
    pre = "−" if v < 0 else ("+" if signo and v > 0 else "")
    return f"{pre}{t}{unidad}"


def chip(estado, palabra=None):
    if not estado:
        return ""
    palabra = palabra or ESTADOS.get(estado, ESTADOS["neutro"])
    return f'<span class="chip chip-{e(estado)}">{e(palabra)}</span>'


def chip_evidencia(ev):
    if not ev:
        return ""
    ev = EVIDENCIA.get(ev, ev)
    return f'<span class="ev ev-{e(ev)}">{e(ev)}</span>'


def cabeza(b):
    t = f'<h2>{e(b["titulo"])}</h2>' if b.get("titulo") else ""
    if b.get("sub"):
        t += f'<p class="sub">{e(b["sub"])}</p>'
    return t


# ---------------------------------------------------------------- bloques

def b_mensaje(b):
    est = b.get("estado", "neutro")
    return (f'<section class="mensaje m-{e(est)}">{chip(est)}'
            f'<p>{e(b["texto"])}</p></section>')


def b_kpis(b):
    tiles = []
    for k in b["items"]:
        delta = ""
        if k.get("delta"):
            delta = f'<span class="delta">{e(k["delta"])}</span>'
        tiles.append(
            f'<div class="kpi" title="{e(k.get("ayuda", ""))}">'
            f'<div class="kpi-et">{e(k["etiqueta"])}</div>'
            f'<div class="kpi-v">{e(k["valor"])}</div>'
            f'<div class="kpi-pie">{chip(k.get("estado"), k.get("palabra"))}{delta}</div>'
            + (f'<div class="kpi-nota">{e(k["nota"])}</div>' if k.get("nota") else "")
            + "</div>")
    return f'<section>{cabeza(b)}<div class="kpis">{"".join(tiles)}</div></section>'


def b_barras(b):
    """Barras horizontales ordenadas. Con valores negativos se vuelven
    divergentes: a la derecha lo que gana (azul), a la izquierda lo que
    pierde (rojo), con eje en cero."""
    filas = b["filas"]
    u = b.get("unidad", "")
    vals = [f["valor"] for f in filas]
    hay_neg = any(v < 0 for v in vals)
    mx = max([abs(v) for v in vals] + [1e-9])
    pos = max([v for v in vals if v > 0] + [0])
    neg = max([-v for v in vals if v < 0] + [0])
    total = (pos + neg) or 1
    cero = neg / total * 100 if hay_neg else 0
    out = []
    for f in filas:
        v = f["valor"]
        if hay_neg:
            ancho = abs(v) / total * 100
            izq = cero if v >= 0 else cero - ancho
        else:
            ancho, izq = v / mx * 100, 0
        clase = "neg" if v < 0 else ("dest" if f.get("destacar") else "pos")
        tip = f'{f["nombre"]}: {num(v, u, hay_neg)}' + (f' · {f["nota"]}' if f.get("nota") else "")
        out.append(
            f'<div class="fila" title="{e(tip)}">'
            f'<div class="nom">{e(f["nombre"])}'
            + (f'<small>{e(f["nota"])}</small>' if f.get("nota") else "")
            + '</div><div class="pista">'
            + (f'<i class="cero" style="left:{cero:.2f}%"></i>' if hay_neg else "")
            + f'<span class="bar {clase}" style="left:{izq:.2f}%;width:{max(ancho, 0.6):.2f}%"></span>'
            f'</div><div class="val">{e(num(v, u, hay_neg))}</div></div>')
    ley = ""
    if hay_neg:
        ley = ('<div class="ley"><span><i class="sw pos"></i>gana</span>'
               '<span><i class="sw neg"></i>pierde</span></div>')
    return f'<section>{cabeza(b)}{ley}<div class="barras">{"".join(out)}</div></section>'


def b_columnas(b):
    """Columnas en el tiempo (semanas, días). Negativas hacia abajo."""
    filas = b["filas"]
    u = b.get("unidad", "")
    vals = [f["valor"] for f in filas]
    sg = any(v < 0 for v in vals)
    top, bot = max(vals + [0]), min(vals + [0])
    largo = max(len(str(f["etiqueta"])) for f in filas)
    alto, base_y, ancho_col = 150, 20, max(56, largo * 7 + 16)
    rango = (top - bot) or 1
    escala = alto / rango
    y0 = base_y + top * escala
    w = len(filas) * ancho_col + 20
    h = base_y + alto + 44
    partes = [f'<line class="eje" x1="10" x2="{w - 10}" y1="{y0:.1f}" y2="{y0:.1f}"/>']
    for i, f in enumerate(filas):
        v = f["valor"]
        cx = 10 + i * ancho_col + ancho_col / 2
        bw = min(24, ancho_col - 16)
        hh = abs(v) * escala
        clase = "neg" if v < 0 else ("dest" if f.get("destacar") else "pos")
        if v >= 0:
            y, r = y0 - hh, f'M{cx - bw/2:.1f},{y0:.1f} V{y0 - hh + 4:.1f} q0,-4 4,-4 H{cx + bw/2 - 4:.1f} q4,0 4,4 V{y0:.1f} Z'
            ty = y - 6
        else:
            y, r = y0, f'M{cx - bw/2:.1f},{y0:.1f} V{y0 + hh - 4:.1f} q0,4 4,4 H{cx + bw/2 - 4:.1f} q4,0 4,-4 V{y0:.1f} Z'
            ty = y0 + hh + 14
        if hh < 4:
            r = f'M{cx - bw/2:.1f},{y0 - 1:.1f} h{bw} v2 h-{bw} Z'
        partes.append(
            f'<g class="hov"><title>{e(f["etiqueta"])}: {e(num(v, u, sg))}</title>'
            f'<rect x="{cx - ancho_col/2 + 2:.1f}" y="0" width="{ancho_col - 4}" height="{h}" class="hit"/>'
            f'<path d="{r}" class="m-{clase}"/>'
            f'<text x="{cx:.1f}" y="{ty:.1f}" class="vtxt">{e(num(v, u, sg))}</text>'
            f'<text x="{cx:.1f}" y="{h - 8}" class="etq">{e(f["etiqueta"])}</text></g>')
    svg = (f'<svg viewBox="0 0 {w} {h}" class="cols" role="img" '
           f'aria-label="{e(b.get("titulo", ""))}">{"".join(partes)}</svg>')
    return f'<section>{cabeza(b)}{svg}</section>'


def b_cascada(b):
    """De dónde sale y a dónde se va el dinero: arranca en «inicio» y cada
    paso resta; la última fila es lo que queda."""
    ini = b["inicio"]
    pasos = b["pasos"]
    fin = ini - sum(p["valor"] for p in pasos)
    mx = max(ini, 1)
    filas = [(b.get("etiqueta_inicio", "Ventas"), 0, ini, "pos", dinero(ini), None)]
    corre = ini
    for p in pasos:
        nuevo = corre - p["valor"]
        pct = p["valor"] / ini * 100 if ini else 0
        filas.append((p["nombre"], nuevo, corre, "costo", "−" + dinero(p["valor"]),
                      f'{pct:.0f} %'))
        corre = nuevo
    filas.append((b.get("etiqueta_fin", "Te queda"), min(0, fin), max(0, fin),
                  "neg" if fin < 0 else "fin", dinero(fin, True),
                  f'{fin / ini * 100:.1f} %' if ini else None))
    out = []
    for nom, a, z, clase, val, pct in filas:
        izq, ancho = a / mx * 100, (z - a) / mx * 100
        out.append(
            f'<div class="fila" title="{e(nom)}: {e(val)}{" · " + e(pct) + " de las ventas" if pct else ""}">'
            f'<div class="nom">{e(nom)}</div><div class="pista">'
            f'<span class="bar {clase}" style="left:{izq:.2f}%;width:{max(ancho, 0.6):.2f}%"></span></div>'
            f'<div class="val">{e(val)}{f"<small>{e(pct)}</small>" if pct else ""}</div></div>')
    return f'<section>{cabeza(b)}<div class="barras cascada">{"".join(out)}</div></section>'


def b_consumo(b):
    """Por fila: lo que deja (barra gris) y lo que cuesta (barra naranja encima).
    Si el costo pasa lo que deja, la parte de más va en rojo."""
    filas = b["filas"]
    u = b.get("unidad", "$")
    et_d, et_c = b.get("etiqueta_deja", "deja"), b.get("etiqueta_cuesta", "cuesta")
    mx = max([max(f["deja"], f["cuesta"]) for f in filas] + [1e-9])
    out = []
    for f in filas:
        d, c = f["deja"], f["cuesta"]
        pct = c / d * 100 if d > 0 else None
        if pct is None:
            est, lectura = "mal", "pierde"
        elif pct > 100:
            est, lectura = "mal", f"{pct:.0f} %"
        elif pct > b.get("umbral_ojo", 60):
            est, lectura = "ojo", f"{pct:.0f} %"
        else:
            est, lectura = "bien", f"{pct:.0f} %"
        dentro = min(c, max(d, 0))
        exceso = c - dentro
        tip = f'{f["nombre"]}: {et_d} {num(d, u)}, {et_c} {num(c, u)}'
        out.append(
            f'<div class="fila" title="{e(tip)}"><div class="nom">{e(f["nombre"])}'
            + (f'<small>{e(f["nota"])}</small>' if f.get("nota") else "")
            + '</div><div class="pista doble">'
            f'<span class="bar deja" style="left:0;width:{max(d, 0) / mx * 100:.2f}%"></span>'
            f'<span class="bar cuesta" style="left:0;width:{dentro / mx * 100:.2f}%"></span>'
            + (f'<span class="bar exceso" style="left:{dentro / mx * 100:.2f}%;width:{exceso / mx * 100:.2f}%"></span>' if exceso > 0 else "")
            + f'</div><div class="val">{chip(est)}<small>{e(lectura)}</small></div></div>')
    ley = (f'<div class="ley"><span><i class="sw deja"></i>{e(et_d)}</span>'
           f'<span><i class="sw cuesta"></i>{e(et_c)}</span>'
           f'<span><i class="sw exceso"></i>{e(et_c)} de más</span></div>')
    return f'<section>{cabeza(b)}{ley}<div class="barras">{"".join(out)}</div></section>'


def b_tabla(b):
    cols = b["columnas"]
    cab = "".join(f"<th>{e(c)}</th>" for c in cols)
    cuerpo = []
    for fila in b["filas"]:
        celdas = []
        for c in fila:
            if isinstance(c, dict):
                celdas.append(f'<td class="{ "n" if c.get("num") else ""}">{e(c.get("v", ""))}{chip(c.get("estado"))}</td>')
            else:
                es_num = isinstance(c, (int, float)) or (isinstance(c, str) and NUMERO.match(c.strip()) is not None)
                celdas.append(f'<td class="{"n" if es_num else ""}">{e(c)}</td>')
        cuerpo.append("<tr>" + "".join(celdas) + "</tr>")
    tabla = f'<div class="tw"><table><thead><tr>{cab}</tr></thead><tbody>{"".join(cuerpo)}</tbody></table></div>'
    if b.get("plegada", True):
        return (f'<section><details><summary>{e(b.get("titulo", "Ver la tabla"))}</summary>'
                f'{tabla}</details></section>')
    return f'<section>{cabeza(b)}{tabla}</section>'


def b_acciones(b):
    items = []
    for i, a in enumerate(b["items"], 1):
        items.append(
            f'<li><span class="nro">{i}</span><div><p>{e(a["texto"])}</p>'
            + (f'<small>{e(a["por_que"])}</small>' if a.get("por_que") else "")
            + f'</div>{chip_evidencia(a.get("evidencia"))}</li>')
    return f'<section>{cabeza(b)}<ol class="acciones">{"".join(items)}</ol></section>'


COLORES_REPARTO = ["var(--c-ml)", "var(--c-mat)", "var(--c-pub)", "var(--c-queda)",
                   "var(--c-5)", "var(--c-6)"]


def b_reparto(b):
    """De cada venta, en una sola barra: lo que se lleva cada quien y lo que
    queda. Una fila por producto o por escenario. Los segmentos van en el
    mismo orden en todas las filas, con su leyenda arriba."""
    nombres = b["partes"]  # p. ej. ["Mercado Libre", "Material", "Publicidad", "Te queda"]
    out = []
    for f in b["filas"]:
        vals = f["valores"]
        tot = sum(max(v, 0) for v in vals) or 1
        segs, piezas = [], []
        for i, (n, v) in enumerate(zip(nombres, vals)):
            if v <= 0:
                continue
            w = v / tot * 100
            col = COLORES_REPARTO[i % len(COLORES_REPARTO)]
            txt = dinero(v) if w >= 11 else ""
            segs.append(f'<span class="seg" style="width:{w:.2f}%;background:{col}" '
                        f'title="{e(n)}: {e(dinero(v))}"><em>{e(txt)}</em></span>')
            piezas.append(f'<span><i class="sw" style="background:{col}"></i>{e(n)} <b>{e(dinero(v))}</b></span>')
        neg = [v for v in vals if v < 0]
        extra = (f'<span class="falta">faltan {e(dinero(-sum(neg)))}</span>' if neg else "")
        out.append(
            f'<div class="rep"><div class="rep-cab"><b>{e(f["nombre"])}</b>'
            + (f'<small>{e(f["nota"])}</small>' if f.get("nota") else "")
            + f'</div><div class="rep-bar">{"".join(segs)}</div>'
            f'<div class="rep-ley">{"".join(piezas)}{extra}</div></div>')
    return f'<section>{cabeza(b)}{"".join(out)}</section>'


def b_meta(b):
    """Lo que hay contra lo que hace falta, por fila (p. ej. ventas al día
    contra ventas al día que pagan la publicidad). Barra = lo que hay; raya
    negra = lo que hace falta. Bien si hay el doble, cuidado si alcanza
    justo, mal si no alcanza."""
    filas = b["filas"]
    u = b.get("unidad", "")
    et_v, et_m = b.get("etiqueta_valor", "hay"), b.get("etiqueta_meta", "hace falta")
    mx = max([max(f["valor"], f["meta"]) for f in filas] + [1e-9]) * 1.08
    out = []
    for f in filas:
        v, m = f["valor"], f["meta"]
        if m <= 0:
            est = "bien"
        elif v >= 2 * m:
            est = "bien"
        elif v >= m:
            est = "ojo"
        else:
            est = "mal"
        clase = {"bien": "pos", "ojo": "pos", "mal": "neg"}[est]
        tip = f'{f["nombre"]}: {et_v} {num(v, u)} · {et_m} {num(m, u)}'
        out.append(
            f'<div class="fila" title="{e(tip)}"><div class="nom">{e(f["nombre"])}'
            + (f'<small>{e(f["nota"])}</small>' if f.get("nota") else "")
            + f'</div><div class="pista"><span class="bar {clase}" style="left:0;width:{max(v / mx * 100, 0.6):.2f}%"></span>'
            f'<i class="raya" style="left:{m / mx * 100:.2f}%"></i></div>'
            f'<div class="val">{chip(est, f.get("palabra"))}<small>{e(num(v, u))} de {e(num(m, u))}</small></div></div>')
    ley = (f'<div class="ley"><span><i class="sw pos"></i>{e(et_v)}</span>'
           f'<span><i class="raya-ley"></i>{e(et_m)}</span></div>')
    return f'<section>{cabeza(b)}{ley}<div class="barras">{"".join(out)}</div></section>'


def b_nota(b):
    return f'<p class="nota">{e(b["texto"])}</p>'


def b_lado_a_lado(b):
    return ('<div class="lado">' + "".join(BLOQUES[x["tipo"]](x) for x in b["bloques"])
            + "</div>")


def imagen(ruta):
    """La imagen va dentro del HTML (data URI) para que el PDF no dependa de
    rutas; si no existe, un recuadro que lo dice."""
    r = Path(ruta).expanduser()
    if not r.exists():
        return f'<div class="sinimg">sin imagen<br><small>{e(r.name)}</small></div>'
    tipo = mimetypes.guess_type(str(r))[0] or "image/png"
    datos = base64.b64encode(r.read_bytes()).decode()
    return f'<img src="data:{tipo};base64,{datos}" alt="{e(r.stem)}">'


def b_fichas(b):
    """Una tarjeta por propuesta: sus imágenes (conceptos, renders) arriba y
    las líneas de la ficha abajo. Para propuestas de producto-nuevo."""
    tarjetas = []
    for f in b["items"]:
        imgs = "".join(imagen(x) for x in f.get("imagenes", []))
        lineas = "".join(f'<tr><th>{e(k)}</th><td>{e(v)}</td></tr>'
                         for k, v in f.get("lineas", []))
        punt = f'<span class="punt">{e(f["puntaje"])}</span>' if f.get("puntaje") else ""
        tarjetas.append(
            f'<article class="ficha"><header><h3>{e(f["nombre"])}</h3>'
            f'<small>{e(f.get("categoria", ""))}</small>{punt}'
            f'{chip(f.get("estado", "neutro"), f.get("palabra"))}</header>'
            f'<div class="imgs">{imgs}</div><table>{lineas}</table></article>')
    return f'<section>{cabeza(b)}{"".join(tarjetas)}</section>'


BLOQUES = {
    "mensaje": b_mensaje, "kpis": b_kpis, "barras": b_barras,
    "columnas": b_columnas, "cascada": b_cascada, "consumo": b_consumo,
    "tabla": b_tabla, "acciones": b_acciones, "nota": b_nota,
    "lado_a_lado": b_lado_a_lado, "reparto": b_reparto, "meta": b_meta,
    "fichas": b_fichas,
}

CSS = """
.r{color-scheme:light;
 --plano:#f1ede2;--sup:#fcfcfb;--t1:#1d1913;--t2:#52514e;--t3:#898781;
 --grid:#e1e0d9;--eje:#c3c2b7;--pista:#efeee9;--borde:rgba(11,11,11,.10);
 --azul:#2a78d6;--naranja:#eb6834;--rosa:#c97380;
 --bien:#0ca30c;--bien-t:#006300;--ojo:#fab219;--mal:#d03b3b;--mal-t:#b42828;--gris:#c3c2b7;
 --c-ml:#9a988f;--c-mat:#eda100;--c-pub:#eb6834;--c-queda:#2a78d6;--c-5:#1baf7a;--c-6:#6250d6}
@media (prefers-color-scheme:dark){.r{color-scheme:dark;
 --plano:#0d0d0d;--sup:#1a1a19;--t1:#f0efec;--t2:#c3c2b7;--t3:#898781;
 --grid:#2c2c2a;--eje:#383835;--pista:#262624;--borde:rgba(255,255,255,.10);
 --azul:#3987e5;--naranja:#d95926;--bien-t:#0ca30c;--mal-t:#e66767;--gris:#5a5955}}
*{box-sizing:border-box}
body{margin:0;background:var(--plano)}
.r{font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--t1);
 background:var(--plano);min-height:100vh;padding:28px 18px 60px}
.hoja{max-width:980px;margin:0 auto}
header{display:flex;align-items:baseline;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:18px}
header h1{font-size:26px;margin:0;letter-spacing:-.01em}
header .fecha{color:var(--t2);font-size:13px}
header .marca{color:var(--rosa);font-weight:600;font-size:13px;letter-spacing:.08em;text-transform:uppercase}
section{background:var(--sup);border:1px solid var(--borde);border-radius:14px;padding:18px 20px;margin:14px 0}
h2{font-size:16px;margin:0 0 4px}
.sub{color:var(--t2);font-size:13px;margin:0 0 12px}
.mensaje{display:flex;gap:12px;align-items:center;font-size:18px;font-weight:600}
.mensaje p{margin:0}
.m-mal{border-left:5px solid var(--mal)}.m-ojo{border-left:5px solid var(--ojo)}
.m-bien{border-left:5px solid var(--bien)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px}
.kpi{border:1px solid var(--borde);border-radius:12px;padding:12px 14px}
.kpi-et{color:var(--t2);font-size:13px}
.kpi-v{font-size:30px;font-weight:650;letter-spacing:-.02em;font-variant-numeric:tabular-nums;margin:2px 0 4px}
.kpi-pie{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.kpi-nota{color:var(--t3);font-size:12px;margin-top:4px}
.delta{color:var(--t2);font-size:12px}
.chip{display:inline-block;font-size:12px;font-weight:700;padding:2px 10px;border-radius:6px;white-space:nowrap}
.chip-bien{background:#dff3df;color:#0a5a0a}
.chip-ojo{background:#fdeec4;color:#5c4100}
.chip-mal{background:#f8dddd;color:#9e1f1f}
.chip-neutro{background:var(--pista);color:var(--t2)}
.ev{font-size:11px;color:var(--t3);border:1px solid var(--borde);border-radius:6px;padding:0 6px;white-space:nowrap;align-self:start}
.ley{display:flex;gap:16px;color:var(--t2);font-size:12px;margin:0 0 10px}
.ley span{display:inline-flex;gap:6px;align-items:center}
.sw{width:12px;height:12px;border-radius:3px;display:inline-block}
.barras .fila{display:grid;grid-template-columns:minmax(120px,34%) 1fr 92px;gap:12px;align-items:center;padding:5px 0;border-radius:6px}
.barras .fila:hover{background:var(--pista)}
.nom{font-size:14px;line-height:1.25}
.nom small,.val small{display:block;color:var(--t3);font-size:12px}
.val{text-align:right;font-variant-numeric:tabular-nums;font-weight:600;font-size:14px}
.val .chip{margin-left:auto}
.pista{position:relative;height:22px}
.pista .cero{position:absolute;top:-4px;bottom:-4px;width:1px;background:var(--eje)}
.bar{position:absolute;top:3px;height:16px;border-radius:4px}
.pos,.sw.pos{background:var(--azul)}.dest{background:var(--rosa)}
.neg,.sw.neg{background:var(--mal)}
.costo{background:var(--naranja)}.fin{background:var(--azul)}
.cascada .fila:first-child .bar{background:var(--gris)}
.doble .deja,.sw.deja{background:var(--gris)}
.doble .cuesta,.sw.cuesta{background:var(--naranja);top:7px;height:8px}
.sw.cuesta{height:12px}
.doble .exceso,.sw.exceso{background:var(--mal);top:7px;height:8px}
.sw.exceso{height:12px}
.raya{position:absolute;top:-3px;bottom:-3px;width:3px;margin-left:-1px;background:var(--t1);border-radius:2px}
.raya-ley{display:inline-block;width:3px;height:14px;background:var(--t1);border-radius:2px}
.rep{margin:12px 0 16px}
.rep-cab{display:flex;gap:10px;align-items:baseline;margin-bottom:6px}
.rep-cab small{color:var(--t3)}
.rep-bar{display:flex;gap:2px;height:30px}
.seg{display:flex;align-items:center;justify-content:center;border-radius:4px;min-width:3px}
.seg em{font-style:normal;font-size:13px;font-weight:700;color:#fff}
.rep-ley{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:6px;font-size:13px;color:var(--t2)}
.rep-ley span{display:inline-flex;gap:6px;align-items:center}
.rep-ley b{color:var(--t1)}
.falta{color:var(--mal-t);font-weight:700}
.cols{width:100%;height:auto;max-height:260px;display:block}
.cols .eje{stroke:var(--eje);stroke-width:1}
.cols .m-pos{fill:var(--azul)}.cols .m-neg{fill:var(--mal)}.cols .m-dest{fill:var(--rosa)}
.cols .hit{fill:transparent}.cols .hov:hover .hit{fill:var(--pista)}
.cols .vtxt{font-size:12px;font-weight:600;fill:var(--t1);text-anchor:middle}
.cols .etq{font-size:11px;fill:var(--t2);text-anchor:middle}
.acciones{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.acciones li{display:grid;grid-template-columns:30px 1fr auto;gap:12px;align-items:start}
.acciones p{margin:0;font-weight:600}
.acciones small{color:var(--t2);font-size:13px}
.nro{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:var(--t1);color:var(--sup);font-weight:700}
.nota{color:var(--t3);font-size:12px;margin:8px 4px}
details summary{cursor:pointer;font-weight:600}
.tw{overflow-x:auto;margin-top:10px}
table{border-collapse:collapse;width:100%;font-size:13px}
th{text-align:left;color:var(--t2);font-weight:600;border-bottom:1px solid var(--eje);padding:6px 8px}
td{border-bottom:1px solid var(--grid);padding:6px 8px;vertical-align:top}
td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td .chip{margin-left:6px}
.lado{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.lado section{margin:0}
@media (max-width:620px){.barras .fila{grid-template-columns:1fr 84px}
 .barras .pista{grid-column:1/-1;grid-row:2}}
.ficha{border-top:1px solid var(--grid);padding:14px 0 6px}
.ficha:first-of-type{border-top:0}
.ficha header{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin-bottom:8px}
.ficha h3{margin:0;font-size:17px;color:var(--t1)}
.ficha header small{color:var(--t3)}
.ficha .punt{margin-left:auto;font-weight:700;color:var(--t1)}
.ficha .imgs{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin-bottom:8px}
.ficha img{width:100%;border-radius:8px;display:block}
.ficha .sinimg{aspect-ratio:1;display:grid;place-items:center;background:var(--pista);border-radius:8px;color:var(--t3);text-align:center}
.ficha table{width:100%;border-collapse:collapse;font-size:13px}
.ficha th{width:118px;text-align:left;vertical-align:top;color:var(--t3);font-weight:600;padding:3px 8px 3px 0}
.ficha td{color:var(--t2);padding:3px 0}
@media print{@page{size:letter;margin:12mm}
 .ficha{break-inside:avoid}.ficha .imgs{grid-template-columns:1fr 1fr}.ficha img{max-height:84mm;object-fit:contain}
 *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
 .r{background:#fff;padding:0;min-height:0}section{border-color:#ddd}
 .fila,.rep,.kpi,.acciones li,tr,.cols,.mensaje{break-inside:avoid}h2,.sub,.ley{break-after:avoid}
 .barras .fila:hover{background:none}}
"""


def pagina(datos, pdf=False):
    cuerpo = "".join(BLOQUES[b["tipo"]](b) for b in datos["bloques"])
    if pdf:
        cuerpo = cuerpo.replace("<details>", "<details open>")
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(datos["titulo"])}</title><style>{CSS}</style></head>
<body><div class="r"><div class="hoja">
<header><div><div class="marca">{e(datos.get("marca", "Savia Raíz"))}</div>
<h1>{e(datos["titulo"])}</h1></div>
<div class="fecha">{e(datos.get("fecha", ""))}</div></header>
{cuerpo}
{f'<p class="nota">{e(datos["fuente"])}</p>' if datos.get("fuente") else ""}
</div></div></body></html>"""


NAVEGADORES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]


def navegador():
    for n in NAVEGADORES:
        if Path(n).exists():
            return n
    for n in ("google-chrome", "chromium", "chromium-browser", "msedge"):
        if shutil.which(n):
            return shutil.which(n)
    return None


def a_pdf(html_path, pdf_path):
    nav = navegador()
    if not nav:
        return False
    subprocess.run([nav, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()],
                   check=True, capture_output=True, timeout=120)
    return pdf_path.exists()


def abrir(ruta):
    cmd = {"darwin": ["open"], "win32": ["cmd", "/c", "start", ""]}.get(sys.platform, ["xdg-open"])
    subprocess.run(cmd + [str(ruta)], check=False)


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    abrir_al_final = "--no-abrir" not in argv
    argv = [a for a in argv if a != "--no-abrir"]
    if len(argv) != 2:
        print(__doc__)
        return 2
    datos = json.loads(Path(argv[0]).read_text())
    salida = Path(argv[1])
    salida.parent.mkdir(parents=True, exist_ok=True)
    if salida.suffix.lower() != ".pdf":
        salida.write_text(pagina(datos))
        print(salida.resolve())
        if abrir_al_final:
            abrir(salida)
        return 0
    html_path = salida.with_suffix(".html")
    html_path.write_text(pagina(datos))
    pdf_html = salida.with_name(salida.stem + ".imprimir.html")
    pdf_html.write_text(pagina(datos, pdf=True))
    try:
        ok = a_pdf(pdf_html, salida)
    finally:
        pdf_html.unlink(missing_ok=True)
    if not ok:
        print(f"Sin Chrome/Edge para hacer el PDF; queda la página: {html_path.resolve()}")
        if abrir_al_final:
            abrir(html_path)
        return 1
    print(salida.resolve())
    if abrir_al_final:
        abrir(salida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
