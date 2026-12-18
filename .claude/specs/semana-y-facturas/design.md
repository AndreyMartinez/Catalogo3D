# Diseño — La semana en Mi negocio y facturas por mes

## Resumen

Casi todo ya existe; solo falta juntarlo.

- La API de MercadoLibre ya se usa en `colecta-full/scripts/ml_api.py`, con
  token en `~/.catalogo3d/` y refresco solo. De ahí salen tres cosas:
  - la forma de leer órdenes y de pasar la hora a la de México
    (`traer_datos.py`);
  - el gasto diario de publicidad con `product_ads/ads/search` y
    `aggregation_type=DAILY`, que también cuenta las campañas borradas
    (`estudio-mercado/scripts/dia.py`);
  - la liga de cada publicación con su diseño, su retorno y su costo
    (`semana.catalogo()`, desde `.catalogo3d_mercadolibre.json`).
- La hoja de Google ya tiene el puente de Apps Script, con pestañas propias y
  sin tocar las ajenas (`finanzas_sheets.gs` v3).
- Los comprobantes de compra ya se suben en base64 a `~/.catalogo3d/finanzas/`.

El diseño agrega dos módulos de biblioteca estándar junto a `catalog3d.py`:

- `semana_ml.py`: trae y arma la semana;
- `facturas.py`: el archivo de facturas por mes y el paquete para el contador.

Además, la versión 4 del script de la hoja trae dos acciones nuevas.

Hay un hallazgo que ordena todo: **la cuenta de la semana debe ser una función
pura**. Recibe órdenes, publicidad, opiniones y catálogo, y devuelve la semana.
Así se prueba con datos inventados, sin red, y la parte que habla con
MercadoLibre queda delgada.

## Arquitectura

```mermaid
flowchart LR
  subgraph galería [catalog3d.py]
    UI1[Mi negocio · La semana]
    UI2[Finanzas · Facturas]
    Reloj[reloj del domingo<br/>hilo cada 15 min]
  end
  Reloj --> S[semana_ml.py]
  UI1 -- /api/semana/* --> S
  UI2 -- /api/facturas/* --> F[facturas.py]
  S -- ml_api.pedir --> ML[(API MercadoLibre)]
  F -- compras como comprador --> ML
  S -- acción «semanas» --> GS[finanzas_sheets.gs v4]
  F -- acción «facturas» --> GS
  S --> D1[~/.catalogo3d/semanas/AAAA-Www.json]
  F --> D2[~/.catalogo3d/finanzas/facturas/AAAA-MM/]
  F -. copia .-> D3[~/Desktop/SAVIA RAIZ/Facturas/AAAA-MM Mes/]
  F -. lee .-> FIN[finanzas.py: compras y comprobantes]
```

- **Cliente de MercadoLibre.** `semana_ml.py` importa `ml_api` desde
  `.claude/skills/colecta-full/scripts/`, igual que ya lo hace `dia.py`. Si
  ese archivo no está, la sección de la semana dice «Falta el cliente de
  MercadoLibre» y el resto de la galería sigue igual (mismo patrón que
  `MSG_SIN_FINANZAS`).
- **El puente con la hoja** es el mismo `_llamar` de `finanzas.py`, con la
  misma URL, el mismo secreto y la misma revisión de versión. No hay una
  segunda conexión que configurar.

## Componentes e interfaces

### `semana_ml.py`

| Función | Qué hace |
|---|---|
| `lunes_de(fecha)`, `clave(lunes)` | Semana ISO, lunes a domingo, en hora de México (huso fijo −06:00, como en `traer_datos.py`). La clave es `2026-W49`. |
| `semanas_que_faltan(ahora, guardadas)` | **Pura.** Devuelve qué semanas toca traer, en tres casos. **(a)** Es domingo ≥ 20:00 y la semana en curso no está guardada: se trae como `preliminar`. **(b)** Ya es lunes o después y la semana anterior está `preliminar` o no está: se trae como `cerrada`. **(c)** Hay huecos hacia atrás: se rellenan, hasta 8 semanas. |
| `traer_crudo(lunes)` | Habla con MercadoLibre y devuelve los datos sin cuentas (ver abajo). |
| `armar_semana(crudo, catalogo, lunes, estado)` | **Pura.** Saca los totales, las ventas por producto, la publicidad por campaña, las opiniones y «lo que quedó». |
| `traer(lunes)` | `traer_crudo` → `armar_semana` → guarda → sube a la hoja. Usa candado: si ya hay una corrida, no arranca otra. |
| `estado()` | Dice si está trabajando, la última vez que trajo, el último error y lo pendiente de subir. |
| `leer(clave)`, `listar()` | Semanas guardadas, para la página. |

Qué trae `traer_crudo`. Todo es solo lectura:

- **Órdenes pagadas** del lunes 00:00 al domingo 23:59, de 50 en 50, con
  `/orders/search`. El facturado de cada orden es `unit_price × quantity`,
  igual que en `traer_datos.py`.
- **Full o depósito** según el `logistic_type` actual de cada publicación,
  leído con `/items/{id}` una por una (el multiget `/items?ids=` lo retiró
  ML en 12-2026). Es la misma aproximación de
  `estudio-mercado`; la página la explica en una pista.
- **Publicidad:**
  - el total diario sale de `product_ads/ads/search`, en DAILY;
  - por campaña sale de `product_ads/campaigns/search`, con métricas de costo,
    ventas y unidades del periodo;
  - el sobrante del total que no cae en ninguna campaña viva va a una fila
    «Campañas borradas o sin campaña»;
  - a todo se le suma el IVA (×1.16), como en `dia.py`.

  Los nombres exactos de las métricas de campaña se confirman con una
  llamada real en la tarea 1, antes de escribir código encima.
- **Opiniones** con `/reviews/item/{id}`, una llamada por cada publicación
  activa:
  - se quitan las repetidas por id de opinión, porque las variantes las
    repiten;
  - se quedan las de la semana según su `date_created`.

### `facturas.py`

| Función | Qué hace |
|---|---|
| `leer_cfdi(bytes)` | **Pura.** Lee el XML sin importar el namespace (CFDI 3.3 y 4.0), buscando por nombre local. Devuelve fecha, emisor (nombre y RFC), receptor (nombre y RFC), subtotal, IVA trasladado, total y UUID. **Rechaza** cualquier XML con `<!DOCTYPE` o `<!ENTITY` antes de parsearlo. |
| `subir(nombre, b64, mes_visto, datos=None)` | Guarda el archivo en `facturas/AAAA-MM/`. Si es XML, el mes sale de su fecha. Si su UUID ya existe, no duplica y regresa `repetida`. Si es PDF o foto sin datos, regresa `pide_datos` para que la página muestre el formulario corto. |
| `juntar(lote)` | El PDF y el XML con el mismo nombre de archivo en una misma subida se vuelven una factura. A una factura ya guardada se le puede «Agregar PDF». |
| `editar(id, cambios)`, `borrar(id)`, `ruta(id, archivo)` | Cambiar de mes o ligar a una compra, borrar y servir el archivo. Solo se sirven ids del registro, nunca rutas sueltas (como `ruta_comprobante`). |
| `del_mes(mes)` | Las facturas subidas más las compras de `finanzas.py` que tienen comprobante (marcadas «de la compra», sin copiar el archivo). También dice cuáles faltan: compras con «tiene factura» y sin archivo. |
| `traer_ml(mes)` | Busca las compras del usuario como comprador con `/orders/search?buyer=…` y para cada una pide `/packs/{pack u orden}/fiscal_documents`. Se queda solo con las facturas cuyo **RFC receptor es el del negocio**. Un 404 se marca «sin factura del vendedor». |
| `paquete(mes)` | Arma en memoria un ZIP con `zipfile` que trae: todos los archivos del mes, con nombres sin repetir, y `resumen.csv` en UTF-8 con BOM (Excel lo abre bien), con una fila por factura. |
| `copiar_a_savia(factura)` | Copia a `~/Desktop/SAVIA RAIZ/Facturas/AAAA-MM Mes/`. Las de MercadoLibre van a `Compras ML/` y las subidas a mano a `Subidas/`. Nunca pisa un archivo distinto con el mismo nombre: le agrega un sufijo. Si la carpeta `SAVIA RAIZ` no existe, no la crea y lo dice. |

**RFC del negocio.** Se pide una sola vez en Finanzas, en el mismo diálogo de
Facturas, y se guarda en `~/.catalogo3d/finanzas/config.json` con permisos
600. Sirve para dos cosas: filtrar las facturas de MercadoLibre y marcar en
ámbar las que no vienen a su nombre. Esto último ya le pasó con el contador
en noviembre.

### Hoja de Google — `finanzas_sheets.gs` v4

Se agregan dos acciones al `doPost`. Usan los mismos `propiaOCrear` y
`refHoja`, así que siguen las mismas reglas de nombres alternos y no tocan
pestañas ajenas.

- **`semanas`** recibe `{semanas: [...], ventas: [...], opiniones: [...]}` y
  escribe tres pestañas:
  - «Semanas»: una fila por semana, la más nueva arriba;
  - «Ventas por semana»;
  - «Opiniones».

  En cada una borra las filas de las semanas que llegan (por la columna
  `semana`) y escribe las nuevas. Las demás semanas no se tocan.
- **`facturas`** recibe `{mes, filas}` y hace lo mismo en «Facturas» con la
  columna `mes`.

`VERSION = 4`. En Python, `VERSION_SCRIPT = 4`. Si la hoja tiene v3, Finanzas
muestra el mismo chip «script viejo» de siempre.

**Nota para la prueba en curso:** el usuario todavía no pega la v3. Puede
pegar directamente la v4 cuando esté lista, y la prueba de la fila escrita
en la hoja vale igual.

### Servidor (`catalog3d.py`)

| Ruta | Qué hace |
|---|---|
| GET `/api/semana?clave=` | La semana pedida (o la última) más la lista de semanas guardadas y `estado()`. |
| POST `/api/semana/traer` `{clave?}` | Arranca `traer` en un hilo y responde enseguida `{trabajando: true}`. |
| GET `/api/semana/estado` | Para que la página pregunte cada 2 s mientras trabaja. |
| GET `/api/facturas?mes=` | `del_mes(mes)`. |
| POST `/api/facturas/subir`, `/editar`, `/borrar`, `/traer_ml`, `/rfc` | Lo de arriba. |
| GET `/api/facturas/archivo?id=&n=` | Sirve el archivo de una factura. |
| GET `/api/facturas/paquete?mes=` | Descarga `Facturas AAAA-MM.zip`. |

Todas las rutas POST se agregan a la lista blanca de `do_POST`.

**El reloj del domingo** es un `threading.Timer` que se vuelve a armar cada
15 minutos. También corre una vez 10 s después de arrancar la galería, para
recuperar lo que se perdió mientras estuvo cerrada. Llama
`semanas_que_faltan` y trae lo que toque, una semana tras otra, en el mismo
hilo. Si no hay token de MercadoLibre, no hace nada y no insiste: el aviso
aparece cuando se abre Mi negocio.

### Página

**Mi negocio**, arriba del mes, lleva una sección nueva **«La semana»**:

- una cabecera con ‹ ›, la etiqueta «30 nov – 6 dic», una pastilla
  «preliminar» o «en curso» y el botón «Traer la semana»;
- 4 cifras grandes con el `kpi()` que ya existe: unidades, facturado,
  publicidad y opiniones nuevas. Cada una lleva su cambio contra la semana
  anterior, ▲ verde o ▼ rojo. En publicidad se invierte el color: subir el
  gasto es rojo;
- «Lo que quedó (estimado)», con una pista que dice de dónde sale: retorno
  menos costo de cada diseño ligado, menos publicidad. Las ventas sin diseño
  ligado se cuentan aparte, «sin retorno cargado»;
- tres bloques en columnas que se apilan en el celular:
  - Ventas por producto: tabla ordenada, con una etiqueta Full o depósito;
  - Publicidad por campaña: gasto, ventas del anuncio, ROAS y costo por
    venta;
  - Opiniones: tarjetas con estrellas, primero las de ≤3★ con borde ámbar.

Mientras trae datos, el botón dice «Trayendo…» con un spinner y la página
sigue usable. Si hay error, va una línea arriba con qué pasó y qué hacer, y
abajo la última semana guardada con su fecha.

**Finanzas** lleva una sección nueva **«Facturas de {mes}»** bajo la lista de
compras:

- una zona para soltar archivos, que acepta varios;
- los botones «Traer de MercadoLibre» y «Paquete del mes»;
- la lista de facturas: fecha, emisor, total, clip para abrirla, compra ligada
  (un `select` con las compras del mes) y menú con «Cambiar de mes» y «Borrar»;
- un bloque plegable «Faltan» con las compras sin factura.

Si una factura no trae datos, aparece un diálogo corto con fecha, emisor y
total. Antes de bajar el paquete, si falta algo, se avisa: «Faltan 3. ¿Lo
armo así?».

Todo el JS nuevo respeta la regla de esta página: **sin diagonales
invertidas**, porque vive dentro de un string de Python no-raw.

## Datos

`~/.catalogo3d/semanas/2026-W49.json`:

```json
{
  "clave": "2026-W49", "del": "2026-11-30", "al": "2026-12-06",
  "estado": "cerrada", "traida": "2026-12-07T09:10:00-06:00",
  "totales": {"ordenes": 0, "unidades": 0, "facturado": 0.0,
              "publicidad": 0.0, "opiniones": 0, "estrellas": null,
              "quedo": null, "unidades_sin_retorno": 0},
  "ventas": [{"item": "MLM…", "titulo": "…", "diseno": "….3mf",
              "unidades": 0, "facturado": 0.0, "full": true}],
  "publicidad": [{"campana": "…", "gasto": 0.0, "ventas": 0,
                  "ingreso": 0.0, "roas": null}],
  "opiniones": [{"id": 0, "item": "MLM…", "titulo": "…", "fecha": "…",
                 "estrellas": 5, "texto": "…"}],
  "en_hoja": false
}
```

`~/.catalogo3d/finanzas/facturas/indice.json` lleva una lista de facturas, y
los archivos van en `facturas/AAAA-MM/`:

```json
{"id": "f_0123456789", "mes": "2026-12", "fecha": "2026-12-03",
 "emisor": "…", "rfc_emisor": "…", "rfc_receptor": "…",
 "subtotal": 0.0, "iva": 0.0, "total": 0.0, "uuid": "…",
 "archivos": ["….xml", "….pdf"], "origen": "subida|ml",
 "compra": "c_…|null", "a_tu_nombre": true, "en_hoja": false}
```

Las dos carpetas se crean con permisos 700, y los JSON con 600. Nada de esto
va al repo.

## Errores

| Qué pasa | Qué ve el usuario |
|---|---|
| No hay token de MercadoLibre, o el refresco falla | «MercadoLibre pide volver a entrar. Corre `login.py` de colecta-full» y la última semana guardada con su fecha. |
| Sin internet | «Sin internet: muestro lo último guardado (6 dic, 20:03)». El reloj vuelve a intentar en 15 min. |
| Falla solo la publicidad o solo las opiniones | La semana se guarda con lo que sí llegó. Esa tarjeta dice «No llegó la publicidad» y queda `preliminar`, para que se vuelva a traer. |
| Ya hay una corrida | «Ya estoy trayendo la semana» (no arranca otra). |
| La hoja tiene el script v3 o anterior | El chip «script viejo» de Finanzas. La semana queda con `en_hoja: false` y se sube en la siguiente corrida. |
| XML con DOCTYPE, roto, o un archivo > 10 MB o de otro tipo | «Esa factura no la pude leer» o «Solo PDF, XML o foto de hasta 10 MB». No se guarda nada. |
| UUID repetido | «Ya tenías esta factura (3 dic, Proveedor X)». |
| No existe la carpeta SAVIA RAIZ | Se guarda en `~/.catalogo3d` y se dice «No encontré SAVIA RAIZ en el Escritorio; quedó solo en la galería». |
| Falta el RFC del negocio al pedir «Traer de MercadoLibre» | Primero se pide el RFC. |

## Pruebas

En `pruebas_galeria.py`, todo con datos inventados y un HOME temporal:

- **Semana.**
  - `semanas_que_faltan`:
    - domingo 19:59 no trae nada; domingo 20:00 trae la semana en curso como
      preliminar;
    - el lunes la cierra; con 3 semanas de hueco trae 3; nunca pasa de 8.
  - `armar_semana`:
    - una orden con dos publicaciones cuenta como 1 orden y 2 renglones;
    - una venta del domingo a las 23:30 de México cae en esa semana;
    - las opiniones repetidas por variante cuentan una vez;
    - la publicidad borrada va a su fila;
    - «lo que quedó» cuenta aparte lo que no tiene diseño ligado;
    - el cambio contra la semana anterior sale bien.
- **Traer con API falsa.** Se reemplaza `ml_api.pedir` por un diccionario
  ruta → respuesta. Casos: sin token, falla solo la publicidad, guardado
  doble sin duplicar, `en_hoja` al fallar la hoja.
- **Facturas.**
  - CFDI 3.3 y 4.0 inventados (RFC genérico `XAXX010101000`);
  - un XML con `<!ENTITY` se rechaza;
  - el mes sale de la fecha y no del día de subida;
  - el PDF y el XML se juntan; el UUID repetido no se duplica;
  - nombres con `../` se limpian;
  - las compras con comprobante entran en el mes, y la lista de faltan sale
    bien;
  - el ZIP trae los archivos y `resumen.csv` con BOM;
  - la copia a SAVIA RAIZ no pisa nada y se salta si no existe la carpeta;
  - `traer_ml` filtra por RFC receptor.
- **Hoja.** `HojaFalsa` aprende las acciones `semanas` y `facturas`, y se
  prueba que se reemplazan filas sin duplicar.

En `pruebas_script_hoja.js`:

- las acciones v4 escriben sus 3 o 1 pestañas;
- reescribir una semana no duplica y no toca las otras semanas;
- no se toca una pestaña ajena llamada «Semanas»;
- `doGet` dice «versión 4».

A mano, en el navegador, con la hoja falsa y una API de MercadoLibre falsa en
el servidor de prueba:

- Mi negocio en escritorio y a 375 px;
- el botón «Traer la semana» con su spinner;
- soltar 3 archivos en Facturas;
- bajar el paquete.

Al final, una corrida real de solo lectura contra MercadoLibre, con el
usuario.

## Respuestas reales de MercadoLibre (tarea 1, 2026-12-06)

Se confirmaron con llamadas GET de solo lectura. Aquí va solo la forma, sin
cifras.

- **`product_ads/campaigns/search`**
  - Pide el encabezado `api-version: 2` y los parámetros `date_from`,
    `date_to`, `metrics`, `limit` y `offset`.
  - Devuelve `paging` y `results[]` con estos campos: `id`, `name`, `status`
    (`active` o `paused`) y `metrics`.
  - `metrics` trae `cost`, `clicks`, `prints`, `cpc`, `direct_amount`,
    `indirect_amount`, `total_amount`, `direct_units_quantity`,
    `indirect_units_quantity`, `units_quantity`, `acos` y `roas`.
  - Decisiones para la tarjeta de publicidad:
    - las ventas del anuncio son `units_quantity` y su ingreso es
      `total_amount` (directas más indirectas, como las reporta ML);
    - el gasto es `cost × 1.16`;
    - el ROAS se calcula aquí, `total_amount / gasto con IVA`, y no se usa
      el `roas` de ML, que va sin IVA. La pista lo dice.
  - No vienen las campañas borradas, así que su gasto sale de la resta
    contra el DAILY.
- **`product_ads/ads/search` en DAILY**: `results[]` con `{date, cost}`.
- **`/reviews/item/{id}`**
  - Acepta `limit=100` y trae `paging.total`.
  - Cada elemento de `reviews[]` trae: `id`, `date_created` (UTC, con `Z`),
    `status` (`published`), `title`, `content`, `rate` (1–5), `order_id` y
    `reviewable_object.id`.
  - El día de la opinión se pasa a hora de México, igual que en las órdenes.
- **`/orders/search?buyer={yo}`**
  - Acepta los mismos filtros de fecha que las ventas. Trae `pack_id`, que
    puede ser nulo; entonces se usa el `id` de la orden.
- **`/packs/{pack}/fiscal_documents`**
  - Devuelve `{pack_id, fiscal_documents[]}`, y cada documento trae `{id,
    filename, date, file_type}`. `file_type` es `application/xml` o
    `application/pdf`.
  - Si no hay factura, responde 404 `not_found`.
  - `GET …/fiscal_documents/{id}` regresa el archivo tal cual.
  - **El PDF y el XML de una factura comparten el nombre sin extensión**, así
    que `juntar` por nombre sirve también aquí.
  - Algunos paquetes traen 4 archivos: dos facturas, una para el usuario y
    otra del vendedor a DeRemate. El filtro por RFC receptor las separa.

## Decisiones

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| El reloj vive en la galería y recupera al abrir | Una tarea programada de macOS (launchd) que corra aunque la galería esté cerrada | Así no se instala nada en el sistema. Lo pedido es verlo en la galería, y al abrirla se pone al día solo (Req. 2.2). Se puede agregar después. |
| Domingo 20:00 da una semana `preliminar` y el lunes la cierra | Esperar al lunes | Pidió verlo el domingo; las ventas de 20:00 a 23:59 se completan solas el lunes. |
| Importar `ml_api` del skill | Copiar el cliente junto a la galería | Un solo lugar para el token y el refresco; si se rompe, se arregla una vez. |
| Full o depósito según la publicación de hoy | `/shipments/{id}` por cada orden | Ahorra una llamada por venta y usa el mismo criterio que `estudio-mercado`. Se dice en la pista. |
| Acciones nuevas en la hoja (`semanas`, `facturas`) | Meterlas dentro de `reemplazar` | Si falla una, no bloquea las compras, y cada una reemplaza solo sus filas. |
| Archivos de factura fuera de la hoja y de Drive | Subirlos a Drive con DriveApp | Pedir permiso de Drive al script es otra autorización y un riesgo. La carpeta SAVIA RAIZ ya es lo que se le pasa al contador. |
| Filtrar las facturas de MercadoLibre por RFC receptor | Filtrar por el nombre «DeRemate» | El RFC no cambia de forma. Además permite marcar las facturas mal emitidas. |
| El RFC se guarda en `~/.catalogo3d` | Escribirlo en el código o en el repo | El repo es público. |
