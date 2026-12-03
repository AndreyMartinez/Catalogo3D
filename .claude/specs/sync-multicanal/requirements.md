# Requisitos — Sincronización multicanal

## Introducción

Savia Raíz vende hoy en tres tiendas y comunica en una red:

| Canal | Cómo se maneja hoy |
|---|---|
| MercadoLibre | API propia (`ml_api.py`), Full + depósito propio, ~33 publicaciones |
| Amazon México | SP-API (`publicar-amazon`, spec `vender-amazon`), Easy Ship, pocas publicaciones |
| Shopify | Conector de Claude; 27 productos copiados de ML el 11-29; mapa en `~/.catalogo3d/shopify_productos.json` |
| Instagram | @somossaviaraiz, se publica a mano en Chrome |

Cada canal se alimentó por separado y en sesiones distintas. El resultado:
nadie sabe de un vistazo **qué producto está en qué canal**, con qué precio,
con qué fotos y con cuánto stock. Cuando se crea un producto nuevo se publica
en ML y los demás canales quedan «para después». Cuando se cambia un precio o
una foto en ML, Shopify y Amazon se quedan atrás. Un reel que se hizo para ML
no llega a Instagram, o al revés.

Esta función crea **un registro central (catálogo maestro)** y las rutinas
para mantener los canales alineados con él:

1. **Catálogo maestro** — una ficha por producto con sus variantes, y para
   cada canal el ID, precio, estado y fotos que tiene allá.
2. **Tablero de estado** — qué está publicado dónde, qué falta y qué está
   distinto entre canales.
3. **Alta en todos los canales** — un producto nuevo sale de su ficha hacia
   ML, Amazon y Shopify.
4. **Cambios propagados** — precio, título, descripción, fotos y pausa se
   reflejan en los demás canales.
5. **Stock** — un solo número de inventario propio que se reparte entre
   canales y se descuenta con cada venta.
6. **Contenido** — cada foto o video se registra y se sigue hasta Instagram,
   clips de ML, video de Amazon (si aplica) y una sección en Shopify.
7. **Bitácora** — cada cambio queda anotado con fecha, canal y respaldo.

**Queda fuera:** TikTok, Facebook y otros canales; unificar pedidos y
envíos (cada canal sigue despachando como hoy); cambiar el stock dentro de
Full (lo maneja MercadoLibre); publicar anuncios pagados; un servidor siempre
prendido con webhooks (la sincronización corre cuando se pide o con tarea
programada).

Restricciones del proyecto que mandan sobre todo lo demás:

- **Repo público.** El catálogo maestro, los IDs, precios, stock y la bitácora
  viven en `~/.catalogo3d/` (permisos 600). Al repo solo entran los scripts,
  el skill y este spec.
- **Solo biblioteca estándar de Python 3** en los scripts.
- **Cada cambio real en un canal necesita el «sí» explícito del usuario** en el
  chat, después de ver qué va a cambiar. Leer y comparar no necesita permiso.
- **Respaldo antes de escribir**: el estado previo de lo que se cambia se
  guarda antes de tocarlo, como ya se hace con ML.

## Requisitos

### Requisito 1 — Catálogo maestro

**Historia:** Como dueño de la tienda, quiero una sola ficha por producto con
lo que tiene en cada canal, para dejar de reconstruirlo cada vez desde cero.

#### Criterios de aceptación

1. El sistema DEBERÁ guardar por producto: nombre, SKU propio, categoría,
   variantes (color), medidas y peso de paquete, costo por pieza, fotos y
   videos, y por cada canal su ID, precio, estado (activo / pausado /
   borrador / no publicado) y fecha de la última revisión.
2. CUANDO se corre la carga inicial ENTONCES el sistema DEBERÁ armar el
   catálogo desde lo que ya existe —publicaciones de ML, el mapa de Shopify y
   las publicaciones de Amazon— agrupando las variantes de color de un mismo
   producto, sin crear nada en ningún canal.
3. SI una publicación de un canal no se puede asociar con seguridad a un
   producto ENTONCES el sistema DEBERÁ dejarla en una lista «sin asociar» y
   preguntar, en lugar de adivinar.
4. El SKU propio DEBERÁ ser estable: renombrar un producto o cambiarle el
   precio no le cambia el SKU.
5. El catálogo DEBERÁ vivir en `~/.catalogo3d/` con permisos 600 y nunca
   dentro del repo.

### Requisito 2 — Tablero de estado

**Historia:** Como dueño de la tienda, quiero ver en una tabla qué producto
está en qué canal y qué no cuadra, para saber qué falta sin revisar cuatro
páginas.

#### Criterios de aceptación

1. CUANDO el usuario pide el estado ENTONCES el sistema DEBERÁ leer los
   canales en vivo y mostrar una tabla: producto × canal, con estado, precio y
   stock en cada celda.
2. El sistema DEBERÁ marcar las diferencias: precio distinto entre canales,
   producto activo en un canal y pausado en otro, título o fotos que cambiaron
   en un canal y no en los demás, y producto que falta en un canal.
3. El sistema DEBERÁ listar al final los pendientes en orden de importancia:
   primero lo que pierde ventas (sin stock, pausado por error, precio
   equivocado), luego lo que falta publicar y al último las diferencias de
   texto o fotos.
4. SI un canal no responde (token vencido, conector sin autenticar) ENTONCES
   el sistema DEBERÁ mostrar el resto del tablero y decir qué canal no se leyó
   y por qué.
5. SI un producto se marcó como «no va en este canal» ENTONCES el tablero NO
   DEBERÁ contarlo como pendiente.

### Requisito 3 — Alta de un producto nuevo en las tres tiendas

**Historia:** Como dueño de la tienda, quiero que al terminar un producto
nuevo salga a ML, Amazon y Shopify desde una sola ficha, para no publicarlo
tres veces ni olvidar un canal.

#### Criterios de aceptación

1. CUANDO el usuario da de alta un producto ENTONCES el sistema DEBERÁ crear su
   ficha y mostrar una vista previa por canal (título, precio, fotos,
   descripción, categoría, envío) antes de publicar nada.
2. CUANDO el usuario aprueba ENTONCES el sistema DEBERÁ publicar en los
   canales aprobados y guardar en la ficha el ID que devolvió cada uno.
3. SI un canal falla al publicar ENTONCES el sistema DEBERÁ conservar lo que sí
   se publicó en los otros, anotar el error en la bitácora y dejar ese canal
   como pendiente.
4. El sistema DEBERÁ respetar las reglas que ya existen por canal: en Shopify
   no usar fotos de fondo blanco y publicar en el canal Tienda online; en ML
   fotos 1200×1200; en Amazon el flujo de `publicar-amazon`.
5. CUANDO el producto ya existe en un canal ENTONCES el sistema NO DEBERÁ
   duplicarlo; DEBERÁ asociar la publicación existente.

### Requisito 4 — Cambios propagados

**Historia:** Como dueño de la tienda, quiero que un cambio de precio, texto,
fotos o pausa se pueda llevar a los demás canales, para que no queden
desalineados.

#### Criterios de aceptación

1. CUANDO el usuario cambia un dato en la ficha (precio, título, descripción,
   fotos, activo/pausado) ENTONCES el sistema DEBERÁ mostrar qué cambiaría en
   cada canal, valor anterior → valor nuevo, y esperar el «sí».
2. CUANDO el tablero detecta que un dato cambió directo en un canal (por
   ejemplo, el precio en ML) ENTONCES el sistema DEBERÁ ofrecer llevarlo a la
   ficha y a los demás canales, o regresarlo.
3. El sistema DEBERÁ permitir precio distinto por canal cuando el usuario lo
   fije a propósito (por ejemplo, Amazon más caro por comisión), y no marcarlo
   como diferencia.
4. CUANDO se aplica un cambio ENTONCES el sistema DEBERÁ guardar antes el
   estado previo de cada canal tocado para poder regresarlo.

### Requisito 5 — Stock

**Historia:** Como dueño de la tienda, quiero un solo número de piezas en casa
que se descuente cuando vendo en cualquier canal, para no vender lo que no
tengo ni dejar un canal en cero teniendo piezas.

#### Criterios de aceptación

1. El sistema DEBERÁ distinguir dos stocks: **inventario propio** (piezas en
   casa, compartido entre el depósito de ML, Amazon Easy Ship y Shopify) y
   **stock en Full** (de MercadoLibre, solo lectura).
2. CUANDO el usuario registra un conteo o una tanda impresa ENTONCES el sistema
   DEBERÁ actualizar el inventario propio y ofrecer repartirlo a los canales.
3. CUANDO se corre la sincronización de stock ENTONCES el sistema DEBERÁ leer
   las ventas nuevas de cada canal desde la última corrida, descontarlas del
   inventario propio (las de Full no) y poner el mismo número en los canales
   que comparten ese inventario.
4. SI el inventario propio de una variante llega a cero ENTONCES el sistema
   DEBERÁ poner cero en los canales que lo comparten y avisar; SI llega al
   mínimo fijado (2 por defecto, como el depósito de ML hoy) ENTONCES DEBERÁ
   avisar que toca imprimir.
5. SI un producto se imprime sobre pedido ENTONCES el sistema DEBERÁ permitir
   marcarlo así y publicar un stock fijo sin descontar.
6. La sincronización de stock DEBERÁ poder correr sola con una tarea
   programada; los cambios de stock que siguen la regla aprobada no piden «sí»
   cada vez, pero quedan en la bitácora.

### Requisito 6 — Contenido en todos los canales

**Historia:** Como dueño de la tienda, quiero que cada foto o video que hago
quede registrado y se suba a todos los lugares donde sirve, para que el
trabajo de contenido rinda en todos los canales.

#### Criterios de aceptación

1. CUANDO se crea una pieza de contenido (foto de producto, foto con ambiente,
   reel) ENTONCES el sistema DEBERÁ registrarla con su archivo, el producto al
   que pertenece y sus destinos posibles.
2. El sistema DEBERÁ conocer los destinos por tipo: foto → galería de ML,
   Amazon y Shopify, y publicación de Instagram; video vertical → reel de
   Instagram, clip de ML, sección de video en Shopify y video de Amazon si la
   cuenta lo permite.
3. El sistema DEBERÁ respetar las reglas de cada destino: ML no acepta precio,
   envío ni fotos fijas en clips; Instagram lleva etiqueta de IA si la imagen
   es de Gemini; Shopify sin fondo blanco.
4. CUANDO el usuario pide los pendientes de contenido ENTONCES el sistema
   DEBERÁ listar qué pieza falta subir a qué destino, y el estado de las ya
   subidas (en revisión, aprobada, rechazada).
5. SI un destino no se puede automatizar (por ejemplo, Instagram desde Chrome)
   ENTONCES el sistema DEBERÁ preparar el archivo y el texto listos para subir
   y registrar la subida cuando el usuario confirme.
6. La tienda Shopify DEBERÁ tener una sección donde aparezcan los videos o
   fotos de redes de los productos, alimentada desde el registro de contenido.

### Requisito 7 — Bitácora y seguimiento

**Historia:** Como dueño de la tienda, quiero un historial de qué se cambió,
dónde y cuándo, para entender qué pasó cuando algo cambia en ventas.

#### Criterios de aceptación

1. CUANDO el sistema escribe en un canal ENTONCES DEBERÁ anotar en la bitácora:
   fecha y hora, canal, producto, qué cambió (antes → después) y quién lo
   aprobó (usuario o regla automática).
2. CUANDO el usuario pregunta por un producto ENTONCES el sistema DEBERÁ
   mostrar su historia: cuándo se publicó en cada canal, cambios de precio,
   fotos y contenido subido.
3. La bitácora DEBERÁ vivir en `~/.catalogo3d/` y nunca entrar al repo.

### Requisito 8 — Seguridad y fallas

**Historia:** Como dueño de la tienda, quiero que la sincronización nunca
rompa una publicación que vende, para poder confiar en ella.

#### Criterios de aceptación

1. El sistema NO DEBERÁ borrar publicaciones en ningún canal; lo más que hace
   es pausar, con «sí».
2. SI un cambio afecta más de 5 publicaciones a la vez ENTONCES el sistema
   DEBERÁ decirlo explícitamente en la vista previa antes del «sí».
3. SI dos canales dicen cosas distintas y no se sabe cuál es la buena ENTONCES
   el sistema DEBERÁ preguntar y no aplicar nada.
4. El sistema NO DEBERÁ copiar tokens, credenciales ni datos de venta al repo,
   al chat ni a un commit.

## Preguntas abiertas

Respóndelas al revisar; cambian el diseño:

1. **Stock en casa:** ¿tienes piezas impresas en casa para Shopify, Amazon y el
   depósito de ML, o todo lo que no es Full se imprime sobre pedido?
2. **Amazon video:** Amazon solo deja subir videos con Registro de Marca.
   ¿Lo tienes o lo damos por «no aplica» por ahora?
3. **Instagram:** ¿está bien que yo deje listo el archivo y el texto, y tú (o
   yo con Chrome) lo publiques? La API de Instagram pide cuenta Empresa
   conectada a Facebook.
4. **Shopify desde scripts:** hoy Shopify solo se toca con el conector dentro
   del chat. Para que la sincronización de stock corra sola hace falta una
   app privada con token en `~/.catalogo3d/`. ¿Vale crearla?
