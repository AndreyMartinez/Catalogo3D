# -*- coding: utf-8 -*-
"""Expediente formal de reclamo (Concilianet/PROFECO, CONDUSEF, la propia empresa) armado con capturas reales.

python3 expediente.py caso.json [--no-abrir]

Todo el contenido vive en caso.json (ver ../referencia/caso-ejemplo.json); este archivo solo pone el diseño:
portada azul marino con partes, monto y cifras; índice con páginas; secciones con pruebas numeradas
(etiqueta PRUEBA, título, de dónde sale, captura real con borde y «Qué demuestra»); anexos con la
conversación completa mensaje por mensaje; pie «Página n de N».

Textos: admiten <b>, <i>, <br/> y <font color="#...">. Escribe & como &amp; y < como &lt;.
"""
import os, sys, json, re, shutil, subprocess
from PIL import Image as PILImage
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
                                Image, PageBreak, KeepTogether, NextPageTemplate, Flowable, CondPageBreak)
from reportlab.pdfgen import canvas as rl_canvas

# ---------------- tipografía y color ----------------
_F = "/System/Library/Fonts/Supplemental/"
_FUENTES = [("A", "Arial.ttf"), ("AB", "Arial Bold.ttf"), ("AI", "Arial Italic.ttf"),
            ("G", "Georgia.ttf"), ("GB", "Georgia Bold.ttf"), ("GI", "Georgia Italic.ttf")]
for n, f in _FUENTES:
    try: pdfmetrics.registerFont(TTFont(n, _F + f))
    except Exception:  # fuera de macOS: DejaVu
        alt = {"A": "DejaVuSans.ttf", "AB": "DejaVuSans-Bold.ttf", "AI": "DejaVuSans-Oblique.ttf",
               "G": "DejaVuSerif.ttf", "GB": "DejaVuSerif-Bold.ttf", "GI": "DejaVuSerif-Italic.ttf"}[n]
        pdfmetrics.registerFont(TTFont(n, "/usr/share/fonts/truetype/dejavu/" + alt))
from reportlab.lib.fonts import addMapping
addMapping("A", 0, 0, "A"); addMapping("A", 1, 0, "AB"); addMapping("A", 0, 1, "AI"); addMapping("A", 1, 1, "AB")

NAVY = colors.HexColor("#14213d"); TINTA = colors.HexColor("#1c1f26"); GRIS = colors.HexColor("#5b6270")
LINEA = colors.HexColor("#d5d9e0"); FONDO = colors.HexColor("#f3f5f8"); ROJO = colors.HexColor("#9f1d20")
VERDE = colors.HexColor("#1e6b47"); AMBAR = colors.HexColor("#8a5a00"); AZUL = colors.HexColor("#2b5c8a")
ORO = colors.HexColor("#c9a227")
COLOR = {"navy": NAVY, "rojo": ROJO, "verde": VERDE, "ambar": AMBAR, "azul": AZUL, "gris": GRIS, "tinta": TINTA}
hexc = lambda c: "#" + c.hexval()[2:]

def S(**k):
    return ParagraphStyle("x", fontName=k.pop("f", "A"), fontSize=k.pop("s", 9.5), leading=k.pop("l", None) or 13.6,
                          textColor=k.pop("c", TINTA), **k)
H1 = S(f="GB", s=18, l=23, c=NAVY, spaceAfter=4)
H2 = S(f="AB", s=11, l=15, c=NAVY, spaceBefore=8, spaceAfter=4)
EST = {"P": S(), "PJ": S(alignment=4), "PS": S(s=8, l=11, c=GRIS), "PB": S(f="AB")}

def p(t, st=None):
    t = re.sub(r"&(?!(amp|lt|gt|quot|nbsp|#\d+);)", "&amp;", str(t)).replace("\n", "<br/>")
    return Paragraph(t, st or EST["P"])

W = letter[0] - 40 * mm  # ancho útil
CASO = {}; DIRS = []; PAG = {}; ETIQ = {}

# ---------------- piezas ----------------
class Regla(Flowable):
    def __init__(self, w, c=LINEA, t=0.6): super().__init__(); self.w, self.c, self.t = w, c, t
    def wrap(self, *a): return self.w, self.t + 2
    def draw(self): self.canv.setStrokeColor(self.c); self.canv.setLineWidth(self.t); self.canv.line(0, 1, self.w, 1)

class Marca(Flowable):
    def __init__(self, clave): super().__init__(); self.clave = clave
    def wrap(self, *a): return 0, 0
    def draw(self): PAG[self.clave] = self.canv.getPageNumber()

def ruta(nombre):
    if os.path.isabs(os.path.expanduser(nombre)) and os.path.exists(os.path.expanduser(nombre)): return os.path.expanduser(nombre)
    for d in DIRS:
        r = os.path.join(d, nombre)
        if os.path.exists(r): return r
    raise FileNotFoundError(nombre)

def imagen(nombre, ancho_mm=150, borde=True, alto_max_mm=215):
    r = ruta(nombre); w, h = PILImage.open(r).size
    ancho = ancho_mm * mm; alto = ancho * h / w
    if alto > alto_max_mm * mm: alto = alto_max_mm * mm; ancho = alto * w / h
    im = Image(r, width=ancho, height=alto)
    if not borde: return im
    t = Table([[im]], colWidths=[ancho + 2])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINEA)] +
                          [(k, (0, 0), (-1, -1), 1) for k in ("LEFTPADDING", "RIGHTPADDING", "TOPPADDING", "BOTTOMPADDING")]))
    return t

def cabecera_prueba(cod, titulo):
    cab = Table([[p(f"PRUEBA {cod}", S(f="AB", s=7.5, l=9, c=colors.white)), p(titulo, S(f="AB", s=9.5, l=12, c=NAVY))]],
                colWidths=[22 * mm, W - 22 * mm])
    cab.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                             ("LEFTPADDING", (0, 0), (0, 0), 5), ("LEFTPADDING", (1, 0), (1, 0), 8),
                             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return cab

def que_demuestra(nota):
    return Table([[p("Qué demuestra", S(f="AB", s=8, l=11, c=NAVY)), p(nota, S(s=8.8, l=12.4))]],
                 colWidths=[26 * mm, W - 26 * mm],
                 style=[("BACKGROUND", (0, 0), (-1, -1), FONDO), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("LINEBEFORE", (0, 0), (0, 0), 2, NAVY)])

def prueba(b):
    """{"tipo":"prueba","cod","titulo","meta","img": nombre | [nombres] | [{"img","rotulo"}], "nota", "ancho"}"""
    piezas = [cabecera_prueba(b["cod"], b["titulo"]), Spacer(1, 3)]
    if b.get("meta"): piezas += [p(b["meta"], EST["PS"]), Spacer(1, 4)]
    imgs = b.get("img") or []
    if isinstance(imgs, str): imgs = [imgs]
    for x in imgs:
        if isinstance(x, dict):
            if x.get("rotulo"): piezas += [p(x["rotulo"], S(f="AB", s=7.5, l=9.5, c=NAVY)), Spacer(1, 2)]
            piezas += [imagen(x["img"], x.get("ancho", b.get("ancho", 150))), Spacer(1, 6)]
        else:
            piezas += [imagen(x, b.get("ancho", 150)), Spacer(1, 3)]
    if b.get("nota"): piezas += [Spacer(1, 4), que_demuestra(b["nota"])]
    return [KeepTogether(piezas + [Spacer(1, 14)])]

def tabla(b):
    filas, cab, tam = b["filas"], b.get("cab", True), b.get("tam", 8.2)
    anchos = list(b.get("anchos") or [W / mm / len(filas[0])] * len(filas[0]))
    if None in anchos: anchos[anchos.index(None)] = W / mm - sum(a for a in anchos if a)
    data = [[p(c, S(s=tam, l=tam + 3, f="AB" if (cab and i == 0) or (b.get("total") and i == len(filas) - 1) else "A",
                    c=colors.white if (cab and i == 0) else TINTA)) for c in r] for i, r in enumerate(filas)]
    t = Table(data, colWidths=[a * mm for a in anchos], repeatRows=1 if cab else 0)
    est = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINEA),
           ("TOPPADDING", (0, 0), (-1, -1), b.get("pad", 3.5)), ("BOTTOMPADDING", (0, 0), (-1, -1), b.get("pad", 3.5))]
    if cab: est += [("BACKGROUND", (0, 0), (-1, 0), NAVY)]
    if b.get("cebra"): est += [("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FONDO])]
    t.setStyle(TableStyle(est))
    return [t, Spacer(1, 10)]

def lista_numerada(items, color, tam_num=14, tam=9):
    out = []
    for i, it in enumerate(items, 1):
        t, d = (it[0], it[1]) if isinstance(it, (list, tuple)) else (None, it)
        cuerpo = ([p(t, EST["PB"]), Spacer(1, 1)] if t else []) + [p(d, S(s=tam, l=tam * 1.42, alignment=4))]
        f = Table([[p(f"{i}" + ("" if t else "."), S(f="GB", s=tam_num, l=tam_num + 3, c=color)), cuerpo]],
                  colWidths=[10 * mm, W - 10 * mm])
        f.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINEA),
                               ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        out.append(f)
    return out

def hallazgos(b):
    st = []
    for i, (t, d, ref) in enumerate(b["items"], 1):
        fila = Table([[p(str(i), S(f="GB", s=20, l=22, c=NAVY)),
                       [p(t, S(f="AB", s=10.2, l=13.5)), Spacer(1, 2), p(d, S(s=9.2, l=13, alignment=4))],
                       p(f"Ver sección<br/><b>{ref}</b>", S(s=7.5, l=10, c=GRIS, alignment=2))]],
                     colWidths=[12 * mm, W - 34 * mm, 22 * mm])
        fila.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINEA),
                                  ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        st.append(fila)
    return st + [Spacer(1, 8)]

def razones(b):
    st = [CondPageBreak(b.get("min_mm", 110) * mm)]
    if b.get("titulo"): st.append(p(b["titulo"], H2))
    if b.get("intro"): st += [p(b["intro"], EST["PJ"]), Spacer(1, 6)]
    return st + lista_numerada(b["items"], COLOR[b.get("color", "rojo")]) + [Spacer(1, 12)]

def peticiones(b):
    return lista_numerada(b["items"], NAVY, 13, 10) + [Spacer(1, 14)]

def chips(tags):
    return "&nbsp;&nbsp;".join(f'<font name="AB" color="{hexc(COLOR[ETIQ[t][1]])}">■ {ETIQ[t][0]}</font>' for t in tags if t in ETIQ)

def conversacion(b):
    """{"tipo":"conversacion","cabecera": img opcional, "mensajes":[{"img","fecha","quien","empresa":bool,"tags":[...]}]}"""
    st = []
    if b.get("cabecera"): st += [imagen(b["cabecera"], b.get("ancho", 150)), Spacer(1, 10)]
    for n, m in enumerate(b["mensajes"], 1):
        emp = m.get("empresa", False)
        cab = Table([[p(str(n), S(f="GB", s=9.5, l=12, c=colors.white, alignment=1)),
                      p(f'<b>{m["fecha"]}</b> · {m["quien"]}', S(s=8.6, l=11, c=NAVY if emp else TINTA)),
                      p(chips(m.get("tags", [])), S(s=7.2, l=9, alignment=2))]],
                    colWidths=[11 * mm, 85 * mm, W - 96 * mm])
        cab.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), NAVY if emp else GRIS), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                                 ("BACKGROUND", (1, 0), (-1, 0), FONDO)]))
        st.append(KeepTogether([cab, Spacer(1, 2), imagen(m["img"], b.get("ancho", 150)), Spacer(1, 9)]))
    return st

BLOQUES = {
    "prueba": prueba, "tabla": tabla, "hallazgos": hallazgos, "razones": razones, "peticiones": peticiones,
    "conversacion": conversacion,
    "texto": lambda b: [p(b["texto"], EST[b.get("estilo", "PJ")]), Spacer(1, b.get("despues", 8))],
    "h2": lambda b: [p(b["texto"], H2)],
    "salto": lambda b: [PageBreak()],
    "espacio": lambda b: [Spacer(1, b.get("mm", 6) * mm)],
    "imagen": lambda b: [imagen(b["img"], b.get("ancho", 150)), Spacer(1, 8)],
}

def seccion(s, k):
    clave = s.get("clave") or f"s{k}"
    st = [Marca(clave), p(f'<font color="{hexc(GRIS)}">{s["num"]}</font>&nbsp;&nbsp;{s["titulo"]}', H1),
          Regla(W, NAVY, 1.2), Spacer(1, 8)]
    if s.get("intro"): st += [p(s["intro"], EST[s.get("estilo_intro", "PJ")]), Spacer(1, 8)]
    for b in s.get("bloques", []): st += BLOQUES[b["tipo"]](b)
    if not s.get("sin_salto"): st.append(PageBreak())
    return st

# ---------------- portada, marco y pie ----------------
def portada():
    P = CASO["portada"]
    st = [Spacer(1, 62 * mm)]
    t = Table([[p(a, S(f="AB", s=8.5, c=GRIS)), p(b, S(s=9.5, l=13))] for a, b in P["tabla"]], colWidths=[42 * mm, W - 42 * mm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINEA), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    st += [t, Spacer(1, 10)]
    kp = P.get("kpis", [])
    if kp:
        cel = [[Paragraph(f'<font name="GB" size="17" color="{hexc(COLOR[c])}">{v}</font><br/>'
                          f'<font name="A" size="7.6" color="{hexc(GRIS)}">{e}</font>', S(l=20)) for v, e, c in kp]]
        k = Table(cel, colWidths=[W * 0.26] + [W * 0.74 / (len(kp) - 1)] * (len(kp) - 1) if len(kp) > 1 else [W])
        k.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), FONDO), ("LINEAFTER", (0, 0), (-2, -1), 0.6, colors.white),
                               ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                               ("LEFTPADDING", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        st += [k, Spacer(1, 12)]
    st += [p("CONTENIDO", S(f="AB", s=8, c=GRIS)), Spacer(1, 3)]
    filas = [[p(s["num"], S(f="AB", s=9, c=NAVY)), p(s.get("indice", s["titulo"]), S(s=9.2)),
              p(str(PAG.get(s.get("clave") or f"s{k}", "")), S(s=9, alignment=2, c=GRIS))]
             for k, s in enumerate(CASO["secciones"]) if s.get("en_indice", True)]
    ti = Table(filas, colWidths=[10 * mm, W - 26 * mm, 16 * mm])
    ti.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, LINEA), ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
    return st + [ti, NextPageTemplate("normal"), PageBreak()]

def fondo_portada(c, doc):
    P = CASO["portada"]; H = letter[1]
    c.saveState()
    c.setFillColor(NAVY); c.rect(0, H - 70 * mm, letter[0], 70 * mm, stroke=0, fill=1)
    c.setFillColor(ORO); c.rect(20 * mm, H - 70 * mm, 30 * mm, 1.6 * mm, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#aab4c8")); c.setFont("AB", 8.5)
    c.drawString(20 * mm, H - 20 * mm, P["rotulo"])
    c.setFillColor(colors.white); c.setFont("GB", 22)
    for i, l in enumerate(P["titulo"][:2]): c.drawString(20 * mm, H - (34 + 9.5 * i) * mm, l)
    c.setFont("G", 11); c.setFillColor(colors.HexColor("#dfe4ee"))
    c.drawString(20 * mm, H - 55 * mm, P["subtitulo"])
    if P.get("pie"):
        c.setFont("A", 7.5); c.setFillColor(GRIS); c.drawString(20 * mm, 12 * mm, P["pie"])
    c.restoreState()

def marco(c, doc):
    E = CASO["encabezado"]; H = letter[1]
    c.saveState(); c.setFont("AB", 7.2); c.setFillColor(NAVY)
    c.drawString(20 * mm, H - 13 * mm, E["izq"])
    c.setFont("A", 7.2); c.setFillColor(GRIS)
    c.drawRightString(letter[0] - 20 * mm, H - 13 * mm, E["der"])
    c.setStrokeColor(LINEA); c.setLineWidth(0.5); c.line(20 * mm, H - 15.5 * mm, letter[0] - 20 * mm, H - 15.5 * mm)
    c.line(20 * mm, 15 * mm, letter[0] - 20 * mm, 15 * mm)
    c.drawString(20 * mm, 11 * mm, CASO.get("pie", ""))
    c.restoreState()

class Lienzo(rl_canvas.Canvas):
    def __init__(self, *a, **k): super().__init__(*a, **k); self._pags = []
    def showPage(self): self._pags.append(dict(self.__dict__)); self._startPage()
    def save(self):
        n = len(self._pags)
        for st in self._pags:
            self.__dict__.update(st)
            if self._pageNumber > 1:
                self.setFont("A", 7.5); self.setFillColor(GRIS)
                self.drawRightString(letter[0] - 20 * mm, 11 * mm, f"Página {self._pageNumber} de {n}")
            super().showPage()
        super().save()

def construir(pdf):
    doc = BaseDocTemplate(pdf, pagesize=letter, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=22 * mm,
                          bottomMargin=20 * mm, title=CASO.get("titulo_pdf", "Expediente de reclamo"),
                          author=CASO.get("autor", ""), subject=CASO.get("asunto", ""))
    fr = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate("portada", [fr], onPage=fondo_portada), PageTemplate("normal", [fr], onPage=marco)])
    st = portada()
    for k, s in enumerate(CASO["secciones"]): st += seccion(s, k)
    while st and isinstance(st[-1], PageBreak): st.pop()
    doc.build(st, canvasmaker=Lienzo)

def main(ruta_caso, abrir=True):
    global CASO, DIRS, ETIQ
    CASO = json.load(open(ruta_caso))
    base = os.path.dirname(os.path.abspath(ruta_caso))
    DIRS = [os.path.join(base, os.path.expanduser(d)) for d in CASO.get("dirs_imagenes", ["capturas/marcadas"])]
    ETIQ = CASO.get("etiquetas", {})
    pdf = os.path.expanduser(CASO["salida"]); os.makedirs(os.path.dirname(pdf), exist_ok=True)
    construir(pdf)   # 1ª pasada: páginas de cada sección
    construir(pdf)   # 2ª pasada: índice con páginas
    for src, dst in CASO.get("copiar", []):
        shutil.copy(ruta(src), os.path.join(os.path.dirname(pdf), dst))
    from pypdf import PdfReader
    print(pdf, len(PdfReader(pdf).pages), "págs.", f"{os.path.getsize(pdf) / 1e6:.2f} MB", PAG)
    if abrir and sys.platform == "darwin": subprocess.run(["open", pdf])

if __name__ == "__main__":
    main(sys.argv[1], "--no-abrir" not in sys.argv)
