# Plan de implementación — Rediseño de la galería y pestaña Finanzas

El orden va **de adentro hacia afuera**. Primero el servidor sabe de etapas y
mueve archivos, con pruebas, sin que cambie nada en pantalla (tarea 1).
Después la página usa eso con el diseño de hoy (tarea 2). El cambio visual
llega cuando lo funcional ya está probado (tarea 3), así un error de mover no
se confunde con uno de estilos. Finanzas va aparte y en el mismo orden: primero
el registro local (4), luego la pestaña (5) y al final Google Sheets (6). Sheets
es lo único que depende de algo externo, y la galería funciona completa sin él.

La deuda (Req. 7) y el historial (Req. 8) llegaron después de la tarea 6 y
siguen el mismo orden: primero `finanzas.py` con pruebas (7), luego la
pantalla (8), luego el script de la hoja (9) y el historial (10). La prueba
con la hoja real se movió a la 11, porque el script cambia en la 9 y hay que
pegarlo una sola vez.

Mockups aprobados: https://claude.ai/artifact/D41wU47nUZroQ2tZw8XQJq

Pruebas: `python3 pruebas_galeria.py` (nuevo, unittest, solo stdlib, carpetas
temporales y `HOME` temporal; nunca toca `~/Desktop/own design 3d` ni
`~/.catalogo3d` reales).

- [x] 1. Servidor: etapas y un solo «mover»
  - [x] 1.1 Etapas y destinos
    - `catalog3d.py`: `ETAPAS`, `etapa_de(subcarpeta)`, `destinos(carpeta)`;
      `escanear` agrega `d["etapa"]`.
    - `pruebas_galeria.py` (nuevo): raíz, `portacubiertos`,
      `Pruebas de productos`, `Corporativo/Stratboost`, `Desahuciados`,
      `_originales` no sale en destinos.
    - _Requisitos: 1.2, 1.3, 1.4, 1.5, 3.1_
  - [x] 1.2 Mover, deshacer y datos que siguen al diseño
    - `mover_diseno` (generaliza `mover_a_pruebas`, que queda como envoltura),
      `mover_lote`, `deshacer_movidos`, `crear_subcarpeta`.
    - `migrar_datos` = `migrar_ml` + `archivo` de las ventas en
      `.catalogo3d_negocio.json`; rename y eliminar pasan a usarla.
    - Pruebas: hermanos `.bak`/`.vN.bak`/`.png`/`.stl`; choque no mueve nada;
      ruta fuera de la carpeta; `Desahuciados/` se crea; deshacer con y sin
      choque; llave de ML y venta migradas; nombres de subcarpeta inválidos.
    - _Requisitos: 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 1.5_
  - [x] 1.3 Rutas HTTP
    - `/api/mover_a`, `/api/deshacer_mover`, `/api/carpeta_nueva`;
      `/api/designs` agrega `destinos` y `etapas`; `GET /marca/logo`.
      `/api/mover_pruebas` se quita al final de la tarea 2.
    - Prueba: levantar `Handler` en un puerto libre dentro de la prueba y
      hacer un mover y un deshacer por HTTP.
    - _Requisitos: 3.1, 3.2, 3.7, 3.8, 2.1_

- [x] 2. Página: etapas y mover, todavía con el diseño de hoy
  - [x] 2.1 Vistas por etapa
    - JS de `pagina_html`: claves `cargados`/`prueba`/`empresarial`/
      `desahuciados`; `etapa(d)` sale del servidor; filtro «Todos · Faltan
      datos · Completos» reemplaza «Por cargar» y «Con información»; búsqueda
      dentro de la etapa; conteo por etapa; última vista y filtro en
      `localStorage`.
    - A mano: los conteos cuadran (39/31/2/0 hoy) y recargar abre la misma
      vista.
    - _Requisitos: 1.1–1.9_
  - [x] 2.2 Diálogo «Mover a…», selección y Deshacer
    - Modal con destinos por etapa (la actual deshabilitada) y «+ Nueva
      subcarpeta»; barra de selección con «Mover a…» en todas las etapas;
      toast de 8 s con Deshacer; se quita el botón «A pruebas» y
      `/api/mover_pruebas`.
    - A mano: mover uno y dos diseños a Desahuciados, deshacer y comprobar en
      el Finder que los `.bak` viajaron.
    - _Requisitos: 3.1, 3.2, 3.5, 3.7, 3.8_

- [x] 3. Diseño visual nuevo
  - [x] 3.1 Estructura y paleta
    - Barra lateral (sello, tres grupos, conteos y ajustes de costo abajo),
      paleta Savia Raíz y tipografía (Fraunces/Manrope con respaldo del
      sistema si no hay internet); Crear, Descargas y Mi negocio dentro del
      nuevo marco sin cambiar su interior.
    - _Requisitos: 1.1, 1.7, 2.1, 2.2, 2.5_
  - [x] 3.2 Tarjeta nueva
    - Miniatura con casilla y menú `⋯` (Abrir, Renombrar, Mover a…, vínculo
      ML, Ver en ML, Eliminar); nombre, carpeta y fila peso · costo · recibes
      · ganas; etiqueta «Faltan datos»; el panel de costos de hoy se abre al
      tocar la fila; insignia «ML $precio».
    - A mano: renombrar, eliminar, peso manual, vínculo ML y paquetería
      funcionan igual que antes.
    - _Requisitos: 2.3, 2.4, 2.5_
  - [x] 3.3 Pantallas angostas
    - < 860 px: tira de etapas arriba, ⚙ para los ajustes, dos columnas.
    - A mano: ventana a 375 px.
    - _Requisitos: 2.2_

- [x] 4. `finanzas.py`: registro local
  - [x] 4.1 Registro de compras
    - `finanzas.py` (nuevo, raíz): rutas en `~/.catalogo3d/finanzas/` (700/600),
      `cargar`, `validar`, `guardar_compra` (alta/edición por id),
      `borrar_compra`, escritura atómica con candado.
    - Pruebas: campos faltantes, monto ≤ 0 o texto, edición conserva id y
      `creada`, permisos 600, `HOME` temporal.
    - _Requisitos: 4.1, 4.4, 4.5, 4.7, 6.1_
  - [x] 4.2 Comprobantes, resumen y CSV
    - `guardar_comprobante` (pdf/jpg/png/heic ≤ 10 MB), `resumen_mes`,
      `a_csv` con BOM; borrar compra borra su comprobante.
    - Pruebas: tipo y tamaño rechazados, totales por categoría, CSV legible.
    - _Requisitos: 4.3, 4.6, 5.7_
  - [x] 4.3 Rutas HTTP de finanzas
    - `catalog3d.py` importa `finanzas` (si falta, aviso);
      `/api/finanzas`, `/guardar`, `/borrar`, `/comprobante` (POST y GET),
      `/csv`.
    - Prueba: alta, edición y borrado por HTTP.
    - _Requisitos: 4.1–4.8_

- [x] 5. Pestaña Finanzas
  - Encabezado con mes (‹ ›), total, filamento comprado y $/kg promedio,
    barras por categoría; formulario con chips, $/kg al vuelo si es
    filamento, factura, comprobante (arrastrar o 📎), nota; lista del mes con
    ver comprobante, editar y borrar; «Descargar CSV».
  - A mano: registrar, editar y borrar tres compras de prueba; cambiar de mes;
    abrir el CSV en Numbers/Excel.
  - _Requisitos: 4.1–4.8, 5.7_

- [x] 6. Google Sheets
  - [x] 6.1 Script de la hoja
    - `finanzas_sheets.gs` (nuevo, con `__SECRETO__`): `doPost` con
      `leer` y `reemplazar`, una pestaña por año, fila 1 con la nota «se
      edita en la galería», pestaña Resumen con `SUMIFS` mes × categoría.
    - _Requisitos: 5.1, 5.2_
  - [x] 6.2 Sincronizar desde Python
    - `finanzas.py`: `leer_conexion`/`guardar_conexion` (valida
      `https://script.google.com/.../exec`, genera secreto, 600),
      `script_apps`, `sincronizar` (leer → mezclar filas sin id por
      fecha+concepto+monto → reemplazar), marca `pendiente`, `timeout=20`.
    - Pruebas con `urlopen` simulado: sin red deja pendiente; fila nueva de la
      hoja entra; repetida se salta; clave rechazada da el mensaje correcto.
    - _Requisitos: 5.1, 5.3, 5.4, 5.5, 5.6, 5.7_
  - [x] 6.3 Pantalla
    - Chip de estado (sincronizado / N sin sincronizar / conectar), diálogo
      de cinco pasos con «Copiar script» y «Probar y conectar»,
      sincronización automática al guardar, al borrar y al abrir la pestaña;
      «Traer de la hoja».
    - _Requisitos: 5.3, 5.4, 5.5, 5.6_
  - La prueba con la hoja real (antes 6.4) pasó a la tarea 11.

- [x] 7. Deuda en `finanzas.py`
  - Registro versión 2: `credito`, `meses`, `prioridad` en cada compra y lista
    `abonos` con `partes`; un `compras.json` versión 1 se lee igual.
    Categorías nuevas: Insumos, Equipo, Impuestos.
  - `saldos`, `fila_de_pago`, `repartir`, `abonar` (cascada o directo),
    `borrar_abono`, `pagar_primero`, `deuda()` (total, terminando, fila,
    a meses con mensualidad/van/faltan, por mes con entró/abonado/cierre,
    abonos). Validación: monto bajo lo abonado, pasar a pagada con abonos,
    abono directo mayor al saldo; borrar compra con abonos quita sus partes.
  - `catalog3d.py`: `GET /api/finanzas` con `abonos` y `deuda`;
    `POST /api/finanzas/abono` (con `vista_previa`), `/abono/borrar`,
    `/primero`.
  - Pruebas: cascada termina y pasa el resto; respeta prioridad; salta las de
    meses; sobrante; fila vacía; pagada con fecha del abono y de vuelta a
    pendiente al borrar; rechazos; por mes con meses vacíos; migración v1.
  - _Requisitos: 4.1, 7.1–7.9, 7.11_

- [x] 8. Deuda en pantalla
  - Formulario con chips «Pagada · Pendiente» y «a meses»; tarjeta Deuda
    (saldo, «Terminando: … · faltan $X», Abonar); diálogo Abonar con vista
    previa del reparto mientras se escribe y sobrante en ámbar; control
    «Compras · Deuda» con cierre por mes, fila de pago («Primero»,
    «Abonar»), compras a meses («Pagar mensualidad», van N de M) y lista de
    abonos con 🗑; etiqueta «debe $X» en la lista del mes.
  - A mano en el servidor de prueba (`HOME` temporal): tres compras a
    crédito, un abono que termina una y empieza otra, borrarlo, «Primero»,
    una compra a 12 meses con su mensualidad; 375 px.
  - _Requisitos: 7.1–7.10_

- [x] 9. Script de la hoja versión 2
  - `finanzas_sheets.gs`: mapa de pestañas propias en `PropertiesService` y
    nombre alterno «X (galería)» si choca con una ajena; nunca limpia ni lee
    pestañas fuera del mapa; columnas por encabezado con Estado, Abonado,
    Saldo y Meses (Monto sigue en G); pestaña Deuda con valores de Python;
    `leer` contesta `version: 2`; acción `valores` de solo lectura para el
    historial.
  - `finanzas.py`: manda `deuda` al reemplazar; «Traer de la hoja» con
    Estado «Pendiente» crea compra a crédito y abono directo; avisa
    «Tu script es viejo» si falta `version`.
  - Pruebas con la hoja simulada (también el mapa de pestañas: una
    «Resumen» ajena no se toca) y revisión en el servidor de hoja falsa.
  - _Requisitos: 5.1, 5.2, 7.12, 7.13, 8.1, 8.2_

- [x] 10. Traer el historial de «Salvia gastos»
  - `leer_historial(valores)` puro: bloques por encabezado «Compra», saltar
    subtotales y vacías, mes por fechas, compra sin fecha al día 1 con nota,
    Sí/No a crédito/pagada con abono, categoría propuesta por palabras,
    cuadre contra «Total Deuda General», duplicadas por `_clave`.
  - `POST /api/finanzas/historial` (`ver` / `importar` con categorías
    elegidas); diálogo con tabla por mes, `<select>` de categoría, totales,
    frase del cuadre e «Importar N compras».
  - Pruebas con una copia **anonimizada e inventada** de la forma de la hoja
    (bloques, subtotales, segundo «Junio», sin fecha, abono parcial);
    importar dos veces no duplica. Ninguna cifra real en el repo.
  - _Requisitos: 8.3–8.8_

- [ ] 11. Prueba con la hoja real (junto con el usuario)
  - Pegar el script en «anotación de gastos y base» y conectar; confirmar el
    302 de `/exec` con `urllib`; que «Costos», «Cotizaciones» y «Salvia
    gastos» no cambian; traer el historial y revisar el cuadre de la deuda;
    alta, edición y borrado; un abono del día que termina una compra y
    empieza otra; una fila capturada en Sheets entra con «Traer de la hoja»;
    sin wifi queda pendiente y se manda al volver.
  - _Requisitos: 5.1–5.7, 7.12, 7.13, 8.1–8.8_

- [ ] 12. Mi negocio lee las compras y la deuda
  - Línea «Compras registradas en el mes: $X · Deuda: $Y → ver en Finanzas»
    desde `/api/finanzas`, sin tocar utilidad ni margen.
  - _Requisitos: 6.2, 6.3_

- [ ] 13. De punta a punta y documentación
  - Recorrido completo en la galería (las 8 vistas, mover y deshacer,
    compra con comprobante, abono del día, sincronizar); `python3
    pruebas_galeria.py` y `py_compile` de lo tocado.
  - Docstring de `catalog3d.py` y la sección «Código» de `CLAUDE.md` con
    `finanzas.py` y `finanzas_sheets.gs`.
  - _Requisitos: todos_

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
