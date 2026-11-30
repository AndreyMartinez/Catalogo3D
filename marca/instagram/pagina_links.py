"""Página «links» de Instagram en Shopify (savia-raiz-2.myshopify.com/pages/links).

Instagram no hace clicables los links escritos en el texto de una publicación;
el único link clicable es el del perfil. Esta página es el «link en bio»: una
tarjeta por producto que sale en las publicaciones, en el mismo orden que la
cuadrícula (lo más nuevo arriba). Uso:

    python3 marca/instagram/pagina_links.py > /tmp/links.html

y el HTML se sube como cuerpo de la página «links» (pageUpdate en la API de Shopify).
"""

import html

TIENDA = "https://savia-raiz-2.myshopify.com"
CDN = "https://cdn.shopify.com/s/files/1/0821/7267/4264/files/"
ML = "https://www.mercadolibre.com.mx/pagina/7s7d6pkj"
UTM = "?utm_source=instagram&utm_medium=social&utm_campaign=links_bio"

# (handle, nombre corto, precio, foto) — orden de la cuadrícula, lo más nuevo arriba
PRODUCTOS = [
    ("portacontroles-bandas-3-espacios", "Portacontroles Bandas · 3 controles", 199,
     "D_853742-MLA111545025773_052026-F.jpg"),
    ("portacubiertos-redondo-ondas", "Portacubiertos Redondo Ondas", 219,
     "D_601042-MLA115110494932_082026-F.jpg"),
    ("gato-japandi-decorativo", "Gato Japandi decorativo", 219,
     "D_976755-MLA111188312492_052026-F.jpg"),
    ("portacontroles-japandi", "Portacontroles Japandi", 219,
     "D_924164-MLM120954789682_112026-F.jpg"),
    ("portacepillos-flor-doble", "Portacepillos Flor", 219,
     "D_756134-MLM122747710061_112026-F.jpg"),
    ("organizador-de-fregadero-ola-con-desague", "Organizador de fregadero Ola", 229,
     "D_619551-MLM120934498796_112026-F.jpg"),
    ("set-de-2-floreros-minimalistas", "Set de 2 floreros minimalistas", 219,
     "D_730152-MLA111831122470_062026-F.jpg"),
]

CARBON, CREMA, ROSA = "#1D1913", "#F1EDE2", "#C97380"


def tarjeta(handle, nombre, precio, foto):
    url = f"{TIENDA}/products/{handle}{UTM}"
    return (
        f'<a href="{url}" style="display:flex;align-items:center;gap:14px;'
        f'padding:10px;margin:0 0 12px;background:#fff;border-radius:16px;'
        f'text-decoration:none;color:{CARBON};border:1px solid #e4ddcc">'
        f'<img src="{CDN}{foto}?width=200" alt="{html.escape(nombre)}" width="84" height="84" '
        f'style="width:84px;height:84px;object-fit:cover;border-radius:12px;flex:none;margin:0">'
        f'<span style="flex:1;line-height:1.3"><strong style="display:block;font-size:16px">'
        f'{html.escape(nombre)}</strong><span style="font-size:14px;opacity:.75">'
        f'${precio} MXN · regalo sorpresa</span></span>'
        f'<span style="flex:none;background:{CARBON};color:{CREMA};border-radius:999px;'
        f'padding:8px 14px;font-size:14px;font-weight:600">Comprar</span></a>'
    )


def pagina():
    partes = [
        f'<div style="max-width:520px;margin:0 auto;padding:4px 0 8px">',
        f'<p style="text-align:center;margin:0 0 18px;font-size:16px">'
        f'Toca el producto que viste en Instagram 👇</p>',
        *(tarjeta(*p) for p in PRODUCTOS),
        f'<a href="{TIENDA}/collections/all{UTM}" style="display:block;text-align:center;'
        f'padding:14px;margin:18px 0 10px;background:{ROSA};color:#fff;border-radius:999px;'
        f'text-decoration:none;font-weight:600">Ver toda la tienda</a>',
        f'<a href="{ML}" style="display:block;text-align:center;padding:14px;'
        f'background:{CREMA};color:{CARBON};border-radius:999px;text-decoration:none;'
        f'font-weight:600;border:1px solid #e4ddcc">También en MercadoLibre</a>',
        "</div>",
    ]
    return "".join(partes)


if __name__ == "__main__":
    print(pagina())
