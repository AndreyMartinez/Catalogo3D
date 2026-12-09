# Requisitos — La semana en Mi negocio y facturas por mes

## Introducción

Hoy, para saber cómo fue la semana, hay que pedir el reporte del domingo en el
chat. Las ventas, la publicidad y las opiniones viven en MercadoLibre, y nada de
eso queda en la galería ni en la hoja de Google. Las facturas de compras andan
sueltas: en Gmail, en MercadoLibre y en carpetas a mano. Cada mes hay que
juntarlas para el contador.

Esta función resuelve dos cosas:

1. **La semana:** cada domingo la galería trae de MercadoLibre lo que se
   vendió, lo que se gastó en publicidad y los comentarios de la semana. Lo
   enseña en **Mi negocio** y lo escribe en la hoja de Google.
2. **Facturas por mes:** en **Finanzas** se suben las facturas, quedan
   separadas por mes y se arma el paquete del mes para el contador.

Queda fuera:

- la utilidad del mes (compras contra ventas), que es la tarea 12 de
  `galeria-rediseno`;
- facturar ventas en el SAT;
- Amazon y Shopify; por ahora solo MercadoLibre, porque ahí está casi toda la
  venta;
- cambiar campañas o precios; esto solo lee.

## Requisitos

### Requisito 1 — La semana en Mi negocio

**Historia:** Como dueño, quiero abrir Mi negocio y ver cómo fue la semana, para
decidir el lunes qué imprimir y dónde mover la publicidad.

#### Criterios de aceptación

1. CUANDO se abra **Mi negocio** ENTONCES el sistema DEBERÁ mostrar la última
   semana cerrada (lunes a domingo, hora de México) arriba de todo. Primero las
   cifras grandes: unidades vendidas, facturado, gasto en publicidad y
   opiniones nuevas. Cada una DEBERÁ decir cuánto subió o bajó contra la semana
   anterior.
2. El sistema DEBERÁ mostrar las ventas de la semana por producto: unidades,
   facturado y si salió de Full o de depósito. La lista DEBERÁ ir ordenada de
   más a menos vendido.
3. El sistema DEBERÁ mostrar el gasto en publicidad de la semana por campaña.
   Por cada campaña DEBERÁ mostrar las ventas que trajo el anuncio, el ROAS y
   cuánto costó de publicidad cada venta.
4. El sistema DEBERÁ mostrar las opiniones nuevas de la semana con sus
   estrellas, el texto y el producto. Las de 3 estrellas o menos DEBERÁN ir
   primero y marcadas.
5. CUANDO el catálogo tenga el retorno por venta de un producto ENTONCES el
   sistema DEBERÁ mostrar «lo que quedó» de la semana: el retorno menos la
   publicidad. DEBERÁ decir que es una estimación y de dónde sale cada número.
6. El sistema DEBERÁ permitir ir a semanas anteriores ya guardadas.
7. MIENTRAS la semana en curso no termine, el sistema DEBERÁ marcarla como
   «en curso» si se consulta, y no DEBERÁ compararla como si estuviera
   completa.

### Requisito 2 — Sincronizar cada domingo

**Historia:** Como dueño, quiero que la semana se traiga sola el domingo, para
no tener que acordarme de pedirla.

#### Criterios de aceptación

1. CUANDO sea domingo después de las 20:00 y la galería esté abierta
   ENTONCES el sistema DEBERÁ traer de MercadoLibre las ventas, la publicidad
   y las opiniones de la semana, y guardarlas.
2. SI la galería no estuvo abierta el domingo ENTONCES el sistema DEBERÁ traer
   la semana que falta la próxima vez que se abra. DEBERÁ hacerlo con cada
   semana que falte, hasta 8 hacia atrás.
3. El sistema DEBERÁ tener un botón «Traer la semana» para hacerlo a mano en
   cualquier momento.
4. CUANDO se traiga una semana que ya estaba guardada ENTONCES el sistema
   DEBERÁ reemplazarla y no duplicarla.
5. SI no hay internet o el acceso a MercadoLibre venció ENTONCES el sistema
   DEBERÁ decirlo en palabras simples y qué hacer. DEBERÁ seguir mostrando lo
   último guardado con su fecha.
6. Las semanas DEBERÁN guardarse fuera del repo, en `~/.catalogo3d/`, porque
   el repo es público. Las credenciales de MercadoLibre DEBERÁN seguir donde
   ya están, y nunca DEBERÁN aparecer en la página ni en la hoja.
7. MIENTRAS se trae la semana, la galería DEBERÁ seguir usable y DEBERÁ
   enseñar que está trabajando.

### Requisito 3 — La semana en la hoja de Google

**Historia:** Como dueño, quiero ver las semanas también en mi hoja de Google,
para tenerlas a la mano desde el celular y junto a mis compras.

#### Criterios de aceptación

1. CUANDO se guarde una semana y haya hoja conectada ENTONCES el sistema DEBERÁ
   escribirla en una pestaña propia **«Semanas»**. Va una fila por semana, la
   más nueva arriba, con estas columnas: semana, del, al, unidades, facturado,
   publicidad, ROAS, lo que quedó (estimado), opiniones nuevas y promedio de
   estrellas.
2. El sistema DEBERÁ escribir también la pestaña **«Ventas por semana»**, con
   una fila por producto y semana, y la pestaña **«Opiniones»**, con una fila
   por opinión: fecha, producto, estrellas y texto.
3. CUANDO se escriba una semana que ya está en la hoja ENTONCES el sistema
   DEBERÁ reemplazar sus filas, no agregarlas otra vez.
4. Las reglas de la hoja DEBERÁN ser las mismas que ya tiene Finanzas:
   - no tocar pestañas que no creó la galería;
   - usar otro nombre si «Semanas» ya existe y no es suya;
   - si el script de la hoja es viejo, pedir que se actualice.
5. SI no hay hoja conectada o falla ENTONCES la semana DEBERÁ verse igual en la
   galería, y el sistema DEBERÁ avisar que falta subirla. DEBERÁ subirla en la
   siguiente sincronización.

### Requisito 4 — Subir facturas y separarlas por mes

**Historia:** Como dueño, quiero subir mis facturas y que queden separadas por
mes, para no buscarlas cuando me las pide el contador.

#### Criterios de aceptación

1. CUANDO se abra **Finanzas** ENTONCES el sistema DEBERÁ mostrar la sección
   **Facturas** del mes que se está viendo. DEBERÁ decir cuántas hay y cuánto
   suman.
2. El sistema DEBERÁ permitir subir varias facturas a la vez, arrastrándolas o
   eligiéndolas. Se aceptan PDF, XML, JPG y PNG, de hasta 10 MB cada una.
3. CUANDO se suba un XML de CFDI ENTONCES el sistema DEBERÁ leer de él estos
   datos: fecha, emisor, RFC, total, IVA y folio fiscal (UUID). El mes DEBERÁ
   salir de la fecha de la factura, no del día en que se subió.
4. CUANDO se suban el PDF y el XML de la misma factura ENTONCES el sistema
   DEBERÁ juntarlos como una sola factura.
5. SI el archivo no trae datos que se puedan leer (PDF o foto sola) ENTONCES
   el sistema DEBERÁ pedir fecha, emisor y total en un formulario corto. El mes
   que se está viendo DEBERÁ venir propuesto.
6. SI se sube una factura con un folio fiscal que ya está ENTONCES el sistema
   NO DEBERÁ duplicarla y DEBERÁ decirlo.
7. El sistema DEBERÁ permitir ligar una factura a una compra registrada.
   CUANDO una compra diga «tiene factura» y no tenga archivo ENTONCES DEBERÁ
   aparecer en una lista de «faltan». Los comprobantes que ya se subieron con
   una compra DEBERÁN contar como factura del mes, sin subirlos otra vez.
8. El sistema DEBERÁ permitir cambiar una factura de mes, borrarla y abrirla.
9. Las facturas DEBERÁN guardarse fuera del repo, en una carpeta por mes
   (`AAAA-MM`). Además DEBERÁN copiarse a `~/Desktop/SAVIA RAIZ/Facturas/AAAA-MM
   Mes/`, que es la carpeta que ya se usa para el contador.

### Requisito 5 — Facturas de compras en MercadoLibre

**Historia:** Como dueño, quiero que las facturas de lo que compro en
MercadoLibre lleguen solas, para no bajarlas una por una.

#### Criterios de aceptación

1. CUANDO se pida «Traer de MercadoLibre» en un mes ENTONCES el sistema DEBERÁ
   bajar las facturas de las compras de ese mes en las que el usuario fue
   comprador, y agregarlas a Facturas.
2. SI una compra de MercadoLibre no tiene factura ENTONCES el sistema DEBERÁ
   listarla como «sin factura del vendedor», para pedirla.
3. El sistema NO DEBERÁ agregar las facturas que no son para el usuario (las
   del vendedor a MercadoLibre que vienen en el mismo paquete).
4. Traerlas otra vez NO DEBERÁ duplicar nada.

### Requisito 6 — El paquete para el contador

**Historia:** Como dueño, quiero mandarle al contador el mes completo con un
clic, para que no me falte nada.

#### Criterios de aceptación

1. CUANDO se pida «Paquete del mes» ENTONCES el sistema DEBERÁ armar un ZIP
   con todas las facturas del mes y una hoja resumen. El resumen lleva una fila
   por factura: fecha, emisor, RFC, total, IVA, folio fiscal, compra ligada y
   nombre del archivo.
2. ANTES de armarlo, el sistema DEBERÁ avisar qué falta: compras con «tiene
   factura» sin archivo y compras de MercadoLibre sin factura. DEBERÁ dejar
   armarlo de todos modos.
3. CUANDO haya hoja conectada ENTONCES el sistema DEBERÁ escribir la pestaña
   **«Facturas»** con una fila por factura y su mes. El archivo no va a la
   hoja; solo sus datos.
4. El paquete NO DEBERÁ enviarse solo a nadie. Se descarga, y el usuario decide
   cómo mandarlo.
