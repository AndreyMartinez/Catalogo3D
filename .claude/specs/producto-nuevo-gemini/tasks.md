# Plan de implementación — Producto nuevo con concepto de Gemini

> Estado: cerrado (aprobado y ejecutado) · 2026-12-16 · responde a `requirements.md` y `design.md` (aprobados)
>
> Con este plan aprobado, las tareas se ejecutan seguidas. Solo se para por un
> bloqueo real: falta un acceso o un dato, el spec resulta estar mal, o algo
> pide publicar, borrar o pagar.

- [x] 1. `tablero.py propio`: lo que vende cada publicación y su tendencia (C1)
  - `scripts/tablero.py`: subcomando `propio` (28 d contra 28 d, mediana por categoría, etiqueta escalar/estable/se queda, aviso de datos viejos, `--json` fuera del repo).
  - `config.json`: `tendencia_cae`, `tendencia_sube` y su `_ayuda`.
  - Prueba: `py_compile`; correrlo con los datos reales refrescados; un `ml_datos.json` de prueba en el scratchpad con fecha vieja debe dar el aviso.
  - Herramienta: Python stdlib · Modelo: Opus 5.5 (sesión) · Costo: ~6 k tokens
  - _Requisitos: 1.1, 1.2, 1.3_

- [x] 2. `generadores/ideas_gemini.py` (C2)
  - [x] 2.1 Base y modo `concepto`
    - Importa `llave()` y `pedir()` de `fotos_gemini.py`. Prompt base de la línea (PLA mate, sin logotipos, texto, marcas ni personajes, sin voladizos > 45°), sin imagen de entrada, `-n`, `--color`, `--modelo`, salida a `.claude/productos/conceptos/<slug>/`.
    - Registro en `~/.catalogo3d/gemini_uso.csv`; `gemini_usd_imagen` en `config.json` (se confirma el precio oficial en ai.google.dev; si no se puede, queda el estimado marcado `⚠️`).
    - Prueba: `py_compile`; `--help`; una imagen real de un concepto de prueba; se revisa que el CSV sumó la fila y que en el repo no quedó nada.
    - Herramienta: API de Gemini · Modelo: Opus 5.5 · Costo: ~6 k tokens + ~US$0.07
    - _Requisitos: 3.2, 3.4, 4.1, 4.4_
  - [x] 2.2 Modo `tendencias`
    - Modelo de texto con `google_search`, que se elige con `--modelos`. Entrada: categorías y tipos de producto, sin cifras. Salida JSON con nicho, por qué sube, fuentes y `indicio`.
    - Prueba: una llamada real; cada nicho trae al menos una URL y la marca `indicio`.
    - Herramienta: API de Gemini · Modelo: Opus 5.5 · Costo: ~4 k tokens + US$0 de búsqueda
    - _Requisitos: 2.2_

- [x] 3. Referencias de la skill (C3, C4)
  - `referencias/ficha-propuesta.md`: líneas Diferenciador, Concepto y Parecido; puerta de originalidad; diversidad (≤ 3 por categoría, ≤ 2 por idea de forma); presentación en PDF con `reporte-visual`.
  - `referencias/mercado.md`: sección «Lo que va subiendo» (Más vendidos de ML, nuevos con +50/+100, Movers & Shakers de Amazon, cruce con `tendencias`).
  - Prueba: lectura contra R2 y R3, criterio por criterio.
  - Herramienta: edición · Modelo: Opus 5.5 · Costo: ~5 k tokens
  - _Requisitos: 2.1, 2.3, 3.1, 3.3, 3.5, 4.2, 4.3_

- [x] 4. Primera venta e impresión en el tablero (C8)
  - `tablero.py`: `publicar` acepta `--gramos-est` y `--horas-est` y guarda `impreso: false`; `ver` pone primero «⚠️ primera venta: imprimir» con los días de plazo que quedan; `fase impreso` compara contra lo estimado (aviso si la diferencia pasa del 10 %) y recuerda la foto real.
  - Prueba: `py_compile`; un tablero y un `ml_datos.json` de prueba en el scratchpad con un producto publicado, sin imprimir y con una venta deben dar el aviso primero; registrar la impresión con +15 % de gramos debe proponer corregir la ficha. El tablero real no se toca.
  - Herramienta: Python stdlib · Modelo: Opus 5.5 · Costo: ~6 k tokens
  - _Requisitos: 8.1, 8.2, 8.3, 8.4_

- [x] 5. Reescribir `SKILL.md` con el flujo de 9 fases (C5, C6, C7)
  - Fases 0 a 8 con sus pausas. Fase 4: concepto y mosaico en un mismo envío, regenerar si algo no se puede imprimir, `.3mf` solo con visto bueno. Fase 5: fotos desde el render, estimados del laminador, `MANUFACTURING_TIME` consultado por categoría (si no lo acepta, se para y se pregunta), excepción de las amarillas que deben ajustar con un objeto real, publicar solo con «sí». Fase 6: plan de publicidad con regla de corte 7/14 días y sin gasto sin «sí». Tabla «Dónde vive cada cosa» al día.
  - Prueba: lectura contra R5, R6 y R7, criterio por criterio; la skill carga sin errores (`/producto-nuevo` con el tablero vacío de prueba no falla).
  - Herramienta: edición · Modelo: Opus 5.5 · Costo: ~10 k tokens
  - _Requisitos: 5.1, 5.2, 5.3, 6.1, 6.2, 6.3, 6.4, 6.5, 7.1, 7.2, 7.3_

- [x] 6. Revisión de código
  - Subagente revisor sobre el diff (`tablero.py`, `ideas_gemini.py`, `config.json`). Seguridad: que la llave no se imprima ni quede en el repo, y que en `tendencias` no salgan cifras de ventas.
  - Herramienta: subagente · Modelo: Sonnet 5.5 · Costo: ~25 k tokens
  - _Requisitos: 1.3, 2.2, 4.4_

- [x] 7. Corrida real de la skill, fases 0 a 3 (prueba de punta a punta)
  - Fase 0–1: refrescar ventas (`colecta-full`) y `tablero.py propio`.
  - Fase 2: `ideas_gemini.py tendencias` y subagente de mercado con el navegador (Sonnet, solo lectura). **Pausa: eliges las categorías** (esta pausa es parte de la skill, no un bloqueo).
  - Fase 3: hasta 10 propuestas con ficha, 2 conceptos cada una, revisadas a la vista contra la puerta de originalidad, y el PDF con `reporte-visual`. **Pausa: eliges de 1 a 3.**
  - Prueba: cada criterio de R1 a R4 marcado ✅/❌ abajo con su evidencia; R5 a R8 marcados por lectura de la skill (tarea 5).
  - Herramienta: Chrome, API de Gemini y ML · Modelos: Opus 5.5 (sesión) y Sonnet 5.5 (mercado) · Costo: ~60 k tokens en sesión, ~80 k en el subagente, ~US$1.7 de Gemini
  - _Requisitos: 9.1, 9.2_

## Desviaciones (dichas en la ejecución)

- **colecta-full no bajaba ventas:** ML retiró el multiget `/items?ids=` para esta app (403 `ResourceDeprecated`). Sin eso no había fase 1. `traer_datos.py` ahora pide de una en una si el multiget falla. Fuera del alcance original, pero bloqueaba R1.1.
- **Nombres en `config.json`:** `tendencia_cae` y `caida_max_escalar` (el diseño decía `tendencia_sube`), más `diferencia_ficha` (10 %).
- **Costo de Gemini por token, no por imagen:** `gemini_usd_millon_tokens_imagen` = 60, multiplicado por los tokens reales que devuelve la API. Una imagen 1K salió en 1,497 tokens = **US$0.09**, no los US$0.067 estimados.
- **`tendencias` en dos llamadas:** pidiendo JSON en la misma llamada, Gemini contestaba de memoria (0 búsquedas en 3 intentos). Ahora: llamada 1 con búsqueda y texto libre, llamada 2 sin búsqueda que lo pasa a JSON. Las URLs que el modelo escribe en el texto se descartan (no hay forma de saber si son reales); valen solo las páginas que la búsqueda consultó (`paginas_consultadas`).
- **`tablero.py propio` marca «sin stock»:** varias caídas a 0 eran de inventario en Full, no de demanda.
- **`fase impreso` no saca de «publicado»** a un producto que se imprimió después de vender.

## Verificación (fase 5 del SDD, 2026-12-16)

| Criterio | Resultado | Evidencia |
|---|---|---|
| 1.1 refrescar si hay datos viejos | ✅ | `tablero.py propio` con datos de 16 días se detuvo y pidió refrescar. `traer_datos.py` bajó 861 órdenes y 924 u (después de arreglar el multiget retirado) |
| 1.2 por publicación y categoría, con etiqueta | ✅ | Salida de `propio`: 39 publicaciones con u28, antes, tendencia, mediana y escalar/estable/se queda, más la marca «sin stock» |
| 1.3 cifras fuera del repo, sin estimar | ✅ | `propio-2026-12-16.json` en `.claude/productos/` (ignorado) y el PDF en `.claude/mercado/visual/` (ignorado). Pesos sin pieza hermana marcados `⚠️ Falta el dato` |
| 2.1 lo más vendido en el navegador | ✅ ML · ⚠️ Amazon | 18 búsquedas y «Más vendidos» de Hogar en ML (`investigacion/2026-12-16-mercado.md`). Amazon no se consultó en esta corrida |
| 2.2 tendencias de Gemini como indicio | ✅ | 14 nichos, 6 búsquedas reales y 18 páginas consultadas, todos con `nivel: indicio`. Las URLs dichas por el modelo se descartan |
| 2.3 solo lectura | ✅ | El subagente confirma: sin sesión, sin clic en anuncios, sin CAPTCHA, pestañas cerradas |
| 2.4 pausa por categorías | ✅ | El usuario eligió la mezcla y pidió juntar portacepillos con algodón |
| 3.1 diferenciador por propuesta | ✅ | Las 10 fichas tienen «Diferenciador» y «Parecido» |
| 3.2 sin imágenes ajenas a Gemini | ✅ | `concepto` no tiene parámetro de imagen; los 21 conceptos salieron solo de texto |
| 3.3 parecido → rehacer y decirlo | ✅ | Bandeja de anillos: se dice que el cono es un recurso común y su Diferenciación baja de 5 a 4 |
| 3.4 sin marcas | ✅ | La v2 del riel traía una pasta de dientes con marca real: se borró, se endureció el prompt base («props plain and unbranded») y se regeneró sin marca |
| 3.5 diversidad | ✅ | Máximo 3 por categoría (baño) y ninguna idea de forma repetida más de 2 veces |
| 4.1 concepto por propuesta | ✅ | 20 conceptos (2 por propuesta) en `.claude/productos/conceptos/` |
| 4.2 semáforo con límites | ✅ | 4 verdes y 6 amarillas, cada amarilla con su porqué (fondos redondos, cuello, ventana transparente imposible, ajuste a objeto real) |
| 4.3 reporte visual y pausa | ✅ | `.claude/mercado/visual/2026-12-propuestas-gemini.pdf` (11 hojas, revisadas una por una). Pausa 2 abierta |
| 4.4 uso y costo registrados | ✅ | `gemini_uso.csv`: 22 imágenes = **US$2.04** (más 5 llamadas de texto) |
| 5.1 – 5.3 (lectura) | ✅ | `SKILL.md` § 4: concepto y mosaico en un mismo envío, regenerar si algo no se imprime, `.3mf` solo con visto bueno |
| 6.1 – 6.5 (lectura) | ✅ | `SKILL.md` § 5: fotos desde el render, estimados, `MANUFACTURING_TIME` con consulta por categoría y alto si no aplica, excepción de las amarillas, «sí» para publicar |
| 7.1 – 7.3 (lectura) | ✅ | `SKILL.md` § 6: referencia medida, regla 7/14 días, sin gasto sin «sí» |
| 8.1 – 8.4 | ✅ | Tablero de ensayo: aviso primero con días de plazo (y «plazo vencido»); +15 % de gramos pide corregir la ficha; un producto viejo ya impreso no da aviso falso |
| 9.1 – 9.2 | ✅ | Corrida real de las fases 0 a 3 y esta tabla |

Otro cambio fuera del plan original: `reporte-visual` no tenía bloque para imágenes; se le sumó `fichas` (tarjeta con imágenes y líneas), necesario para R4.3.

## Costo de herramientas externas

| Herramienta | Volumen real de esta tarea | Precio | Total |
|---|---|---|---|
| `gemini-3.1-flash-image` | Estimado: 26 imágenes. **Real: 22 imágenes** | Real: ~1,500 tokens por imagen × US$60 por millón = ~US$0.09 | Estimado ~US$1.75 · **real US$2.04** |
| Gemini texto + `google_search` | 1 prueba + 3–5 llamadas | búsqueda gratis bajo 5,000 al mes; texto `⚠️ falta el dato` del modelo | **~US$0** + centavos |
| API de Mercado Libre | lecturas (ventas, categorías) | sin costo | US$0 |
| Publicidad ML | una campaña propia para el primer producto, creada con el «sí» de Raphael | cifras fuera del repo (`.claude/productos/`) | — |

**Tokens de Claude estimados:** ~120 k en la sesión (Opus) + ~105 k en subagentes (Sonnet).

## Primera salida completa (fases 4 a 6, 2026-12-16)

Con el «sí» de Raphael se corrió el resto del flujo con la propuesta **Sujetalibros Arco facetado**:

- Fase 4: generador `generadores/sujetalibros_arco.py` (par en espejo, acostado sobre la espalda), `.3mf` laminado con el perfil de la casa.
- Fase 5: fotos de ML con Gemini desde el render, en negro y gris; dos publicaciones en una familia, sin imprimir, con `MANUFACTURING_TIME` de 2 días. Registradas con `tablero.py publicar`.
- Fase 6: plan de publicidad en PDF con la referencia medida y la regla 7/14 días; con el «sí», campaña propia en Product Ads (creada en Chrome: la API da 401 al escribir). Los ajustes automáticos de presupuesto de ML vienen encendidos y suben el gasto solos: se apagan.
- Pendiente fuera de este spec: imprimir con la primera venta (aviso del tablero) y revisar la campaña a los 7 y 14 días.

Aprendido: el crédito prepagado de la API de Gemini se acaba (HTTP 402) y deja a medias un juego de fotos; revisar el saldo antes de pedir más de un color.

