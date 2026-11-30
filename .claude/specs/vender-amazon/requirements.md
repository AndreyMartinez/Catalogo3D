# Requisitos — Vender en Amazon México

## Introducción

Savia Raíz ya publica en Amazon México: el skill `publicar-amazon` (spec
`publicador-amazon`, PR #34 todavía sin fusionar) copia publicaciones de
MercadoLibre a Amazon por la SP-API, con borrador, vista previa y el «sí» del
usuario. Ese skill termina cuando la publicación queda `BUYABLE`.

Lo que no existe es **la operación después de publicar**. Durante el primer
mes las publicaciones casi no tuvieron visitas ni ventas, y para entender por
qué, qué cobraba Amazon y si convenía anunciarse hubo que redescubrir todo a
mano en una sesión: el cliente de la API, el reporte de tráfico, que la API de
finanzas da 403, que el envío lo paga el comprador debajo de $299, que no hay
casilla de «envío gratis», que la consola de anuncios no se dibuja con el
navegador oculto. Este skill guarda ese conocimiento y las reglas de decisión
para no volver a pagarlo.

El skill responde a cinco preguntas que el usuario hace sobre Amazon:

1. ¿Cómo van mis ventas y visitas?
2. ¿Cuánto me queda de verdad por venta? (la tabla estilo MercadoLibre)
3. ¿Qué precio y qué envío pongo para no perder?
4. ¿Anuncio este producto, sigo, subo o apago?
5. ¿Qué hago con cada pedido? (enviar, pedir reseña)

**Queda fuera:** crear o corregir publicaciones (eso es `publicar-amazon`),
FBA (mandar inventario a bodegas de Amazon), Registro de Marca, registrar la
app en la API de Amazon Ads, y automatizar cambios sin el «sí» del usuario.

Restricciones del proyecto que mandan sobre todo lo demás:

- **Repo público.** Ni credenciales, ni ventas, ni depósitos, ni números de
  pedido o campaña entran al repo. El skill guarda reglas y procedimientos; los
  datos viven en `~/.catalogo3d/amazon/` y en la memoria.
- **Solo biblioteca estándar de Python 3** en los scripts.
- Cada cambio real en Amazon (precio, campaña, presupuesto, cupón, reseña)
  necesita el «sí» explícito del usuario en el chat.

## Requisitos

### Requisito 1 — Cuándo entra el skill y a quién le pasa el trabajo

**Historia:** Como usuario, quiero decir «¿cómo va Amazon?» o «anuncia este
producto en Amazon» y que se use el procedimiento correcto, para no repetir
la investigación cada vez.

#### Criterios de aceptación

1. CUANDO el usuario pregunte por ventas, visitas, pedidos, depósitos,
   ganancia, precio, envío, anuncios, cupones o reseñas de Amazon ENTONCES el
   sistema DEBERÁ usar este skill.
2. CUANDO el usuario quiera subir, corregir o activar una publicación de
   Amazon ENTONCES el sistema DEBERÁ mandarlo a `publicar-amazon` y no
   duplicar ese flujo.
3. CUANDO el skill arranque ENTONCES DEBERÁ leer primero el estado guardado
   del canal (publicaciones, campañas activas, reglas vigentes) desde
   `~/.catalogo3d/amazon/` y la memoria, y no desde números escritos en el
   skill.
4. CUANDO la pregunta la resuelva un skill del plugin oficial «Amazon
   Selling Partner» (diagnóstico de publicaciones, visibilidad del título,
   cierre de mes) ENTONCES el sistema DEBERÁ usar ese skill y quedarse con lo
   que el plugin no hace.

### Requisito 2 — Acceso a Amazon por el conector oficial

**Historia:** Como usuario, quiero que el acceso a Amazon pase por el
conector oficial que ya instalé, para no mantener credenciales ni un cliente
propio.

#### Criterios de aceptación

1. CUANDO el skill consulte o cambie algo en Amazon ENTONCES DEBERÁ usar las
   herramientas del conector «Amazon Selling Partner» (MCP), y no un cliente
   propio con credenciales.
2. SI el conector no está autorizado ENTONCES el sistema DEBERÁ decirle al
   usuario que lo autorice (Seller Central OAuth) y seguir solo con lo que no
   lo necesita (cálculos y navegador), sin inventar cifras.
3. CUANDO una herramienta del conector devuelva error o falte el permiso
   ENTONCES el sistema DEBERÁ decir qué no se pudo leer y qué camino alterno
   existe (p. ej. Seller Central en el navegador), en vez de reintentar.
4. CUANDO el conector proponga un cambio ENTONCES el sistema DEBERÁ usar su
   vista previa (`VALIDATION_PREVIEW`) y aplicarlo solo con el «sí» del
   usuario.

### Requisito 3 — Ventas y visitas

**Historia:** Como vendedor nuevo en Amazon, quiero ver pedidos, sesiones y
conversión por producto, para saber si el problema es que no me ven o que no
me compran.

#### Criterios de aceptación

1. CUANDO el usuario pida cómo van las ventas ENTONCES el sistema DEBERÁ dar,
   para un rango de fechas, pedidos, unidades, sesiones, vistas de página y
   conversión por ASIN y por día.
2. CUANDO el reporte de tráfico no traiga los últimos días ENTONCES el sistema
   DEBERÁ decir que Amazon lo entrega con ~2 días de atraso y no leerlo como
   cero visitas.
3. CUANDO haya sesiones pero 0 ventas ENTONCES el sistema DEBERÁ señalarlo
   como problema de conversión; CUANDO haya ~0 sesiones ENTONCES DEBERÁ
   señalarlo como problema de visibilidad.
4. CUANDO el sistema cite una cifra ENTONCES DEBERÁ marcarla como medido,
   correlación o suposición.

### Requisito 4 — Ganancia real por venta

**Historia:** Como usuario que viene de MercadoLibre, quiero ver cada venta
como en ML —precio, comisión, envío, retenciones, lo que me depositan y lo que
me queda—, para saber si Amazon me deja dinero.

#### Criterios de aceptación

1. CUANDO el usuario pregunte cuánto le queda por venta ENTONCES el sistema
   DEBERÁ armar una tabla por pedido con: pagó el comprador, retenciones de
   IVA e ISR, comisión de Amazon, tarifa de Easy Ship, depósito neto, costo de
   pieza y paquete, y ganancia antes de anuncios.
2. CUANDO haga falta el desglose de un pedido ENTONCES el sistema DEBERÁ
   leerlo en Seller Central → Pagos → Vista de transacciones y el detalle de
   cada «Pago del pedido» (el conector solo da el cierre del mes); y CUANDO el
   usuario pida el mes completo ENTONCES DEBERÁ usar el cierre de mes del
   conector.
3. CUANDO un pago esté «Diferido» ENTONCES el sistema DEBERÁ decir la fecha
   estimada de liberación.
4. CUANDO calcule el costo de la pieza ENTONCES DEBERÁ usar la fórmula vigente
   de `.catalogo3d_costos.json` (peso × precio por kg + paquete) y marcarlo
   como suposición si el peso no está medido.
5. CUANDO compare contra MercadoLibre ENTONCES DEBERÁ usar el retorno real de
   ML guardado en memoria, no el neto de la API de órdenes de ML.

### Requisito 5 — Precio y envío sin pérdidas

**Historia:** Como usuario, quiero saber antes de mover un precio cuánto me
quedaría y qué verá el comprador, para no regalar margen por un malentendido
de envío.

#### Criterios de aceptación

1. CUANDO el usuario proponga un precio ENTONCES el sistema DEBERÁ mostrar,
   antes de cambiar nada, lo que paga el comprador (precio + envío) y lo que le
   queda al vendedor, con la comisión actual y la que tendrá cuando termine la
   exención de vendedor nuevo.
2. CUANDO el precio quede debajo del umbral de envío gratis de Amazon ($299 al
   2026-11) ENTONCES el sistema DEBERÁ explicar que el comprador paga el envío
   y que eso no se quita con plantillas ni existe una casilla de envío gratis.
3. CUANDO el usuario pida «envío gratis» debajo del umbral ENTONCES el sistema
   DEBERÁ ofrecer las alternativas reales (subir a ≥ umbral, cupón que
   compense, FBA) con el retorno de cada una, y recomendar una.
4. CUANDO se vaya a cambiar un precio ENTONCES el sistema DEBERÁ guardar
   respaldo de `purchasable_offer` en `~/.catalogo3d/amazon/`, pedir el «sí»,
   aplicarlo y confirmar después que el cambio ya se ve en la oferta (puede
   tardar horas).
5. SI un número del umbral o de las tarifas cambió desde la última medición
   ENTONCES el sistema DEBERÁ medirlo de nuevo en vez de usar el guardado.

### Requisito 6 — Anuncios con reglas de corte

**Historia:** Como usuario que en ML vio que la publicidad se comía el margen,
quiero anunciar en Amazon con un tope claro por producto, para crecer sin
entrar con pérdidas.

#### Criterios de aceptación

1. CUANDO el usuario quiera anunciar un producto ENTONCES el sistema DEBERÁ
   proponer una campaña Sponsored Products automática por producto (o familia),
   con presupuesto diario, fechas, puja y estrategia, y crearla solo con el
   «sí».
2. CUANDO el usuario pregunte qué producto anunciar ENTONCES el sistema DEBERÁ
   elegir por ventas y costo de anuncio por venta medidos en MercadoLibre.
3. CUANDO se revise una campaña ENTONCES el sistema DEBERÁ calcular el costo
   de anuncio por venta de cada producto y aplicar las reglas de corte: menor
   a la mitad del margen → seguir y subir; entre la mitad y el margen → bajar
   puja; mayor al margen, o un gasto equivalente a ~2 márgenes sin venta →
   apagar.
4. CUANDO se juzgue una campaña ENTONCES el sistema DEBERÁ medir ganancia neta
   por día y unidades totales, no ACOS ni ventas atribuidas.
5. CUANDO la consola de anuncios no dibuje la tabla ENTONCES el sistema DEBERÁ
   pedir al usuario que muestre el panel del navegador, en vez de dar cifras
   incompletas.
6. MIENTRAS no exista acceso a la API de Amazon Ads el sistema DEBERÁ trabajar
   en la consola web con el navegador integrado.

### Requisito 7 — Pedidos y reseñas

**Historia:** Como vendedor sin reseñas, quiero no perder ningún pedido y
pedir reseña a cada comprador, porque las reseñas son lo que más vende en
Amazon.

#### Criterios de aceptación

1. CUANDO haya pedidos sin enviar ENTONCES el sistema DEBERÁ listarlos con su
   fecha límite de envío.
2. CUANDO un pedido esté entregado y sin reseña pedida ENTONCES el sistema
   DEBERÁ proponer «Solicitar una reseña» y mandarla solo con el «sí».
3. CUANDO el stock de una publicación quede por debajo de lo que puede
   venderse en el periodo ENTONCES el sistema DEBERÁ avisar antes de subir
   anuncios de ese producto.

### Requisito 8 — Memoria del canal y seguimiento

**Historia:** Como usuario, quiero que cada sesión sepa qué se decidió antes y
qué revisar después, para no repetir pruebas ni olvidar cortes.

#### Criterios de aceptación

1. CUANDO se tome una decisión (precio, campaña, regla) ENTONCES el sistema
   DEBERÁ registrarla con fecha en la memoria del canal, fuera del repo.
2. CUANDO se lance una campaña o una prueba ENTONCES el sistema DEBERÁ
   proponer una revisión con fecha y, si el usuario acepta, programarla con un
   prompt autosuficiente.
3. CUANDO el skill descubra que algo de Amazon funciona distinto a lo escrito
   en él ENTONCES el sistema DEBERÁ proponer corregir el skill en el repo, sin
   meter datos del negocio.

## Cómo se sabe que quedó bien

- Una sesión nueva, sin historial, responde «¿cuánto me quedó de la última
  venta en Amazon?» con la tabla del Requisito 4 sin escribir código nuevo
  ni preguntar cómo funciona el envío.
- `git grep` en el repo no encuentra números de pedido, ID de campaña,
  depósitos ni credenciales.
