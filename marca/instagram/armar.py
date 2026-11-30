"""Arma las primeras publicaciones y portadas de destacadas de @somossaviaraiz.

Usa Pillow (no es parte del motor de generadores). Las fotos de producto salen
de las carpetas locales del negocio; la salida va a
~/Desktop/Logo Savia Raiz/Instagram/ porque no se versiona.

    python3 marca/instagram/armar.py
"""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

AQUI = Path(__file__).resolve().parent
MARCA = AQUI.parent
CASA = Path.home() / "Desktop"
FOTOS = CASA / "own design 3d/Pruebas de productos/fotos"
ML = CASA / "Publicaciones ML"
SALIDA = CASA / "Logo Savia Raiz/Instagram"

CREMA = (0xF1, 0xED, 0xE2)
CARBON = (0x1D, 0x19, 0x13)
ROSA = (0xC9, 0x73, 0x80)
GRIS = (0x6B, 0x64, 0x5A)

W, H = 1080, 1350  # 4:5


def fuente(nombre, tam):
    rutas = {
        "titulo": ("/System/Library/Fonts/Supplemental/Futura.ttc", 0),
        "titulo_bold": ("/System/Library/Fonts/Supplemental/Futura.ttc", 2),
        "texto": ("/System/Library/Fonts/Avenir Next.ttc", None),
    }
    ruta, idx = rutas[nombre]
    if idx is None:  # Avenir Next Regular
        for i in range(12):
            f = ImageFont.truetype(ruta, tam, index=i)
            if f.getname()[1] == "Regular":
                return f
        idx = 0
    return ImageFont.truetype(ruta, tam, index=idx)


def espaciado(d, xy, texto, f, fill, track=0.18, anchor_centro=True):
    """Texto en mayúsculas con espacio entre letras (como el logo)."""
    ancho = sum(f.getlength(c) for c in texto) + track * f.size * (len(texto) - 1)
    x, y = xy
    if anchor_centro:
        x -= ancho / 2
    for c in texto:
        d.text((x, y), c, font=f, fill=fill)
        x += f.getlength(c) + track * f.size
    return ancho


def envolver(texto, f, ancho_max):
    lineas = []
    for parrafo in texto.split("\n"):
        actual = ""
        for palabra in parrafo.split():
            prueba = (actual + " " + palabra).strip()
            if f.getlength(prueba) <= ancho_max:
                actual = prueba
            else:
                lineas.append(actual)
                actual = palabra
        lineas.append(actual)
    return lineas


def cabeza_arepo(alto):
    im = Image.open(AQUI / "perfil_1080.png").convert("RGB")
    g = ImageOps.invert(im.convert("L")).point(lambda v: 255 if v > 90 else 0)
    im = im.crop(g.getbbox())
    s = alto / im.height
    return im.resize((int(im.width * s), alto), Image.LANCZOS)


def pie(lienzo, d, texto="@somossaviaraiz"):
    cab = cabeza_arepo(70)
    x = W // 2 - (cab.width + 20 + int(fuente("titulo", 26).getlength(texto))) // 2
    lienzo.paste(cab, (x, H - 120))
    d.text((x + cab.width + 20, H - 100), texto, font=fuente("titulo", 26), fill=GRIS)


def lienzo():
    im = Image.new("RGB", (W, H), CREMA)
    return im, ImageDraw.Draw(im)


# ---------- publicaciones de producto ----------

def producto(origen, destino, foco_x=0.5):
    im = Image.open(origen).convert("RGB")
    lado = min(im.size)
    ancho = int(lado * W / H)
    x0 = int((im.width - ancho) * foco_x)
    im = im.crop((x0, 0, x0 + ancho, lado)).resize((W, H), Image.LANCZOS)
    im.save(destino, quality=92)


# ---------- carruseles de consejos ----------

def portada_consejo(destino, antetitulo, titulo, subtitulo):
    im, d = lienzo()
    espaciado(d, (W / 2, 250), antetitulo, fuente("titulo", 34), ROSA, track=0.3)
    ft = fuente("titulo_bold", 92)
    y = 360
    for linea in envolver(titulo, ft, W - 200):
        d.text((W / 2, y), linea, font=ft, fill=CARBON, anchor="ma")
        y += 112
    y += 40
    d.ellipse((W / 2 - 9, y, W / 2 + 9, y + 18), fill=ROSA)
    y += 70
    fs = fuente("texto", 40)
    for linea in envolver(subtitulo, fs, W - 260):
        d.text((W / 2, y), linea, font=fs, fill=GRIS, anchor="ma")
        y += 56
    ancho = espaciado(d, (W / 2 - 40, H - 230), "DESLIZA", fuente("titulo", 28), CARBON, track=0.3)
    xf = W / 2 - 40 + ancho / 2 + 30  # flecha dibujada: Futura no trae «→»
    ym = H - 230 + 17
    d.line((xf, ym, xf + 60, ym), fill=CARBON, width=3)
    d.line((xf + 46, ym - 12, xf + 60, ym, xf + 46, ym + 12), fill=CARBON, width=3)
    pie(im, d)
    im.save(destino, quality=95)


def lamina_consejo(destino, numero, total, titulo, texto):
    im, d = lienzo()
    fn = fuente("titulo", 230)
    d.text((140, 170), f"{numero}", font=fn, fill=ROSA)
    d.text((W - 140, 210), f"{numero} / {total}", font=fuente("titulo", 28), fill=GRIS, anchor="ra")
    ft = fuente("titulo_bold", 66)
    y = 520
    for linea in envolver(titulo, ft, W - 280):
        d.text((140, y), linea, font=ft, fill=CARBON)
        y += 84
    y += 36
    d.line((140, y, 260, y), fill=ROSA, width=5)
    y += 50
    fx = fuente("texto", 42)
    for linea in envolver(texto, fx, W - 280):
        d.text((140, y), linea, font=fx, fill=CARBON)
        y += 62
    pie(im, d)
    im.save(destino, quality=95)


def cierre_consejo(destino, frase):
    im, d = lienzo()
    fx = fuente("titulo_bold", 64)
    y = 440
    for linea in envolver(frase, fx, W - 240):
        d.text((W / 2, y), linea, font=fx, fill=CARBON, anchor="ma")
        y += 82
    y += 60
    fs = fuente("texto", 40)
    for linea in ("Guárdalo para después", "y compártelo con quien lo necesite."):
        d.text((W / 2, y), linea, font=fs, fill=GRIS, anchor="ma")
        y += 58
    y += 50
    espaciado(d, (W / 2, y), "SEMBRAR CON AMOR · CRECER CON PACIENCIA", fuente("titulo", 24), ROSA, track=0.22)
    pie(im, d)
    im.save(destino, quality=95)


def carrusel(carpeta, portada, laminas, cierre):
    carpeta.mkdir(parents=True, exist_ok=True)
    portada_consejo(carpeta / "01_portada.jpg", *portada)
    for i, (t, x) in enumerate(laminas, 1):
        lamina_consejo(carpeta / f"{i + 1:02d}_consejo{i}.jpg", i, len(laminas), t, x)
    cierre_consejo(carpeta / f"{len(laminas) + 2:02d}_cierre.jpg", cierre)


# ---------- bienvenida ----------

def bienvenida(carpeta):
    carpeta.mkdir(parents=True, exist_ok=True)
    im, d = lienzo()
    logo = Image.open(MARCA / "logo_oficial.jpg").convert("RGB").resize((900, 900), Image.LANCZOS)
    im.paste(logo, ((W - 900) // 2, 60))
    ft = fuente("titulo_bold", 62)
    d.text((W / 2, 1000), "Hola, somos Savia Raíz", font=ft, fill=CARBON, anchor="ma")
    fs = fuente("texto", 38)
    d.text((W / 2, 1095), "Hacemos en México piezas para tu casa", font=fs, fill=GRIS, anchor="ma")
    d.text((W / 2, 1145), "que ponen cada cosa en su lugar.", font=fs, fill=GRIS, anchor="ma")
    pie(im, d)
    im.save(carpeta / "01_hola.jpg", quality=95)

    im, d = lienzo()
    cab = cabeza_arepo(380)
    im.paste(cab, ((W - cab.width) // 2, 200))
    ft = fuente("titulo_bold", 70)
    d.text((W / 2, 690), "Él es Arepo", font=ft, fill=CARBON, anchor="ma")
    fs = fuente("texto", 40)
    y = 800
    texto = ("Nuestro perro y el sello de la marca. Nos recuerda lo que queremos "
             "en cada pieza: hacerla con cariño y sin prisa, como se cuida una planta.")
    for linea in envolver(texto, fs, W - 240):
        d.text((W / 2, y), linea, font=fs, fill=GRIS, anchor="ma")
        y += 58
    pie(im, d)
    im.save(carpeta / "02_arepo.jpg", quality=95)

    im, d = lienzo()
    espaciado(d, (W / 2, 300), "LO QUE VAS A ENCONTRAR AQUÍ", fuente("titulo", 32), ROSA, track=0.25)
    puntos = [
        ("Productos", "organizadores, floreros y macetas para cada rincón"),
        ("Consejos", "trucos sencillos de orden para el día a día"),
        ("Detrás de cámaras", "cómo nace y se fabrica cada pieza"),
    ]
    y = 440
    for t, x in puntos:
        d.ellipse((150, y + 22, 168, y + 40), fill=ROSA)
        d.text((200, y), t, font=fuente("titulo_bold", 56), fill=CARBON)
        y += 80
        for linea in envolver(x, fuente("texto", 40), W - 360):
            d.text((200, y), linea, font=fuente("texto", 40), fill=GRIS)
            y += 56
        y += 50
    espaciado(d, (W / 2, H - 210), "SEMBRAR CON AMOR · CRECER CON PACIENCIA", fuente("titulo", 24), CARBON, track=0.22)
    pie(im, d)
    im.save(carpeta / "03_que_veras.jpg", quality=95)


# ---------- portadas de destacadas ----------

def hoja(bx, by, largo, ancho, ang):
    """Contorno cerrado de una hoja que nace en (bx, by) con ángulo en grados."""
    r = math.radians(ang)
    pts = []
    for k in list(range(0, 41)) + list(range(40, -1, -1)):
        t = k / 40
        lado = 1 if len(pts) < 41 else -1
        u, v = t * largo, lado * ancho * math.sin(math.pi * t) ** 0.9
        pts.append((bx + u * math.cos(r) - v * math.sin(r), by + u * math.sin(r) + v * math.cos(r)))
    return pts


def icono(nombre, lado=420):
    """Iconos de línea carbón con punto rosa, en el trazo del logo."""
    esc = 4
    L = lado * esc
    im = Image.new("RGB", (L, L), CREMA)
    d = ImageDraw.Draw(im)
    g = 18 * esc  # grosor
    c = L / 2

    def arco(caja, a0, a1):
        d.arc(caja, a0, a1, fill=CARBON, width=g)

    if nombre == "productos":  # florero
        pts = [(c - 60 * esc, 80 * esc), (c - 55 * esc, 120 * esc), (c - 95 * esc, 230 * esc),
               (c - 80 * esc, 330 * esc), (c + 80 * esc, 330 * esc), (c + 95 * esc, 230 * esc),
               (c + 55 * esc, 120 * esc), (c + 60 * esc, 80 * esc)]
        d.line(pts, fill=CARBON, width=g, joint="curve")
        d.line((c - 60 * esc, 80 * esc, c + 60 * esc, 80 * esc), fill=CARBON, width=g)
        for p in (pts[0], pts[-1], pts[3], pts[4]):
            d.ellipse((p[0] - g / 2, p[1] - g / 2, p[0] + g / 2, p[1] + g / 2), fill=CARBON)
        d.ellipse((c - 14 * esc, 205 * esc, c + 14 * esc, 233 * esc), fill=ROSA)
    elif nombre == "consejos":  # brote: tallo curvo y dos hojas
        tallo = [(c + 6 * esc * math.sin(t / 20 * math.pi), (340 - 180 * t / 20) * esc) for t in range(21)]
        d.line(tallo, fill=CARBON, width=g, joint="curve")
        for (bx, by), ang in (((c, 230 * esc), 205), ((c + 4 * esc, 190 * esc), -25)):
            d.line(hoja(bx, by, 125 * esc, 42 * esc, ang), fill=CARBON, width=g, joint="curve")
        d.line((c - 110 * esc, 340 * esc, c + 110 * esc, 340 * esc), fill=CARBON, width=g)
        d.ellipse((c - 14 * esc, 92 * esc, c + 14 * esc, 120 * esc), fill=ROSA)
    elif nombre == "opiniones":  # corazón
        pts = []
        for k in range(181):
            t = 2 * math.pi * k / 180
            x = 16 * math.sin(t) ** 3
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            pts.append((c + x * 8.5 * esc, 200 * esc - y * 8.5 * esc))
        d.line(pts, fill=CARBON, width=g, joint="curve")
        d.ellipse((c - 16 * esc, 190 * esc, c + 16 * esc, 222 * esc), fill=ROSA)
    elif nombre == "arepo":
        cab = cabeza_arepo(int(L * 0.48))
        im.paste(cab, (int(c - cab.width / 2), int(c - cab.height / 2)))
    elif nombre == "envios":  # caja
        d.polygon([(c, 90 * esc), (c + 140 * esc, 150 * esc), (c, 210 * esc), (c - 140 * esc, 150 * esc)],
                  outline=CARBON, width=g)
        d.line((c - 140 * esc, 150 * esc, c - 140 * esc, 290 * esc, c, 350 * esc, c + 140 * esc, 290 * esc,
                c + 140 * esc, 150 * esc), fill=CARBON, width=g, joint="curve")
        d.line((c, 210 * esc, c, 350 * esc), fill=CARBON, width=g)
        d.ellipse((c - 14 * esc, 136 * esc, c + 14 * esc, 164 * esc), fill=ROSA)
    return im.resize((lado, lado), Image.LANCZOS)


def destacadas(carpeta):
    carpeta.mkdir(parents=True, exist_ok=True)
    for i, n in enumerate(("productos", "consejos", "arepo", "opiniones", "envios"), 1):
        im = Image.new("RGB", (1080, 1920), CREMA)
        ic = icono(n, 680)
        caja = ImageOps.invert(ic.convert("L")).point(lambda v: 255 if v > 40 else 0).getbbox()
        ic = ic.crop(caja)  # centrado por lo dibujado, no por la caja
        k = (600 if n == "arepo" else 430) / max(ic.size)  # mismo peso visual
        ic = ic.resize((int(ic.width * k), int(ic.height * k)), Image.LANCZOS)
        im.paste(ic, ((1080 - ic.width) // 2, (1920 - ic.height) // 2))
        im.save(carpeta / f"{i}_{n}.png")


# ---------- todo ----------

CONSEJOS = {
    "sala": (
        ("SALA", "Los controles siempre a la mano", "4 hábitos para dejar de buscarlos entre los cojines"),
        [
            ("Un solo lugar para todos", "Tele, bocina, aire, decodificador: si cada uno vive en un sitio distinto, ninguno tiene casa."),
            ("Junto al sillón, no junto a la tele", "Ponlos donde te sientas. Si hay que levantarse a guardarlos, se quedan en el sillón."),
            ("De pie, no acostados", "Parados ocupan la mitad de la mesa y ves cuál es cuál sin moverlos."),
            ("Pilas de repuesto en el mismo lugar", "Dos pilas AAA al fondo del organizador te ahorran la búsqueda cuando más las necesitas."),
        ],
        "El orden que dura es el que no cuesta trabajo.",
    ),
    "cocina": (
        ("COCINA", "Cubiertos en la barra, sin desorden", "Cómo tener a la mano solo lo que usas"),
        [
            ("Fuera, solo los de diario", "Lo que usas cada día va en la barra; lo de las visitas, guardado en el cajón."),
            ("Por tipo, cada uno en su espacio", "Tenedores, cucharas y cuchillos separados: los encuentras sin mirar."),
            ("Guárdalos bien secos", "Una pasada con el trapo antes de guardarlos evita manchas y olor a humedad."),
            ("Lava el organizador cada semana", "Agua tibia y jabón; déjalo secar boca abajo antes de volver a llenarlo."),
        ],
        "Una cocina en orden se disfruta más.",
    ),
    "bano": (
        ("BAÑO", "Tu cepillo de dientes también necesita aire", "4 cuidados que casi nadie conoce"),
        [
            ("De pie y que se seque", "Guárdalo con las cerdas hacia arriba y al aire; tapado y húmedo junta bacterias."),
            ("Que no se toquen entre sí", "Cada cepillo en su espacio, sobre todo si son de toda la familia."),
            ("Cámbialo cada 3 meses", "O antes, si las cerdas ya están abiertas o después de una gripa."),
            ("Lava el portacepillos cada semana", "Ahí se junta agua y pasta. Jabón, enjuague y a secar."),
        ],
        "Lo pequeño de cada día es lo que más se nota.",
    ),
}

PRODUCTOS = {
    "p1_portacontroles_japandi.jpg": (FOTOS / "Portacontroles_Japandi_negro_ML/03_sala.jpg", 0.5),
    "p2_portacepillos_flor.jpg": (FOTOS / "Portacepillos_Flor_negro_ML/02_lavabo.jpg", 0.5),
    "p3_portacubiertos_redondo_ondas.jpg": (ML / "Organizador De Cubiertos Redondo Ondas Más Obsequios Negro (MLM3363444863)/01.jpg", 0.5),
    "p4_fregadero_ola.jpg": (FOTOS / "Organizador_Fregadero_Ola_negro_2_libre_1.jpg", 0.5),
    "p5_florero_minimalista.jpg": (ML / "Florero Decorativo Minimalista Con Regalo Cultivo Botanico Negro (MLM5431278076)/03.jpg", 0.5),
}


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, (origen, foco) in PRODUCTOS.items():
        producto(origen, SALIDA / nombre, foco)
    for clave, (portada, laminas, cierre) in CONSEJOS.items():
        carrusel(SALIDA / f"consejos_{clave}", portada, laminas, cierre)
    bienvenida(SALIDA / "bienvenida")
    destacadas(SALIDA / "destacadas")
    print("listo en", SALIDA)


if __name__ == "__main__":
    main()
