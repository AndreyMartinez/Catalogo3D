# Plan de implementación — Vender en Amazon México

El orden persigue una cosa: **que cada pieza se pruebe contra lo que ya se
midió antes de escribir el procedimiento que la usa**. Primero se comprueba
que el conector oficial responde (sin él, la mitad del skill es teoría);
después `margen.py` se construye como funciones puras con su prueba, anclada
en un ejemplo que cuadró con un depósito real; al final se escribe el `SKILL.md` que lo une todo
y se ensaya de punta a punta con las campañas que ya corren.

- [ ] 1. Comprobar el conector «Amazon Selling Partner»
  - Con el conector autorizado por el usuario (`/mcp`), llamar solo
    herramientas de lectura: `analytics_getMetricMetadata` (marketplace MX) y
    anotar los IDs reales de sesiones, vistas de página, unidades y ventas y
    qué columnas se agrupan por ASIN y día; `analytics_getMetricData` del
    19-11 al día de hoy; `listings_searchListingsItems` de un SKU con
    `includedData=summaries,offers,attributes,issues`.
  - Comparar contra lo medido con los scripts de la sesión (las cifras viven
    en la memoria del canal, no en el repo).
  - Anotar en `design.md` (sección «Lo que se investigó») los nombres de
    métricas, el atraso real y cualquier diferencia; si algo del diseño no se
    sostiene, parar y proponer el cambio.
  - Sin escribir nada en Amazon.
  - _Requisitos: 2.1–2.3, 3.1, 3.2_

- [ ] 2. `config.json` y `margen.py` como funciones puras
  - [ ] 2.1 Configuración pública
    - Crear `.claude/skills/vender-amazon/config.json` con el contenido de
      `design.md → Datos` (umbral, retenciones, comisión, tablas de Easy Ship,
      reglas de corte, supuestos, fecha `medido`).
    - Prueba: `json.load` y que cada tabla esté ordenada por peso.
    - _Requisitos: 5.2, 5.5, 6.3_
  - [ ] 2.2 Cálculo de una venta y de un precio
    - Crear `.claude/skills/vender-amazon/scripts/margen.py` con
      `envio_comprador(precio, peso_kg)`, `easy_ship(precio, peso_kg)`,
      `retenciones(precio, envio)`, `comision(precio, tipo, exencion)`,
      `deposito(...)` y `margen(...)`, todas puras, leyendo `config.json`.
    - Crear `scripts/prueba_margen.py` (`unittest`): $198 con envío $44.03 →
      retenciones $21.91 ± 0.02 y depósito $176.09 ± 0.02; $299 → envío 0 y
      Easy Ship de la banda $299–498; comisión 0 con exención y 15 % sin IVA
      sin ella.
    - _Requisitos: 4.1, 5.1, 5.2_
  - [ ] 2.3 Costo de pieza desde el catálogo
    - `pieza(sku)`: SKU → MLM en `~/.catalogo3d/amazon/publicadas.json` →
      `.3mf` con ese MLM en `.catalogo3d_mercadolibre.json` → `peso_g`; costo
      con `precio_kg` y paquete activo de `.catalogo3d_costos.json`. Devuelve
      también si es medido o supuesto. Rutas inyectables para la prueba.
    - Prueba con archivos temporales: SKU encontrado → medido; SKU sin peso →
      supuesto del config, marcado.
    - _Requisitos: 4.4_
  - [ ] 2.4 Regla de corte
    - `corte(gasto, ventas, margen)` → (anuncio por venta, veredicto).
    - Prueba en los bordes: 0.5× «seguir y subir», 1× «bajar puja», >1×
      «apagar», 0 ventas con ≥ 2× «apagar» y con menos «esperar».
    - _Requisitos: 6.3_

- [ ] 3. Línea de comandos de `margen.py`
  - `precio <SKU> <precio> [<precio> …]`: tabla con columnas por precio y
    etiqueta medido / suposición por renglón; aviso del umbral si queda
    debajo; comisión hoy y después de la exención.
  - `venta --pagado --envio --retenciones --comision --easy-ship --sku`:
    tabla estilo ML y aviso si el depósito calculado difiere > $1 del dado.
  - `corte --gasto --ventas [--margen | --sku --precio]`.
  - Prueba: capturar la salida de los tres comandos con el ejemplo de
    $198 + $44.03 y revisar que traen los montos y las etiquetas.
  - `python3 -m py_compile` en los dos archivos.
  - _Requisitos: 3.4, 4.1, 4.3, 5.1–5.3, 6.3_

- [ ] 4. `SKILL.md` de `vender-amazon`
  - Escribir `.claude/skills/vender-amazon/SKILL.md` con el `description`
    que dispare en ventas, dinero, precio, envío, anuncios, cupones y reseñas
    de Amazon, y las 10 secciones de `design.md`: la tabla «qué herramienta
    para cada pregunta», la receta de la Vista de transacciones, la receta de
    la consola de anuncios (ruta `/cb`, panel visible, 1400 px, 429), cómo
    cobra Amazon con fecha, las alternativas al «envío gratis», la regla del
    «sí», `campanas.json` y `ventas.json`, y qué no entra al repo.
  - Usar los nombres de métricas que salieron en la tarea 1.
  - Revisión: ningún número de pedido, ID de campaña, `entityId`, depósito ni
    credencial (`git grep`).
  - _Requisitos: 1.1–1.4, 2.2–2.4, 3–8_

- [ ] 5. Registrarlo en el proyecto
  - `CLAUDE.md`: fila de `vender-amazon` en la tabla de skills (grupo
    «Amazon») y una línea sobre el conector oficial en «Con qué se cuenta».
  - Crear `~/.catalogo3d/amazon/campanas.json` y `ventas.json` (600) con las
    dos campañas activas y las ventas ya registradas, fuera del repo.
  - _Requisitos: 1.1, 8.1_

- [ ] 6. Ensayo de punta a punta
  - Sesión con solo el skill: «¿cómo va Amazon?» (conector), «¿cuánto me
    quedó de la última venta?» (navegador + `margen.py venta`), «¿qué pasa
    si subo el Acanalado a $299?» (`margen.py precio`, vista previa del
    conector sin aplicar) y «¿apago la campaña de cubiertos?» (consola +
    `margen.py corte`).
  - Corregir el SKILL con lo que falle; correr `prueba_margen.py` en verde.
  - _Requisitos: todos_
