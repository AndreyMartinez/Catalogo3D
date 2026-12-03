# Diseño — Sincronización multicanal

## Resumen

Un skill nuevo, `multicanal`, con un script de línea de comandos y un
adaptador por canal. Todo gira alrededor de **tres archivos privados** en
`~/.catalogo3d/multicanal/`: el catálogo maestro (lo que *debería* haber), la
última foto de cada canal (lo que *había* la última vez que se leyó) y la
bitácora (lo que se hizo).

El hallazgo que ordena el diseño: **comparar a tres bandas**. Con solo «ficha
vs. canal» no se sabe quién cambió: si el precio en ML dice $229 y la ficha
$219, ¿se subió en ML a propósito o la ficha está vieja? Guardando también lo
que se vio la última vez se sabe: si ML cambió desde la última lectura, el
cambio vino del canal (ofrecer llevarlo a la ficha, Req. 4.2); si no, la ficha
es la nueva (ofrecer aplicarla, Req. 4.1).

El segundo eje es **planear y luego aplicar**. Ningún comando escribe en un
canal directamente: produce un *plan* (lista de cambios antes → después) que se
muestra en el chat, y solo `aplicar <plan>` lo ejecuta, después del «sí». Así
la regla del «sí» queda en la estructura del código y no en la memoria de
quien lo corre.

## Lo que ya existe (investigado)

| Canal | Lectura | Escritura | Dónde |
|---|---|---|---|
| MercadoLibre | `ml_api.pedir()` — solo GET, refresca token solo | Se ha hecho a mano con PUT sueltos (precios, stock de depósito, portadas), con respaldos en `~/.catalogo3d/respaldo_*.json` | `.claude/skills/colecta-full/scripts/ml_api.py` |
| Amazon | `spapi.call(method, path, …)` — GET/PUT/PATCH, sin reintento | Igual que lectura | `~/.catalogo3d/amazon/scripts/spapi.py` (**fuera del repo**); mapa ML→SKU/ASIN en `~/.catalogo3d/amazon/publicadas.json` (17 publicaciones) |
| Shopify | Solo el conector de Claude (MCP) dentro del chat | Igual | Mapa ML→`shopify_id` en `~/.catalogo3d/shopify_productos.json` (27 productos) |
| Instagram | Ninguna | A mano en Chrome | `marca/instagram/armar.py` arma las imágenes |
| Clips ML | — | Subida a mano; `reel_ml.py` arma el video | Memoria «Reels ML» |

Notas que cambian el diseño:

- El stock de ML tiene dos partes: Full (`meli_facility`, solo lectura) y
  depósito propio (`seller_warehouse`). El PUT del depósito pide `locations`,
  `network_node_id` y el encabezado `x-version` (memoria «Stock depósito en
  Full»).
- En Shopify los productos se crearon **sin control de inventario**. Para
  descontar stock hay que activar el seguimiento por variante.
- Amazon usa SKUs propios de Seller Central (`5Z-…`), no los de ML. El
  catálogo maestro los guarda como ID de canal; no se renombran.

## Arquitectura

```mermaid
flowchart LR
  subgraph repo[".claude/skills/multicanal/ (repo público)"]
    CLI[multicanal.py<br>cargar · estado · alta · cambiar<br>stock · contenido · aplicar · historia]
    CAT[catalogo.py]
    CMP[comparar.py]
    PLAN[planes.py]
    BIT[bitacora.py]
    subgraph canales
      ML[ml.py]
      AMZ[amazon.py]
      SH[shopify.py]
      IG[instagram.py]
    end
  end
  subgraph priv["~/.catalogo3d/multicanal/ (600, privado)"]
    C[(catalogo.json)]
    V[(visto.json)]
    B[(bitacora.jsonl)]
    P[(planes/)]
    R[(respaldos/)]
    CO[(contenido.json)]
  end
  CLI --> CAT & CMP & PLAN
  CAT <--> C
  CMP --> V
  PLAN --> P
  PLAN -->|aplicar, tras el sí| canales
  PLAN --> R & B
  canales -->|leer| CMP
```

Un comando típico:

1. `multicanal.py estado` → cada adaptador **lee** su canal → se compara con
   la ficha y con `visto.json` → tablero + lista de pendientes. No escribe en
   ningún canal. Sí actualiza `visto.json`.
2. `multicanal.py cambiar SR-PC-007 --precio 229` → escribe la ficha y un
   plan `planes/2026-12-01T10-22_precio_SR-PC-007.json` con los cambios por
   canal → Claude lo muestra.
3. Usuario: «sí» → `multicanal.py aplicar planes/…json` → respaldo del
   estado actual de cada canal tocado → escritura → bitácora → marca el plan
   como aplicado.

## Componentes e interfaces

Todo en `.claude/skills/multicanal/scripts/`, solo biblioteca estándar.

### `multicanal.py` — línea de comandos

| Subcomando | Qué hace | Escribe en canal |
|---|---|---|
| `cargar` | Arma o completa `catalogo.json` desde ML + mapas de Shopify y Amazon. Lo que no asocia va a «sin asociar» (Req. 1.2, 1.3) | No |
| `asociar <id-canal> <SKU>` | Resuelve un «sin asociar» a mano | No |
| `estado [--canal X] [--sku S]` | Tablero producto × canal y pendientes (Req. 2) | No |
| `alta <ficha.json>` | Crea la ficha y un plan de publicación por canal (Req. 3) | Plan |
| `cambiar <SKU> --precio/--titulo/--descripcion/--fotos/--pausar/--activar [--canal X]` | Cambia la ficha y arma el plan (Req. 4.1) | Plan |
| `adoptar <SKU> <campo> <canal>` | Lleva a la ficha un cambio hecho en un canal y arma el plan para los demás (Req. 4.2) | Plan |
| `stock contar <SKU> <color> <n>` / `stock impresas <SKU> <color> <n>` | Conteo o tanda nueva (Req. 5.2) | Plan |
| `stock sincronizar [--auto]` | Lee ventas nuevas, descuenta y reparte (Req. 5.3–5.6) | Plan; con `--auto` aplica solo lo que sigue la regla |
| `contenido nuevo <archivo> <SKU> [--tipo foto/ambiente/reel]` | Registra una pieza y sus destinos (Req. 6.1–6.2) | No |
| `contenido pendientes` | Qué falta subir a dónde (Req. 6.4) | No |
| `contenido preparar <id> <destino>` | Deja archivo + texto listos en una carpeta para subir a mano (Req. 6.5) | No |
| `contenido subido <id> <destino> [--url U]` | Marca una subida manual | No |
| `aplicar <plan>` | Ejecuta un plan aprobado | **Sí** |
| `historia <SKU>` | Historia del producto desde la bitácora (Req. 7.2) | No |

Salida: Markdown a la terminal (Claude la pega en el chat); `--json` para
máquinas.

### Adaptadores `canales/*.py`

Misma interfaz para los cuatro:

```python
class Canal:
    nombre: str                      # "ml", "amazon", "shopify", "instagram"
    def disponible(self) -> tuple[bool, str]     # ¿hay token? ¿responde?
    def leer(self, ids: list[str]) -> dict[str, Foto]   # estado actual por id de canal
    def ventas_desde(self, cursor) -> tuple[list[Venta], cursor]
    def aplicar(self, cambio: Cambio) -> Resultado      # una escritura atómica
    def respaldar(self, ids) -> dict                    # estado crudo previo
```

`Foto` es lo comparable y normalizado: `titulo`, `precio`, `estado`
(`activo/pausado/borrador/no_publicado`), `stock_propio`, `stock_full`,
`fotos` (lista de identificadores), `huella_descripcion` (md5 del texto
normalizado).

- **`ml.py`** — reusa `ml_api.pedir()` para leer. Agrega a `ml_api.py` una
  función `enviar(metodo, ruta, cuerpo, encabezados=None)` (PUT/POST con el
  mismo refresco de token) en lugar de copiarlo. Stock propio vía
  `/user-products/{id}/stock` con `x-version`; ventas con `/orders/search`
  quitando las de `logistic_type == "fulfillment"` (esas salen de Full, no de
  casa).
- **`amazon.py`** — cliente SP-API **dentro del repo**, que lee
  credenciales de `~/.catalogo3d/amazon_credenciales.json` como hace
  `ml_api.py`. `spapi.py` sigue funcionando para lo que ya lo usa. Lee con
  `getListingsItem`, escribe precio, título y cantidad con
  `patchListingsItem`; ventas con `getOrders`. Video: no aplica sin Registro
  de Marca (config `amazon.video = false`).
- **`shopify.py`** — Admin GraphQL por `urllib`. Desde 2026 Shopify ya no
  deja crear apps en el admin: la app se crea en el Dev Dashboard, se instala
  en la tienda y se autentica con *client credentials grant* (`client_id` +
  `client_secret` en `~/.catalogo3d/shopify_credenciales.json`; el token dura
  24 h y se pide al vuelo). **Si no hay token**, el
  adaptador funciona en *modo conector*: `leer` y `aplicar` no corren; el
  plan sale con las mutaciones GraphQL ya escritas y Claude las ejecuta con el
  conector de Shopify en el chat. La sincronización automática de stock
  (Req. 5.6) solo cubre Shopify con token.
- **`instagram.py`** — sin API (la Graph API pide cuenta Empresa ligada a una
  página de Facebook). `aplicar` no publica: arma la carpeta lista para subir
  y deja el destino en «preparado». `disponible()` siempre devuelve
  `(False, "manual")`.

### `comparar.py`

`comparar(ficha, foto_canal, visto_anterior) -> list[Diferencia]`, con
`Diferencia(campo, ficha, canal, origen)` donde `origen` es:

| ficha vs. canal | canal vs. visto | origen | Qué ofrece |
|---|---|---|---|
| iguales | — | — | nada |
| distintos | canal cambió | `canal` | adoptar (Req. 4.2) |
| distintos | canal igual | `ficha` | aplicar (Req. 4.1) |
| distintos | sin visto previo | `desconocido` | preguntar (Req. 8.3) |

El precio se compara contra `precio_canal[canal]` si existe (Req. 4.3). Un
canal marcado `"no_va": true` no genera pendiente (Req. 2.5).

Orden de pendientes (Req. 2.3): 1) sin stock o pausado con stock; 2) precio
distinto; 3) falta en un canal; 4) título, descripción o fotos distintos.

### `planes.py`

Un plan es un JSON con `id`, `creado`, `motivo`, `origen`
(`usuario`/`regla`), y una lista de `Cambio(canal, id_canal, sku, campo,
antes, despues)`. `aplicar(plan)`:

1. Rechaza un plan ya aplicado o con más de 24 h (el canal pudo cambiar).
2. Vuelve a leer cada canal tocado; si el `antes` ya no coincide, ese cambio
   se salta y se reporta (alguien movió el canal entre el plan y el «sí»).
3. Respalda el estado crudo en `respaldos/<plan-id>.json`.
4. Aplica cambio por cambio; uno que falla no detiene los demás (Req. 3.3).
5. Escribe cada resultado en la bitácora y deja el plan con su resumen.

`resumen(plan)` cuenta las publicaciones tocadas y pone un aviso arriba si son
más de 5 (Req. 8.2). No existe ningún `Cambio` de tipo borrar (Req. 8.1).

### Stock (`stock.py`)

Por variante: `propio`, `minimo` (2 por defecto), `modo` (`existencias` o
`sobre_pedido` con `fijo` = número publicado).

`sincronizar`:

1. Por canal, `ventas_desde(cursor)`. Se guarda el ID de pedido en
   `visto.json → pedidos_contados` para no descontar dos veces aunque el
   cursor se repita.
2. `propio -= vendidas` (solo modo `existencias`, solo ventas que no salieron
   de Full).
3. Objetivo por canal = `propio` (o `fijo` en sobre pedido). Plan con los
   canales cuyo stock publicado difiere.
4. `propio == 0` → objetivo 0 y aviso; `propio <= minimo` → aviso «toca
   imprimir» (Req. 5.4).
5. Con `--auto`, el plan se marca `origen: regla` y se aplica sin «sí» (Req.
   5.6), **solo si** todos sus cambios son de stock y ninguno sube el stock
   más allá de `propio`. Cualquier otra cosa queda como plan pendiente para el
   chat.

Para que Shopify descuente hay que activar el seguimiento de inventario en
las variantes con modo `existencias`; eso lo hace un plan único en la carga.

Tarea programada: el MCP de tareas programadas de Claude corre
`stock sincronizar --auto` una vez al día y reporta los avisos.

### Contenido (`contenido.py`)

Destinos por tipo (Req. 6.2):

| Tipo | Destinos |
|---|---|
| `foto` (estudio) | galería ML, galería Amazon |
| `ambiente` | galería ML, Amazon, Shopify, publicación IG |
| `reel` (vertical) | reel IG, clip ML, sección «En redes» de Shopify, video Amazon (si `amazon.video`) |

Las reglas por destino se revisan al registrar o preparar, no al subir
(Req. 6.3): no se manda una foto `foto` (estudio, fondo blanco) a Shopify;
para un clip de ML se pide confirmar que no muestra precio ni envío; las
piezas hechas con Gemini llevan `ia: true` y el texto de IG agrega la
etiqueta.

`preparar` copia el archivo a
`~/Desktop/Savia Raiz/por_subir/<fecha>_<SKU>_<destino>/` con un
`texto.txt` (caption con hashtags para IG, título para el clip). Los estados
por destino son `pendiente → preparado → subido → (en_revision) → aprobado |
rechazado`.

**Sección de Shopify** (Req. 6.6): un *metaobjeto* `contenido_redes` con
campos `video` (archivo), `imagen` (archivo, opcional), `producto`
(referencia a producto), `enlace` (URL de IG) y `fecha`. Una sección nueva
del tema, `sr-redes.liquid`, con el estilo Bento (tarjetas redondeadas, video
silencioso en bucle), lista los últimos 8 en la portada; un bloque en la
página de producto muestra los del producto. Subir un reel a Shopify =
`fileCreate` + crear la entrada del metaobjeto: es un plan como cualquier
otro.

### `bitacora.py`

Una línea JSON por evento: `fecha`, `plan`, `canal`, `sku`, `campo`, `antes`,
`despues`, `resultado`, `aprobo` (`usuario` | `regla`). `historia(sku)` la
filtra y la ordena (Req. 7).

### Skill

`.claude/skills/multicanal/SKILL.md`: cuándo usarlo («sube esto a todas las
tiendas», «cómo está todo», «actualicé stock», «sube este reel») y la regla
de plan → «sí» → aplicar. Se agrega a la tabla de skills de `CLAUDE.md`. Los
skills `producto-nuevo` y el flujo de reels terminan llamando a `alta` y
`contenido nuevo`.

## Datos

Todo en `~/.catalogo3d/multicanal/` (carpeta 700, archivos 600).

`catalogo.json`:

```json
{
  "version": 1,
  "config": {"amazon": {"video": false}, "minimo_default": 2},
  "productos": {
    "SR-PC-007": {
      "nombre": "Portacontroles Japandi",
      "categoria": "portacontroles",
      "precio": 219,
      "precio_canal": {"amazon": 249},
      "titulo": "…", "descripcion": "…",
      "paquete": {"cm": [20, 16, 11], "kg": 0.5},
      "costo": 49.80,
      "fotos": ["japandi_sala.jpg", "japandi_mueble.jpg"],
      "variantes": {
        "NEG": {"color": "Negro", "stock": {"modo": "existencias", "propio": 3, "minimo": 2}}
      },
      "canales": {
        "ml":       {"NEG": {"id": "MLM6674992760", "variacion": null}},
        "amazon":   {"NEG": {"sku": "5Z-…", "asin": "B0…"}, "no_va": false},
        "shopify":  {"producto": "gid://shopify/Product/…", "NEG": {"variante": "gid://…"}},
        "instagram": {"no_va": false}
      }
    }
  },
  "sin_asociar": [{"canal": "ml", "id": "MLM…", "titulo": "…"}]
}
```

- **SKU** `SR-<CAT>-<NNN>` (+ `-<COLOR>` en la variante), asignado una vez en
  la carga por orden de alta y nunca regenerado (Req. 1.4). `CAT`:
  PC portacontroles, PU portacubiertos, CB cocina y baño, DE decoración.
- `visto.json`: por canal y por id, la última `Foto` y la fecha de lectura;
  cursores de ventas y `pedidos_contados`.
- `contenido.json`: por pieza `id`, `archivo`, `sku`, `tipo`, `ia`, y
  `destinos: {destino: {estado, fecha, url}}`.
- `planes/`, `respaldos/`, `bitacora.jsonl`.

La carga inicial reusa los mapas que ya existen (`shopify_productos.json`,
`amazon/publicadas.json`) y no los borra.

## Errores

| Falla | Qué ve el usuario |
|---|---|
| Token de ML vencido y refresco falla | Tablero sin columna ML y «ML no se leyó: hay que volver a autorizar (login.py)» (Req. 2.4) |
| Shopify sin token | Columna Shopify marcada «modo conector»; los cambios salen como mutaciones para que Claude las corra en el chat |
| SP-API responde 429 o 5xx | Reintento con espera (3 veces); si sigue, ese canal queda «no leído» |
| Un cambio falla al aplicar | Los demás siguen; resumen con ✗ en ese y el error del canal; queda en pendientes (Req. 3.3) |
| El canal cambió entre el plan y el «sí» | Ese cambio se salta: «el precio en ML ya no era $219, rehaz el plan» |
| Plan de más de 24 h | Se rechaza: «vuelve a correr estado» |
| Datos contradictorios sin historial | Diferencia con origen `desconocido`; no se arma plan, se pregunta (Req. 8.3) |
| Venta repetida en dos lecturas | Se ignora por `pedidos_contados` |
| Alguien corre un script fuera de `~/.catalogo3d` | Las rutas privadas son fijas; `catalogo.py` se niega a escribir dentro del repo |

## Pruebas

`.claude/skills/multicanal/scripts/pruebas.py`, sin red, con un canal falso
en memoria (`canales/falso.py`) y un `HOME` temporal:

- `comparar`: las cuatro filas de la tabla de origen; `precio_canal` no
  genera diferencia; `no_va` no genera pendiente.
- `cargar`: dos publicaciones ML del mismo producto en colores distintos →
  una ficha con dos variantes; una que no casa → `sin_asociar`; correr dos
  veces no cambia los SKU.
- `planes.aplicar`: respalda antes de escribir; un fallo no detiene el resto;
  un `antes` desfasado se salta; plan viejo rechazado; aviso de más de 5.
- `stock`: venta de Full no descuenta; el mismo pedido dos veces descuenta
  una; cero → objetivo 0; `--auto` no aplica un plan con cambios que no son
  de stock.
- Privacidad: ningún archivo escrito cae dentro del repo; los archivos
  privados quedan en 600.

A mano, contra los canales reales: `cargar` y `estado` (solo lectura) antes
de cualquier escritura; luego un `cambiar` de precio en **una** publicación de
prueba, ida y vuelta, con su «sí».

## Decisiones

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Catálogo maestro en JSON privado | Base de datos SQLite / hoja de cálculo | Un archivo legible, sin dependencias, igual que el resto de `~/.catalogo3d` |
| Comparar a tres bandas con `visto.json` | Ficha vs. canal | Sin historial no se sabe si el cambio vino del canal o de la ficha (Req. 4.2) |
| Plan → «sí» → aplicar | Comandos que escriben directo con `--confirmar` | El «sí» queda en la estructura; el plan es lo que se muestra y lo que se respalda |
| Stock propio único + Full aparte | Un stock por canal | Las piezas en casa son las mismas para los tres canales; Full no es nuestro |
| Shopify con token propio, y modo conector de respaldo | Solo conector | El conector solo funciona con Claude en el chat; la sincronización diaria necesita correr sola |
| Instagram manual con carpeta preparada | Graph API | Pide cuenta Empresa ligada a Facebook; se puede agregar después detrás del mismo adaptador |
| Video de Amazon apagado por config | Intentar subirlo | Requiere Registro de Marca |
| Sección de Shopify con metaobjeto | Metacampo de producto con lista de videos | El metaobjeto sirve para la portada (todos) y para la página de producto (filtrado), y se edita en el admin |
| Cliente SP-API nuevo en el repo | Importar `~/.catalogo3d/amazon/scripts/spapi.py` | El código debe estar versionado; las llaves sí se quedan fuera |
| Sincronización por pedido + tarea diaria | Webhooks | No hay servidor siempre prendido |
| Nunca borrar | Despublicar con borrado | Pausar se deshace; borrar pierde historial y reseñas |

## Supuestos sobre las preguntas abiertas

No se respondieron en los requisitos; el diseño toma estos valores por defecto
y los deja como configuración:

1. **Stock en casa:** todo producto empieza en `sobre_pedido` con `fijo = 2`
   (lo que hoy tiene el depósito de ML) hasta que se registre un conteo; desde
   ese momento pasa a `existencias`.
2. **Amazon video:** `false`.
3. **Instagram:** carpeta preparada + subida a mano o con Chrome.
4. **Shopify:** se recomienda crear la app propia con token; mientras no
   exista, modo conector.
