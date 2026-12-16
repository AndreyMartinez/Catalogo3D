# Diseño — Producto nuevo con concepto de Gemini

> Estado: cerrado (aprobado y ejecutado) · 2026-12-16 · responde a `requirements.md` (aprobado)

## 1. Idea general

No se crea una skill nueva: se reescribe el recorrido de `producto-nuevo` y se
le suman dos piezas de código chicas. Lo demás ya existe: `precheck.py`,
`fotos_gemini.py`, `colecta-full`, `estudio-mercado`, `reporte-visual`,
`/transform`.

```
0 Arranque ─ 1 Lo propio ─ 2 Lo externo ─⏸ categorías
           ─ 3 Propuestas + concepto Gemini ─⏸ elige 1–3
           ─ 4 Maqueta 3MF junto al concepto ─⏸ visto bueno → .3mf
           ─ 5 Publicación ML (sin imprimir) ─⏸ «sí» para publicar
           ─ 6 Plan de publicidad ─⏸ «sí» para gastar
           ─ 7 Primera venta → imprimir ─ 8 Seguimiento y veredicto
```

## 2. Componentes

### C1 · `tablero.py propio` (R1)

Subcomando nuevo en `.claude/skills/producto-nuevo/scripts/tablero.py`. Solo
lee `~/.catalogo3d/ml_datos.json`, que ya trae `ventas[item].por_dia` y
`publicaciones[item].titulo`.

- Por publicación: unidades de los últimos 28 días, de los 28 anteriores, la
  tendencia (%) y su categoría (`categoria_de`, la misma de hoy).
- Etiqueta: **escalar** si vende ≥ la mediana de su categoría y no cae más de
  20 %; **se queda** si cae más de 30 % o vende < 30 % de la mediana;
  **estable** en otro caso. Los umbrales van a `config.json`
  (`tendencia_cae`, `tendencia_sube`), no al código.
- Si los datos tienen más de `dias_datos_viejos`, avisa y no sigue: primero se
  refresca con `colecta-full/scripts/traer_datos.py --dias 125`.
- `--json` deja la tabla en la carpeta de datos (fuera del repo) para el
  reporte visual. Las cifras nunca se escriben en el repo.

### C2 · `generadores/ideas_gemini.py` (R2, R3, R4)

Script nuevo al lado de `fotos_gemini.py`. Reusa sus funciones `llave()` y
`pedir()` importándolas, así no se repite el manejo de la llave. Usa solo la
biblioteca estándar, como pide el repo. Tiene dos modos:

**`tendencias`**: modelo de texto de Gemini con la herramienta `google_search`.
- Entrada: las categorías propias y las adyacentes, más los **tipos** de
  producto que hoy venden (p. ej. «portacepillos de 2 vasos»).
  **No se le mandan cifras de ventas.**
- Pide nichos de hogar y organización en ascenso en México que se puedan
  imprimir en PLA sin soportes, con las fuentes que encontró.
- Salida: JSON con nicho, por qué sube y URLs de fuente. Cada uno queda
  marcado `indicio` hasta que la fase 2 encuentre en ML una publicación con
  «+100 vendidos» que lo respalde.
- El modelo de texto se elige con `--modelos`. `⚠️ por confirmar` en la tarea
  cuál está disponible con la llave.

**`concepto`**: texto → imagen con `gemini-3.1-flash-image` (el mismo de
`fotos_gemini.py`).
- Entrada: `--slug`, una descripción de la forma en palabras y `--color`.
- Un prompt base fijo, escrito en el script, repite las reglas de la línea:
  pieza de PLA mate impresa en 3D, líneas de capa finas visibles, estética
  Savia Raíz (elegante, moderna, minimalista, una idea de forma fuerte),
  fondo claro de estudio, sin logotipos, sin texto, sin marcas, sin
  personajes. Se pide sin soportes ni voladizos de más de 45°.
- **No acepta imagen de entrada.** Así no hay forma de mandarle una foto de
  la competencia (R3.2).
- `-n` variantes (por omisión 2). Guarda en
  `.claude/productos/conceptos/<slug>/`, que es local y no entra al commit.
- Cada llamada suma una fila a `~/.catalogo3d/gemini_uso.csv` (fecha, modo,
  modelo, imágenes, costo estimado). El precio por imagen vive en
  `config.json` (`gemini_usd_imagen`), así se corrige sin tocar código (R4.4).

### C3 · Ficha y rúbrica (R3, R4)

Cambios en `referencias/ficha-propuesta.md`:
- Líneas nuevas: **Diferenciador** (qué tiene que no tenga ninguno de los
  más vendidos revisados), **Concepto** (ruta de la imagen) y **Parecido**
  (con qué publicación de la fase 2 se comparó y por qué no es copia).
- Puerta de originalidad: una propuesta con *Diferenciación* = 1 no se
  presenta. Si el concepto se parece a una publicación revisada, se rehace
  la descripción y se regenera, y se dice en la ficha.
- Diversidad: máximo 3 por categoría y máximo 2 con la misma idea de forma.
- La presentación pasa a ser un **PDF visual** (regla del proyecto), hecho
  con `reporte-visual`, con la imagen de concepto en cada ficha.

### C4 · `referencias/mercado.md` (R2)

Sección nueva, «Lo que va subiendo»:
- En ML: las páginas de «Más vendidos» por categoría, y publicaciones nuevas
  con +50 o +100 vendidos en poco tiempo.
- En Amazon México: «Productos del momento» (Movers & Shakers), como
  referencia.
- Cómo cruzarlo con la salida de `ideas_gemini.py tendencias`.
- Se repite la regla de solo lectura.

### C5 · Fase 4: maqueta junto al concepto (R5)

Sin código nuevo:
- Se modela con la vía barata de siempre: motor, poliedro dedicado o
  `pestana-idea` si para entonces está lista.
- Se corre `precheck.py` y se envían en **un mismo** `SendUserFile` la imagen
  de concepto y el mosaico, con una lista corta de diferencias (silueta,
  acabado, proporción, lo que no se puede imprimir).
- Si algo no se puede imprimir, se ajusta la descripción, se regenera el
  concepto con `ideas_gemini.py concepto` y se vuelve a mostrar el par.
- El `.3mf` se escribe solo con el visto bueno, como hoy.

### C6 · Publicación sin imprimir (R6)

Cambios en la fase de publicación del `SKILL.md`:
- Las fotos salen de `fotos_gemini.py` con el **render del modelo**, nunca del
  concepto.
- Peso y tiempo salen del laminador. Al publicar se guardan con
  `tablero.py publicar … --gramos-est 140 --horas-est 3.2`.
- **Tiempo de fabricación:** ML tiene el término de venta `MANUFACTURING_TIME`
  para declarar en cuánto tiempo hay producto (México está incluido). Antes de
  publicar se consulta `GET /categories/{cat}/sale_terms` para ver si la
  categoría lo acepta y en qué formato. ML avisa que alargar este plazo
  **baja la exposición**, así que se usa el plazo mínimo que alcance para
  imprimir y enviar.
  - Si la categoría **no** lo acepta, se para y se le pregunta al usuario:
    publicar con stock 1 e imprimir el mismo día, o imprimir antes. No se
    decide solo.
- **Excepción:** las propuestas amarillas porque deben ajustar con un objeto
  real (celular, control, cepillo eléctrico) siguen pidiendo impresión de
  prueba antes de publicar (`limites-de-diseno.md`). Lo demás se publica
  directo.
- Se publica por API solo con «sí» explícito, como ya dice la skill.

### C7 · Plan de publicidad (R7)

Paso nuevo del `SKILL.md`, sin script nuevo:
- La referencia sale de lo medido: `.claude/mercado/meses/2026-11-publicidad.md`
  y la lectura de `product_ads/ads/search` que ya usa `estudio-mercado`. Se
  cita, no se copia al repo.
- Plan por producto: presupuesto diario, días de prueba, palabras clave (las
  de los títulos +100 de la fase 2) y qué mirar: visitas, clics, ventas y neta
  por venta, nunca solo ACOS.
- Regla de corte por omisión (ajustable): si tras 7 días hay visitas pero
  ninguna venta, se revisa precio y foto; si tras 14 días no hay venta, se
  apaga el anuncio y el veredicto pasa a «iterar o retirar».
- Activar o cambiar anuncios lo hace el usuario en Chrome, o el sistema por
  API solo con su «sí».

### C8 · Primera venta e impresión (R8)

En `tablero.py`:
- `publicar` guarda `impreso: false` y los estimados.
- `ver` revisa cada producto publicado sin imprimir. Si ya tiene ventas, lo
  pone **primero** con «⚠️ primera venta: imprimir» y los días que quedan del
  plazo de fabricación.
- `fase <slug> impreso --gramos --horas` compara contra los estimados. Si la
  diferencia pasa del 10 %, propone corregir la ficha y recuerda cambiar la
  foto principal por una real.
- Las revisiones de las semanas 2, 4 y 6 y el veredicto no cambian.

Límite: la venta se detecta cuando se refrescan los datos. Para no tardar,
el aviso de ML en el celular sigue mandando.

## 3. Cobertura

| Requisito | Componentes |
|---|---|
| R1 Lo propio | C1 |
| R2 Lo externo | C2 `tendencias`, C4 |
| R3 Diseño propio | C2 `concepto` (sin imagen de entrada, prompt base), C3 |
| R4 Propuestas con imagen | C2 `concepto`, C3 |
| R5 Maqueta fiel | C5 |
| R6 Publicar sin imprimir | C6 |
| R7 Publicidad | C7 |
| R8 Primera venta | C8 |
| R9 Prueba real | tarea final de `tasks.md` |

## 4. Análisis: skills, conocimiento y herramientas

**Skills que ya hay y se usan:** `producto-nuevo` (se reescribe), `colecta-full`
(refrescar ventas), `estudio-mercado` (referencia de publicidad),
`reporte-visual` (el PDF), `/transform` (antes del `.3mf`). No falta ninguna
skill nueva.

**Conocimiento:** `referencias/limites-de-diseno.md`, el §2 y §4 de
`.claude/mercado/estudio-de-mercado.md` y el reporte de publicidad de
noviembre. De la oficina no se necesita nada:
`departamentos/taller-3d/conocimiento/` no existe todavía.

**Herramientas de afuera que se consideraron:**

| Opción | Qué aporta | ¿Se suma? |
|---|---|---|
| `gemini-3.1-flash-image` | Concepto en segundos, ya probado en `fotos_gemini.py` | **Sí**, es la base |
| `gemini-3-pro-image` | Más fidelidad en texturas finas y a 2K o 4K | Opcional con `--modelo`, como escalón (§6) |
| Gemini con `google_search` | Tendencias con fuentes | **Sí**, en `tendencias` |
| Texto→3D (Meshy, Tripo y similares) | Malla desde la imagen | **No**: dan mallas sin control de pared ni voladizos y chocan con «el motor avisa». `pestana-idea` es la vía propia |
| MCP de Mercado Libre de la comunidad | Búsqueda y publicación | **No**: el repo ya tiene API propia y el navegador |

## 5. Modelo y contexto

| Quién | Modelo | Por qué |
|---|---|---|
| Sesión principal (spec, código, fases 0, 1, 3 y 4) | **Opus 5.5** | La skill lo fija (`model:`), y decidir qué producto lanzar es el escalón de `taller-producto` en `docs/modelos.md` |
| Subagente de mercado externo (fase 2, navegador) | **Sonnet 5.5** | Mucha lectura de páginas y poco juicio. Devuelve una tabla corta y no llena la sesión principal |
| Subagente revisor del código (fase 5 del SDD) | **Sonnet 5.5** | Revisión estándar de ~300 líneas |

**Contexto estimado de la sesión principal:**
- Leer la skill, las referencias y los scripts que se tocan: ~15 k tokens.
- Escribir C1, C2, C3, C4, C6, C7 y C8: ~25 k.
- La corrida de prueba: resumen del subagente ~4 k, tabla propia ~3 k,
  ~20 imágenes de concepto revisadas a la vista ~30 k.
- **Total ≈ 80–120 k.** Cabe en la ventana normal.
- El subagente de mercado usa unos 60–100 k en su propio contexto.

**Un escalón arriba:**
- Subagente de mercado en **Opus**: lee mejor los dolores en las opiniones y
  encuentra huecos menos obvios. Sale unas 5 veces el costo de ese subagente.
- Conceptos con **`gemini-3-pro-image`**: texturas y proporciones más
  fieles. Costo por imagen `⚠️ falta el dato` oficial.

**Tú eliges.** Lo elegido se aplica en la misma tarea: los subagentes se
llaman con `model`.

## 6. Costos externos (corrida de prueba)

| Concepto | Volumen | Precio unitario | Total |
|---|---|---|---|
| Conceptos `gemini-3.1-flash-image` 1K | 10 propuestas × 2 variantes + ~5 regeneraciones = 25 | ~US$0.067 por imagen (estimado: US$60 por 1 M de tokens de imagen; `⚠️ confirmar` en ai.google.dev) | **~US$1.7** |
| `tendencias` con búsqueda de Google | 3–5 llamadas | gratis hasta 5,000 búsquedas al mes; después US$14 por 1,000 | **US$0** |
| Tokens de texto de `tendencias` | 3–5 llamadas | `⚠️ falta el dato` del modelo elegido | centavos |
| Publicidad (fases 6+, por producto) | — | se decide producto por producto con tu «sí» | fuera de esta corrida |

## 7. Riesgos

- **Plazo de fabricación largo = menos exposición en ML.** Se usa el mínimo,
  y el plan de publicidad compensa.
- **Venta sin stock:** si la impresión falla dentro del plazo, la reputación
  sufre. Por eso las piezas que deben ajustar con un objeto real (amarillas)
  sí se imprimen antes.
- **Gemini puede devolver formas imposibles.** El semáforo de la ficha y el
  par concepto/mosaico de la fase 4 lo atajan.
- **Que un concepto salga parecido a algo existente.** La puerta de
  originalidad de C3 obliga a comparar con lo revisado en la fase 2.
