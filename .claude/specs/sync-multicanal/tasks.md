# Plan de implementación — Sincronización multicanal

El orden persigue una cosa: **leer antes de escribir**. Las tareas 1 a 5 no
tocan ningún canal: arman el catálogo, lo comparan y muestran el tablero
contra los datos reales. Hasta que el tablero cuadre con lo que el usuario ve
en ML, Amazon y Shopify, no se escribe nada. A partir de la 6 empiezan las
escrituras, siempre primero contra el canal falso de las pruebas y después en
**una** publicación real, ida y vuelta, con el «sí».

Todo el código vive en `.claude/skills/multicanal/scripts/` (lo llamo
`scripts/` abajo); los datos, en `~/.catalogo3d/multicanal/`.

- [x] 1. Esqueleto, rutas privadas y canal falso
  - [x] 1.1 Rutas y guardado privado
    - `scripts/privado.py`: carpeta `~/.catalogo3d/multicanal/` (700),
      `leer_json`/`guardar_json` con permisos 600 y escritura atómica
      (archivo temporal + `rename`); se niega a escribir dentro del repo.
    - _Requisitos: 1.5, 7.3, 8.4_
  - [x] 1.2 Interfaz de canal y canal falso
    - `scripts/canales/base.py`: `Canal`, `Foto`, `Venta`, `Cambio`,
      `Resultado` (dataclasses).
    - `scripts/canales/falso.py`: canal en memoria configurable (datos,
      fallas forzadas, ventas).
    - _Requisitos: 2.4, 3.3_
  - [x] 1.3 Arranque de pruebas
    - `scripts/pruebas.py` con `HOME` temporal; primeras pruebas: los
      archivos quedan en 600, escribir dentro del repo lanza error.
    - `python3 scripts/pruebas.py` pasa.
    - _Requisitos: 1.5, 8.4_

- [x] 2. Comparación a tres bandas
  - `scripts/comparar.py`: `comparar(ficha, foto, visto) -> [Diferencia]` con
    `origen` (`ficha`/`canal`/`desconocido`), `precio_canal`, `no_va`, y
    `pendientes(diferencias)` ordenados según el diseño.
  - Pruebas: las cuatro filas de la tabla de origen, precio por canal a
    propósito, `no_va`, orden de pendientes.
  - _Requisitos: 2.2, 2.3, 2.5, 4.2, 4.3, 8.3_

- [ ] 3. Adaptadores de lectura (sin escribir en ningún canal)
  - [x] 3.1 MercadoLibre
    - `colecta-full/scripts/ml_api.py`: agregar `enviar(metodo, ruta,
      cuerpo, encabezados=None)` con el mismo refresco de token (se usa
      hasta la tarea 7).
    - `scripts/canales/ml.py`: `disponible`, `leer` (título, precio,
      estado, fotos, huella de descripción, stock Full y depósito),
      `ventas_desde` sin las de `fulfillment`.
    - Verificar en vivo con 3 publicaciones: los números cuadran con lo que
      muestra ML.
    - _Requisitos: 2.1, 2.4, 5.1, 5.3_
  - [x] 3.2 Amazon
    - `scripts/canales/amazon.py`: cliente SP-API con `urllib`, credenciales
      desde `~/.catalogo3d/amazon_credenciales.json`, reintento en 429/5xx;
      `leer` con `getListingsItem`, `ventas_desde` con `getOrders`.
    - Verificar en vivo con 2 SKU de `publicadas.json`.
    - _Requisitos: 2.1, 2.4, 5.3_
  - [ ] 3.3 Shopify
    - `scripts/canales/shopify.py`: Admin GraphQL con token de
      `~/.catalogo3d/shopify_credenciales.json`; sin token, `disponible()`
      devuelve `(False, "modo conector")`.
    - Shopify ya no deja crear apps desde el admin: la app se crea en el Dev
      Dashboard y se autentica con *client credentials grant* (token de 24 h
      pedido al vuelo). El usuario pega `client_id` y `client_secret` en
      `~/.catalogo3d/shopify_credenciales.json` (plantilla 600 ya creada); yo
      no los veo en el chat. Código listo; falta verificar en vivo.
    - En espera: las claves se piden cuando hagan falta (tarea 7 o la
      sincronización diaria). Mientras, las variantes de Shopify se leen con
      el conector del chat y se guardan en `shopify_variantes.json`.
    - _Requisitos: 2.1, 2.4_
  - [x] 3.4 Instagram
    - `scripts/canales/instagram.py`: adaptador manual (`disponible` =
      `(False, "manual")`, `leer` desde `contenido.json`).
    - _Requisitos: 6.5_

- [x] 4. Carga inicial del catálogo
  - `scripts/catalogo.py`: modelo de ficha, SKU `SR-<CAT>-<NNN>` estable,
    `cargar()` desde las publicaciones de ML + `shopify_productos.json` +
    `amazon/publicadas.json`, agrupando colores; lo dudoso a `sin_asociar`.
  - `scripts/multicanal.py`: subcomandos `cargar` y `asociar`.
  - Pruebas: dos colores → una ficha; uno que no casa → `sin_asociar`; dos
    cargas → mismos SKU.
  - Correr en vivo y revisar con el usuario la lista `sin_asociar`.
  - Hecho (11-30): 28 fichas, 3 sin asociar. Se agregó lo que salió de los
    datos reales: color en «Tono», publicaciones gemelas (`otras`, comparten
    stock) con `asociar --duplicada`, y ficha nueva desde Amazon con
    `asociar … nuevo --nombre`. 12-01: 0 sin asociar; las de Amazon con
    `retirado` no cuentan y salen de la ficha.
  - _Requisitos: 1.1–1.5_

- [x] 5. Tablero de estado
  - `multicanal.py estado [--canal] [--sku] [--json]`: lee los canales
    disponibles, compara, guarda `visto.json`, imprime la tabla producto ×
    canal y los pendientes; canal caído = aviso y el resto sigue.
  - Prueba con el canal falso caído.
  - Correr en vivo; el usuario confirma que la tabla cuadra con lo que ve.
  - Hecho (12-01): `scripts/tablero.py` + `estado`. Shopify sin claves se
    lee con el conector del chat y se guarda con `guardar-shopify` (vale
    24 h; trae precio, estado y stock, no fotos ni descripción). Lo que falta
    en un canal sale una vez por producto, o por color si el canal tiene
    otros colores. En vivo: 28 productos, 47 pendientes (3 pausados, 19
    precios, 25 faltan); el usuario confirmó que cuadra (12-03).
  - _Requisitos: 2.1–2.5_

- [x] 6. Planes, respaldos y bitácora (contra el canal falso)
  - `scripts/planes.py`: crear, resumir (aviso de más de 5), `aplicar`
    (rechaza aplicado o de más de 24 h, relee y salta un `antes` desfasado,
    respalda, sigue tras un fallo).
  - `scripts/bitacora.py`: añadir evento, `historia(sku)`.
  - `multicanal.py aplicar <plan>`.
  - Pruebas con el canal falso: respaldo antes de escribir, fallo parcial,
    plan viejo, `antes` desfasado, aviso de más de 5, ningún cambio de tipo
    borrar.
  - Hecho (12-03): `planes.py` (crear, resumen, aplicar, reporte),
    `bitacora.py` (anotar, historia) y `aplicar <plan> [--ver]`. Un canal que
    no se puede respaldar no se toca; `estado` solo acepta activo o pausado.
    77 pruebas; nada escrito en canales reales.
  - _Requisitos: 3.3, 4.4, 7.1, 8.1, 8.2_

- [ ] 7. Escritura en canales reales
  - [x] 7.1 `aplicar`/`respaldar` en `ml.py` (precio, título, descripción,
    fotos, pausar/activar, stock de depósito con `x-version`).
  - [x] 7.2 Lo mismo en `amazon.py` con `patchListingsItem`.
  - [x] 7.3 Lo mismo en `shopify.py`; en modo conector, el plan trae las
    mutaciones GraphQL listas para correrlas en el chat.
  - Prueba real: un cambio de precio de $1 en **una** publicación por canal,
    ida y vuelta, cada uno con su «sí»; revisar respaldo y bitácora.
  - Código hecho (12-03), 88 pruebas sin red: escritura en ML (precio,
    título, descripción, fotos, pausar/activar, depósito con `x-version`),
    Amazon (`patchListingsItem`; el precio solo cambia `our_price` del
    público general y respeta el máximo) y Shopify (con claves escribe; sin
    claves deja la mutación «⧗ en el chat» y se cierra con `confirmar`). ML
    ya no deja pedir varias publicaciones juntas (403 ResourceDeprecated):
    ahora se piden una por una.
  - Prueba real **en espera**: el usuario pidió no escribir por ahora
    (12-03). Planes armados sin aplicar: ML Tocador MLM6411463746 $209→$210,
    Amazon Acanalado negro SR-PCUB-9836-NEG $198→$229, Shopify Tocador
    $209→$210. Vencen a las 24 h; al retomar, rearmarlos.
  - _Requisitos: 4.1, 4.4, 7.1_

- [ ] 8. Cambiar y adoptar
  - `multicanal.py cambiar <SKU> …` y `adoptar <SKU> <campo> <canal>`:
    actualizan la ficha y arman el plan; `--canal` limita a uno.
  - Pruebas: un precio por canal no se pisa; adoptar desde ML genera plan
    solo para los otros canales.
  - _Requisitos: 4.1–4.3_

- [ ] 9. Stock
  - [ ] 9.1 Modelo y comandos
    - `scripts/stock.py`: `modo` (`existencias`/`sobre_pedido`), `contar`,
      `impresas`, objetivos por canal, avisos de cero y de mínimo.
    - Pruebas: venta de Full no descuenta; pedido repetido descuenta una vez;
      cero → objetivo 0.
    - _Requisitos: 5.1, 5.2, 5.4, 5.5_
  - [ ] 9.2 Sincronizar y modo automático
    - `stock sincronizar [--auto]` con `pedidos_contados`; `--auto` solo
      aplica planes de puro stock que no superan `propio`.
    - Plan único para activar el seguimiento de inventario en Shopify en las
      variantes con `existencias`.
    - Prueba: `--auto` rechaza un plan con un cambio de precio.
    - _Requisitos: 5.3, 5.6, 7.1_
  - [ ] 9.3 Tarea programada diaria
    - Crear con el usuario la tarea programada que corre
      `stock sincronizar --auto` y reporta avisos.
    - _Requisitos: 5.6_

- [ ] 10. Alta de producto en las tres tiendas
  - `multicanal.py alta <ficha.json>`: crea la ficha y el plan de
    publicación por canal con vista previa (título, precio, fotos,
    descripción, categoría, envío); reglas por canal (sin fondo blanco en
    Shopify y publicar en Tienda online; 1200×1200 en ML; flujo de Amazon);
    si ya existe, asocia en vez de duplicar.
  - Prueba con el canal falso; prueba real con el próximo producto nuevo.
  - _Requisitos: 3.1–3.5_

- [ ] 11. Registro de contenido
  - `scripts/contenido.py` y subcomandos `contenido nuevo | pendientes |
    preparar | subido`: destinos por tipo, reglas por destino, carpeta
    `~/Desktop/Savia Raiz/por_subir/…` con `texto.txt`, estados.
  - Pruebas: una foto de estudio no va a Shopify; reel con `ia` lleva la
    etiqueta; video de Amazon apagado por config.
  - Cargar los reels y fotos que ya existen (Japandi, Ondas, aros, Gato).
  - _Requisitos: 6.1–6.5_

- [ ] 12. Sección «En redes» en Shopify
  - Definición del metaobjeto `contenido_redes` (plan con «sí»).
  - Sección `sr-redes.liquid` (portada, últimos 8) y bloque de producto, con
    el estilo Bento; captura en escritorio y celular antes de publicar el
    tema con «sí».
  - `contenido preparar <id> shopify` arma el plan `fileCreate` + entrada del
    metaobjeto.
  - _Requisitos: 6.2, 6.6_

- [ ] 13. Historia de un producto
  - `multicanal.py historia <SKU>` desde la bitácora y `contenido.json`.
  - _Requisitos: 7.2_

- [ ] 14. Skill y punta a punta
  - `.claude/skills/multicanal/SKILL.md` (cuándo se usa, plan → «sí» →
    aplicar, qué es manual); fila nueva en la tabla de skills de
    `CLAUDE.md`; `producto-nuevo` y el flujo de reels terminan llamando a
    `alta` y `contenido nuevo`.
  - Ensayo completo: `estado` → un cambio de precio → `stock sincronizar` →
    un reel registrado y preparado para IG.
  - _Requisitos: todos_
