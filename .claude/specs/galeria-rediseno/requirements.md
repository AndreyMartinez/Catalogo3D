# Requisitos — Rediseño de la galería y pestaña Finanzas

## Introducción

Hoy la galería (`catalog3d.py`) tiene ocho pestañas al mismo nivel (Mis
diseños, Pruebas de productos, Corporativo, Por cargar, Con información,
Descargas, Mi negocio, Crear). Se siente dispersa: tres de ellas son el mismo
catálogo visto con otro filtro, y no hay dónde poner los productos que ya no se
venden ni cómo cambiar un archivo de carpeta sin abrir el Finder.

Esta función hace cuatro cosas:

1. **Ordena la galería por el ciclo de vida del producto**: Cargados → En
   prueba → Empresarial → Desahuciados, con un diseño visual más limpio y
   agradable (colores de la marca Savia Raíz).
2. **Mover archivos entre carpetas** desde la propia tarjeta, solos o varios a
   la vez.
3. **Pestaña Finanzas**: registrar cada compra del negocio (filamento,
   compras en MercadoLibre, paquetería, herramientas…) y tenerla también en
   Google Sheets, como base para el análisis de costos e ingresos.
4. **Deuda**: saber qué compras quedaron pendientes de pago (tarjeta, meses),
   ir anotando los abonos y ver cuánto se debe y cómo cambia mes a mes. El
   historial de mayo a noviembre de 2026 vive en la hoja «anotación de gastos
   y base» (pestaña «Salvia gastos») y se trae una sola vez.

**Fuera de alcance** (va en otra tarea): el análisis a fondo de ganancias y
pérdidas mes a mes, el costo real por pieza calculado con las compras, la
importación automática de compras desde la API de MercadoLibre o Gmail, y las
columnas de ventas, cargos e impuestos por mes de «Salvia gastos» (se quedan
en la hoja; las usará el análisis mensual).

## Requisitos

### Requisito 1 — Navegación por ciclo de vida

**Historia:** Como dueño de Savia Raíz, quiero ver mis diseños agrupados según
en qué etapa están, para encontrar rápido lo que vendo, lo que estoy probando y
lo que ya dejé.

#### Criterios de aceptación

1. CUANDO se abra la galería ENTONCES el sistema DEBERÁ mostrar la navegación
   en tres grupos: **Catálogo** (Cargados, En prueba, Empresarial,
   Desahuciados), **Taller** (Crear, Descargas) y **Negocio** (Mi negocio,
   Finanzas).
2. CUANDO se elija **Cargados** ENTONCES el sistema DEBERÁ mostrar los `.3mf`
   de la raíz y de las subcarpetas que no sean de las otras etapas (por ejemplo
   `portacubiertos/`, `Porta controles/`): los productos en venta.
3. CUANDO se elija **En prueba** ENTONCES el sistema DEBERÁ mostrar la carpeta
   `Pruebas de productos/`.
4. CUANDO se elija **Empresarial** ENTONCES el sistema DEBERÁ mostrar la
   carpeta de regalos con marca de otras empresas (hoy `Corporativo/`).
5. CUANDO se elija **Desahuciados** ENTONCES el sistema DEBERÁ mostrar la
   carpeta `Desahuciados/`; SI no existe ENTONCES el sistema DEBERÁ mostrar la
   pestaña vacía con una frase que explique para qué sirve, y crear la carpeta
   la primera vez que se mueva algo ahí.
6. CUANDO se esté en Cargados ENTONCES el sistema DEBERÁ ofrecer un filtro
   «Todos · Faltan datos · Completos» que reemplaza a las pestañas «Por cargar»
   y «Con información».
7. Cada etapa DEBERÁ mostrar junto a su nombre cuántos diseños tiene.
8. SI el usuario recarga la página ENTONCES el sistema DEBERÁ abrir la última
   pestaña que tenía.
9. CUANDO se busque por nombre ENTONCES el sistema DEBERÁ buscar dentro de la
   etapa actual.

### Requisito 2 — Diseño visual más agradable

**Historia:** Como usuario que prefiere ver a leer, quiero una galería limpia y
con la identidad de Savia Raíz, para que trabajar en ella sea agradable y no
cansada.

#### Criterios de aceptación

1. El sistema DEBERÁ usar los colores y el logo de `marca/` (sello de Arepo) en
   la cabecera.
2. El sistema DEBERÁ mostrar la navegación en una barra lateral fija en
   pantallas anchas y en una barra superior desplazable en pantallas angostas.
3. Las tarjetas DEBERÁN mostrar primero la miniatura grande y el nombre; peso,
   costo, retorno y ganancia en una fila compacta; y las acciones (renombrar,
   mover, eliminar) en un menú de la tarjeta, no como botones sueltos.
4. CUANDO a un diseño le falte un dato para cerrar la cuenta ENTONCES la
   tarjeta DEBERÁ marcarlo con una etiqueta discreta, sin cambiar de pestaña.
5. Lo que ya hace la galería hoy (renombrar, eliminar, peso manual, costo en
   vivo, paquetería, Mi negocio, Crear, Descargas) DEBERÁ seguir funcionando
   igual.

### Requisito 3 — Mover archivos entre carpetas

**Historia:** Como dueño, quiero mover un diseño de una carpeta a otra con un
clic, para pasar un producto de prueba a cargado, o de cargado a desahuciado,
sin abrir el Finder.

#### Criterios de aceptación

1. CUANDO se elija «Mover a…» en una tarjeta ENTONCES el sistema DEBERÁ ofrecer
   como destino las cuatro etapas y las subcarpetas existentes de Cargados.
2. CUANDO se activen las casillas de selección ENTONCES el sistema DEBERÁ
   permitir elegir varias tarjetas y moverlas juntas al mismo destino.
3. CUANDO se mueva un `.3mf` ENTONCES el sistema DEBERÁ mover con él sus
   archivos hermanos del mismo nombre (respaldos `.bak`/`.vN.bak`, `.png`,
   `.stl`), para no perder el historial de versiones.
4. CUANDO se mueva un diseño ENTONCES el sistema DEBERÁ conservar su peso
   manual, sus datos de MercadoLibre y demás información guardada en la
   galería.
5. SI en el destino ya existe un archivo con el mismo nombre ENTONCES el
   sistema NO DEBERÁ sobrescribirlo y DEBERÁ avisar cuál choca.
6. SI la ruta de origen o destino sale de la carpeta de diseños ENTONCES el
   sistema DEBERÁ rechazar la operación.
7. CUANDO termine un movimiento ENTONCES el sistema DEBERÁ mostrar un aviso
   «Movido a Desahuciados · Deshacer» durante unos segundos, y Deshacer DEBERÁ
   regresar los archivos a donde estaban.
8. El sistema DEBERÁ permitir crear una subcarpeta nueva dentro de Cargados
   desde el mismo diálogo de mover.

### Requisito 4 — Registrar compras (Finanzas)

**Historia:** Como dueño, quiero apuntar cada compra del negocio en cuanto la
hago, para después saber cuánto gasto y en qué.

#### Criterios de aceptación

1. CUANDO se abra **Finanzas** ENTONCES el sistema DEBERÁ mostrar un formulario
   corto para registrar una compra con: fecha (hoy por defecto), proveedor
   (MercadoLibre, Amazon, tienda física, otro), categoría (filamento,
   paquetería, insumos —tierra, semillas, obsequios, papel, etiquetas—,
   equipo —impresoras y máquinas—, herramienta y refacciones, publicidad,
   servicios —luz, internet—, impuestos, otro),
   concepto, cantidad y unidad (kg, pieza, paquete), monto total en pesos,
   si tiene factura, y una nota opcional.
2. CUANDO la categoría sea filamento ENTONCES el sistema DEBERÁ mostrar el
   precio por kg que resulta de esa compra.
3. CUANDO se guarde una compra ENTONCES el sistema DEBERÁ agregarla a la lista
   del mes, ordenada por fecha, con el total del mes por categoría arriba.
4. El sistema DEBERÁ permitir editar y borrar una compra registrada.
5. SI falta la fecha, el concepto o el monto, o el monto no es un número mayor
   a cero, ENTONCES el sistema NO DEBERÁ guardarla y DEBERÁ señalar el campo.
6. El sistema DEBERÁ permitir adjuntar opcionalmente el comprobante (foto o
   PDF) de la compra.
7. Las compras y comprobantes DEBERÁN guardarse fuera del repo, en
   `~/.catalogo3d/finanzas/`, porque el repo es público.
8. El sistema DEBERÁ permitir moverse entre meses.

### Requisito 5 — Compras en Google Sheets

**Historia:** Como dueño, quiero ver mis compras en una hoja de Google Sheets,
para consultarlas desde cualquier lado, compartirlas con mi contador o
trabajarlas fuera de la galería.

#### Criterios de aceptación

1. CUANDO se registre, edite o borre una compra ENTONCES el sistema DEBERÁ
   reflejarlo en una hoja de Google Sheets —una nueva o una que el usuario ya
   tenga, como «anotación de gastos y base»—, con una pestaña por año y una
   fila por compra, sin instalar nada (solo Python estándar).
2. La hoja DEBERÁ incluir una pestaña «Resumen» con el total por mes y
   categoría.
3. La conexión con Google DEBERÁ configurarse una sola vez desde Finanzas, con
   instrucciones paso a paso en pantalla, y su llave DEBERÁ guardarse en
   `~/.catalogo3d/` (permisos 600), nunca en el repo.
4. SI no hay internet o Google no responde ENTONCES el sistema DEBERÁ guardar la
   compra de todos modos, marcarla «sin sincronizar» y mandarla en el siguiente
   intento (botón «Sincronizar» y al abrir la pestaña).
5. MIENTRAS la conexión no esté configurada el sistema DEBERÁ funcionar igual
   con el registro local y mostrar un aviso para conectarla.
6. CUANDO se use «Traer de la hoja» ENTONCES el sistema DEBERÁ agregar al
   registro las filas que se hayan capturado directo en Sheets, saltarse las
   que ya existen y decir cuántas entraron y cuántas se saltaron.
7. La fuente de verdad DEBERÁ ser el registro de la galería; el sistema DEBERÁ
   permitir además descargar las compras como `.csv`.

### Requisito 6 — Lista para el análisis de costos

**Historia:** Como dueño, quiero que lo que registre hoy sirva mañana para ver
ganancias y pérdidas mes a mes, para no tener que capturarlo dos veces.

#### Criterios de aceptación

1. Cada compra DEBERÁ guardarse con un identificador único, fecha, categoría y
   monto en un formato que la pestaña Mi negocio pueda leer después.
2. CUANDO haya compras en un mes ENTONCES Mi negocio DEBERÁ poder mostrarlas
   como «Compras registradas» del mes, sin mezclarlas todavía con el cálculo de
   utilidad (eso es la siguiente tarea).
3. CUANDO haya deuda pendiente ENTONCES Mi negocio DEBERÁ poder mostrar el
   saldo total en la misma línea, también sin tocar la utilidad.

### Requisito 7 — Deuda: compras pendientes y abonos del día

**Historia:** Como dueño, cada día que recibo dinero (por ejemplo $300) lo
abono a la compra pendiente que estoy terminando de pagar, y lo que sobra se
va a la siguiente para empezar a pagarla. Quiero anotar solo «hoy abono
$300» y que la galería lo reparta, para no sumar a mano como hoy en la hoja
(`=633+555+1411…`) y saber siempre cuánto debo.

#### Criterios de aceptación

1. CUANDO se registre una compra ENTONCES el formulario DEBERÁ preguntar si
   quedó **pagada** (por defecto) o **pendiente**; SI es pendiente ENTONCES
   DEBERÁ permitir indicar, opcional, a cuántos meses va.
2. Las compras pendientes DEBERÁN formar una **fila de pago**: primero la que
   ya tiene abonos (la que se está terminando), luego las demás de la más
   vieja a la más nueva. El sistema DEBERÁ permitir cambiar ese orden
   («pagar esta primero»).
3. CUANDO se registre un **abono del día** —fecha (hoy por defecto), monto y
   nota opcional («depósito ML»)— ENTONCES el sistema DEBERÁ aplicarlo a la
   primera compra de la fila hasta terminarla, pasar el resto a la siguiente,
   y así hasta acabarse el dinero.
4. ANTES de guardar el abono el sistema DEBERÁ mostrar cómo se va a repartir
   («$200 terminan Filamento 29 nov · $100 empiezan Cajas 1 nov»).
5. SI el abono es mayor que toda la deuda ENTONCES el sistema DEBERÁ aplicar
   lo que se debe y decir cuánto sobró, sin guardarlo como abono.
6. CUANDO una compra quede cubierta ENTONCES DEBERÁ pasar sola a pagada, con
   la fecha del abono que la terminó.
7. El sistema DEBERÁ permitir borrar un abono del día equivocado; eso DEBERÁ
   quitar todas sus partes y regresar a pendiente lo que había terminado.
8. El sistema DEBERÁ permitir también abonar directo a una compra en
   particular, fuera de la fila (por ejemplo la mensualidad de una impresora).
9. SI una compra va a meses ENTONCES el sistema NO DEBERÁ meterla en la fila
   del abono del día; DEBERÁ mostrar su mensualidad (monto ÷ meses), cuántas
   van según sus abonos y cuántas faltan.
10. CUANDO se abra Finanzas ENTONCES el sistema DEBERÁ mostrar una tarjeta
    **Deuda** con el saldo pendiente total, la compra que se está terminando
    y cuánto le falta, y una gráfica por mes de cuánto entró a la deuda,
    cuánto se abonó y con cuánto cerró el mes.
11. El gasto del mes DEBERÁ contar cada compra completa en su fecha, pagada o
    no; los abonos NO DEBERÁN sumarse otra vez como gasto.
12. CUANDO se sincronice con Google Sheets ENTONCES cada fila de compra DEBERÁ
    llevar estado, abonado y saldo, y la hoja DEBERÁ tener una pestaña
    **Deuda** con la fila de pago, la lista de abonos del día (con cómo se
    repartió cada uno) y el saldo al cierre de cada mes.
13. CUANDO se use «Traer de la hoja» ENTONCES una fila capturada en Sheets con
    estado pendiente DEBERÁ entrar como pendiente, con su abonado como un
    abono en la fecha de la compra.

### Requisito 8 — Usar la hoja que ya existe y traer su historial

**Historia:** Como dueño, quiero conectar la galería a la hoja donde ya anoto
mis gastos («anotación de gastos y base») y traer lo que ya capturé, para no
tener dos archivos ni capturar dos veces.

#### Criterios de aceptación

1. CUANDO la galería escriba en una hoja ENTONCES el sistema NO DEBERÁ borrar,
   vaciar ni cambiar ninguna pestaña que no haya creado (hoy «Costos»,
   «Cotizaciones» y «Salvia gastos»); solo DEBERÁ agregar y reescribir las
   suyas.
2. SI ya existe en la hoja una pestaña con un nombre que la galería usaría y no
   la creó la galería ENTONCES el sistema NO DEBERÁ tocarla y DEBERÁ usar
   otro nombre o avisar.
3. CUANDO el usuario pida «Traer historial» ENTONCES el sistema DEBERÁ leer los
   bloques por mes de «Salvia gastos» (Compra, Precio, Fecha, Pendiente de
   pago, Abono de dinero) y saltarse las filas vacías y las de subtotal.
4. SI una compra del historial no tiene fecha ENTONCES el sistema DEBERÁ usar
   el primer día del mes de su bloque y marcarlo en la nota; el mes se toma de
   las fechas del bloque, no del título (hay un segundo «Junio» que es julio).
5. ANTES de guardar nada el sistema DEBERÁ mostrar una vista previa: cuántas
   compras, total por mes, deuda resultante y la categoría propuesta para cada
   concepto (filamento, cajas, impresora…), con la opción de cambiarla; nada
   se guarda hasta confirmar.
6. CUANDO se importe ENTONCES las compras en «Sí» DEBERÁN entrar como
   pendientes con su abono (si tienen) y las demás como pagadas, y la deuda
   resultante DEBERÁ cuadrar con «Total Deuda General» de la hoja o decir la
   diferencia y por qué.
7. SI se trae el historial otra vez ENTONCES el sistema NO DEBERÁ duplicar
   compras (misma fecha, concepto y monto).
8. Después de importar, «Salvia gastos» DEBERÁ quedar intacta como
   referencia; las compras nuevas se capturan en la galería.
