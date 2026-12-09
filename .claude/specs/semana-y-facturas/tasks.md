# Plan de implementación — La semana en Mi negocio y facturas por mes

El orden va **de adentro hacia afuera**, como en `galeria-rediseno`.

1. Primero se confirma, con una llamada real de solo lectura, qué devuelve
   MercadoLibre (tarea 1). Así no se escribe código sobre nombres de campos
   supuestos.
2. Después va la cuenta pura de la semana, con pruebas (2). Luego se traen
   los datos (3), después el servidor con el reloj (4) y al final la pantalla
   (5).
3. Las facturas siguen el mismo camino: el archivo por mes (6), el paquete
   (7), MercadoLibre (8) y la pantalla (9).
4. La hoja de Google va al final (10), porque es lo único que pide que el
   usuario pegue el script, y así lo pega una sola vez (v4).

Pruebas:

- `python3 pruebas_galeria.py`: unittest, `HOME` temporal y datos
  inventados; nunca toca `~/.catalogo3d` real.
- `node pruebas_script_hoja.js finanzas_sheets.gs`.

Este trabajo sale en el mismo PR que `galeria-rediseno`, porque comparten
`finanzas.py`, la hoja y la página.

- [x] 1. Confirmar las respuestas reales de MercadoLibre (solo lectura)
  - Script desechable en el scratchpad, no en el repo, que pide una vez:
    - `product_ads/campaigns/search` con métricas de una semana;
    - `/reviews/item/{id}` de una publicación con opiniones;
    - `/orders/search?buyer=…` y `/packs/{id}/fiscal_documents` de una compra.
  - Se anotan en `design.md` **solo los nombres de campos y la forma**, sin
    cifras ni datos del negocio.
  - _Requisitos: 1.3, 1.4, 5.1, 5.3_

- [x] 2. La cuenta de la semana, pura
  - [x] 2.1 Fechas y qué toca traer
    - `semana_ml.py` (nuevo): `lunes_de`, `clave`, `semanas_que_faltan`.
    - Pruebas:
      - domingo 19:59 no trae nada; a las 20:00 trae la semana como
        preliminar;
      - el lunes la cierra;
      - un hueco de 3 semanas trae 3; nunca pasa de 8;
      - el cambio de año (semana 53 y W01).
    - _Requisitos: 1.1, 1.7, 2.1, 2.2_
  - [x] 2.2 Armar la semana
    - `armar_semana(crudo, catalogo, lunes, estado)`, con:
      - totales, ventas por producto, Full o depósito;
      - publicidad por campaña con IVA y la fila de borradas;
      - opiniones sin repetir, las de ≤3★ primero;
      - «lo que quedó» y lo que no tiene retorno cargado;
      - el cambio contra la semana anterior.
    - Pruebas con datos inventados: una orden con dos publicaciones, una
      venta del domingo a las 23:30, la misma opinión en dos variantes, un
      gasto sin campaña.
    - _Requisitos: 1.1–1.5, 1.7_

- [x] 3. Traer la semana de MercadoLibre y guardarla
  - `semana_ml.py`: `traer_crudo`, `traer`, `leer`, `listar`, `estado`.
    Lleva candado, guarda en `~/.catalogo3d/semanas/` (700/600) e importa
    `ml_api` del skill. Si no lo encuentra, regresa un mensaje claro.
  - Pruebas con una API falsa (diccionario ruta → respuesta):
    - guardar dos veces reemplaza;
    - sin token o sin red da un mensaje en palabras simples y deja lo último
      guardado;
    - si falla solo la publicidad, la semana se guarda preliminar con aviso;
    - si ya hay una corrida, no arranca otra.
  - _Requisitos: 2.3–2.7, 1.6_

- [x] 4. Servidor: rutas de la semana y reloj del domingo
  - `catalog3d.py`:
    - GET `/api/semana` y `/api/semana/estado`, POST `/api/semana/traer`
      (en la lista blanca), con un hilo para traer;
    - reloj con `threading.Timer` cada 15 min y una vez a los 10 s de
      arrancar;
    - si no existe `semana_ml.py` o `ml_api`, la galería sigue igual.
  - Prueba: el reloj llama `semanas_que_faltan` con la hora inyectada y
    trae lo que toca (con `traer` falso). Las rutas responden con un `HOME`
    temporal.
  - _Requisitos: 2.1–2.3, 2.7_

- [x] 5. Página: «La semana» en Mi negocio
  - `catalog3d.py` (HTML, CSS, JS, sin diagonales invertidas):
    - cabecera con ‹ › y pastilla «preliminar» o «en curso»;
    - botón «Traer la semana» con spinner, que pregunta el estado cada 2 s;
    - 4 cifras con su cambio (en publicidad, subir es rojo) y «lo que
      quedó (estimado)» con su pista;
    - tablas de ventas y de publicidad, y las tarjetas de opiniones;
    - una línea de error con la fecha de lo guardado.
  - Verificación:
    - `node --check` del script;
    - en el navegador, con una semana inventada en el `HOME` de prueba:
      escritorio, 375 px y consola sin errores;
    - la galería sin semanas guardadas dice qué hacer.
  - _Requisitos: 1.1–1.7, 2.3, 2.5, 2.7_

- [x] 6. Facturas: archivo por mes
  - [x] 6.1 Leer CFDI
    - `facturas.py` (nuevo): `leer_cfdi`, sin namespace fijo, que rechaza
      DOCTYPE y ENTITY.
    - Pruebas con un CFDI 3.3 y un 4.0 inventados (`XAXX010101000`), un XML
      roto y uno con `<!ENTITY`.
    - _Requisitos: 4.3_
  - [x] 6.2 Subir, juntar, editar y borrar
    - Funciones:
      - `subir`, que toma el mes de la fecha, no duplica por UUID y regresa
        `pide_datos` para PDF o foto;
      - `juntar` por nombre, y «Agregar PDF»;
      - `editar` (mes, compra ligada), `borrar`, `ruta`;
      - el RFC del negocio en `finanzas/config.json` (600), y la marca
        `a_tu_nombre`;
      - `copiar_a_savia`, que no pisa archivos y se salta si no hay carpeta.
    - Pruebas:
      - tipos y tamaño, nombres con `../`, el mes al editar;
      - el XML y el PDF juntos;
      - el UUID repetido;
      - copiar a una carpeta SAVIA RAIZ temporal.
    - _Requisitos: 4.2–4.6, 4.8, 4.9_
  - [x] 6.3 El mes completo
    - `del_mes(mes)`: las facturas subidas más las compras con comprobante,
      y la lista de faltan.
    - Pruebas con compras inventadas en `finanzas.py`.
    - _Requisitos: 4.1, 4.7_

- [x] 7. Paquete para el contador
  - `facturas.paquete(mes)`: un ZIP en memoria con los archivos (nombres sin
    repetir) y `resumen.csv` con BOM. Lo que falta va en la respuesta, para
    avisar antes.
  - Pruebas: abrir el ZIP y revisar que estén los archivos y las columnas del
    resumen, y la lista de faltan.
  - _Requisitos: 6.1, 6.2, 6.4_

- [x] 8. Facturas de compras en MercadoLibre
  - `facturas.traer_ml(mes)`: compras como comprador y sus
    `fiscal_documents`. Se quedan solo las del RFC receptor del negocio; un
    404 queda «sin factura del vendedor»; traerlas otra vez no duplica.
  - Pruebas con una API falsa: una compra con factura propia más una
    vendedor→MercadoLibre, una sin factura, y una segunda corrida.
  - _Requisitos: 5.1–5.4_

- [x] 9. Servidor y página: Facturas en Finanzas
  - `catalog3d.py`:
    - rutas `/api/facturas*`, las POST en la lista blanca, y la descarga
      del ZIP;
    - la sección «Facturas de {mes}»:
      - zona para soltar varios archivos;
      - lista con abrir, compra ligada y menú;
      - bloque «Faltan»;
      - diálogo de datos cuando el archivo no trae;
      - diálogo del RFC;
      - aviso antes del paquete.
  - Verificación:
    - las pruebas de las rutas;
    - en el navegador con `HOME` de prueba: soltar 3 archivos (XML, su PDF y
      una foto), ligar una a una compra y bajar el paquete; escritorio,
      375 px y consola limpia.
  - _Requisitos: 4.1, 4.2, 4.5, 4.7, 4.8, 5.1, 5.2, 6.1, 6.2_

- [x] 10. La hoja de Google v4
  - `finanzas_sheets.gs`: acciones `semanas` y `facturas`, que reemplazan
    filas por semana o mes y usan pestañas propias. `VERSION = 4`.
  - `finanzas.py`: `VERSION_SCRIPT = 4` y `subir_semanas(...)`.
    `facturas.py` sube su mes, y lo pendiente (`en_hoja: false`) se reintenta
    en la siguiente corrida.
  - Pruebas:
    - `HojaFalsa` con las acciones nuevas: sin duplicar, y con v3 da «script
      viejo»;
    - en node: escribir las 4 pestañas, reescribir sin duplicar, no tocar una
      «Semanas» ajena, `doGet` dice «versión 4».
  - _Requisitos: 3.1–3.5, 6.3_

- [ ] 11. De punta a punta, con el usuario
  - El usuario pega el script v4. Juntos se hacen tres pruebas:
    - la fila escrita en la hoja (tarea 11 de `galeria-rediseno`);
    - «Traer la semana» real, de solo lectura;
    - una factura real subida y el paquete del mes.
  - Se revisa que las pestañas ajenas sigan iguales.
  - Se actualizan el docstring de `catalog3d.py` y `CLAUDE.md` (sección
    Código), sin cifras.
  - _Requisitos: todos_

## Notas de la implementación (2026-12-06)

- El botón «Traer la semana» primero trae las semanas cerradas que falten y
  después la de hoy (`semana_ml.traer_a_mano`). El reloj solo trae lo que
  falta.
- «Lo que quedó» solo se estima si TODAS las piezas vendidas tienen su diseño
  ligado con retorno (si no, restar toda la publicidad a unas cuantas daba una
  pérdida falsa; se vio con datos reales). Depende de
  que el diseño tenga ligada su publicación en
  `.catalogo3d_mercadolibre.json` (campo `link` con el `MLM…`). Hoy solo 2
  diseños la tienen, así que casi siempre va a decir que no lo puede
  estimar. Ligarlos es una tarea aparte.
- Verificado con la hoja falsa y una API de MercadoLibre falsa (los mismos
  datos inventados de las pruebas), en escritorio y a 375 px, sin errores
  de consola. Pruebas: 143 OK; node: «todo bien».

## Prueba con la hoja real (2026-12-08)

- La hoja contestaba con el script v2; el usuario pegó y publicó la v4 como
  «Nueva versión» (misma URL) y `leer` ya devuelve `version: 4`.
- Un abono desde Finanzas se guardó en la hoja sin aviso de script viejo
  (lo confirmó el usuario).
- «Traer la semana» real: las 9 semanas guardadas subieron a la hoja
  (`pendientes_hoja` de 9 a 0) y se trajo la semana en curso.
- Queda para la siguiente vuelta: una factura real con su paquete del mes,
  la fila escrita a mano con «Traer de la hoja» y revisar a ojo que las
  pestañas ajenas sigan iguales. Por eso la tarea 11 sigue abierta.
