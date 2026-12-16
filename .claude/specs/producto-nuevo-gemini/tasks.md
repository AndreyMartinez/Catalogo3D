# Plan de implementación — Producto nuevo con concepto de Gemini

> Estado: borrador para aprobar · 2026-12-16 · responde a `requirements.md` y `design.md` (aprobados)
>
> Con este plan aprobado, las tareas se ejecutan seguidas. Solo se para por un
> bloqueo real: falta un acceso o un dato, el spec resulta estar mal, o algo
> pide publicar, borrar o pagar.

- [ ] 1. `tablero.py propio`: lo que vende cada publicación y su tendencia (C1)
  - `scripts/tablero.py`: subcomando `propio` (28 d contra 28 d, mediana por categoría, etiqueta escalar/estable/se queda, aviso de datos viejos, `--json` fuera del repo).
  - `config.json`: `tendencia_cae`, `tendencia_sube` y su `_ayuda`.
  - Prueba: `py_compile`; correrlo con los datos reales refrescados; un `ml_datos.json` de prueba en el scratchpad con fecha vieja debe dar el aviso.
  - Herramienta: Python stdlib · Modelo: Opus 5.5 (sesión) · Costo: ~6 k tokens
  - _Requisitos: 1.1, 1.2, 1.3_

- [ ] 2. `generadores/ideas_gemini.py` (C2)
  - [ ] 2.1 Base y modo `concepto`
    - Importa `llave()` y `pedir()` de `fotos_gemini.py`. Prompt base de la línea (PLA mate, sin logotipos, texto, marcas ni personajes, sin voladizos > 45°), sin imagen de entrada, `-n`, `--color`, `--modelo`, salida a `.claude/productos/conceptos/<slug>/`.
    - Registro en `~/.catalogo3d/gemini_uso.csv`; `gemini_usd_imagen` en `config.json` (se confirma el precio oficial en ai.google.dev; si no se puede, queda el estimado marcado `⚠️`).
    - Prueba: `py_compile`; `--help`; una imagen real de un concepto de prueba; se revisa que el CSV sumó la fila y que en el repo no quedó nada.
    - Herramienta: API de Gemini · Modelo: Opus 5.5 · Costo: ~6 k tokens + ~US$0.07
    - _Requisitos: 3.2, 3.4, 4.1, 4.4_
  - [ ] 2.2 Modo `tendencias`
    - Modelo de texto con `google_search`, que se elige con `--modelos`. Entrada: categorías y tipos de producto, sin cifras. Salida JSON con nicho, por qué sube, fuentes y `indicio`.
    - Prueba: una llamada real; cada nicho trae al menos una URL y la marca `indicio`.
    - Herramienta: API de Gemini · Modelo: Opus 5.5 · Costo: ~4 k tokens + US$0 de búsqueda
    - _Requisitos: 2.2_

- [ ] 3. Referencias de la skill (C3, C4)
  - `referencias/ficha-propuesta.md`: líneas Diferenciador, Concepto y Parecido; puerta de originalidad; diversidad (≤ 3 por categoría, ≤ 2 por idea de forma); presentación en PDF con `reporte-visual`.
  - `referencias/mercado.md`: sección «Lo que va subiendo» (Más vendidos de ML, nuevos con +50/+100, Movers & Shakers de Amazon, cruce con `tendencias`).
  - Prueba: lectura contra R2 y R3, criterio por criterio.
  - Herramienta: edición · Modelo: Opus 5.5 · Costo: ~5 k tokens
  - _Requisitos: 2.1, 2.3, 3.1, 3.3, 3.5, 4.2, 4.3_

- [ ] 4. Primera venta e impresión en el tablero (C8)
  - `tablero.py`: `publicar` acepta `--gramos-est` y `--horas-est` y guarda `impreso: false`; `ver` pone primero «⚠️ primera venta: imprimir» con los días de plazo que quedan; `fase impreso` compara contra lo estimado (aviso si la diferencia pasa del 10 %) y recuerda la foto real.
  - Prueba: `py_compile`; un tablero y un `ml_datos.json` de prueba en el scratchpad con un producto publicado, sin imprimir y con una venta deben dar el aviso primero; registrar la impresión con +15 % de gramos debe proponer corregir la ficha. El tablero real no se toca.
  - Herramienta: Python stdlib · Modelo: Opus 5.5 · Costo: ~6 k tokens
  - _Requisitos: 8.1, 8.2, 8.3, 8.4_

- [ ] 5. Reescribir `SKILL.md` con el flujo de 9 fases (C5, C6, C7)
  - Fases 0 a 8 con sus pausas. Fase 4: concepto y mosaico en un mismo envío, regenerar si algo no se puede imprimir, `.3mf` solo con visto bueno. Fase 5: fotos desde el render, estimados del laminador, `MANUFACTURING_TIME` consultado por categoría (si no lo acepta, se para y se pregunta), excepción de las amarillas que deben ajustar con un objeto real, publicar solo con «sí». Fase 6: plan de publicidad con regla de corte 7/14 días y sin gasto sin «sí». Tabla «Dónde vive cada cosa» al día.
  - Prueba: lectura contra R5, R6 y R7, criterio por criterio; la skill carga sin errores (`/producto-nuevo` con el tablero vacío de prueba no falla).
  - Herramienta: edición · Modelo: Opus 5.5 · Costo: ~10 k tokens
  - _Requisitos: 5.1, 5.2, 5.3, 6.1, 6.2, 6.3, 6.4, 6.5, 7.1, 7.2, 7.3_

- [ ] 6. Revisión de código
  - Subagente revisor sobre el diff (`tablero.py`, `ideas_gemini.py`, `config.json`). Seguridad: que la llave no se imprima ni quede en el repo, y que en `tendencias` no salgan cifras de ventas.
  - Herramienta: subagente · Modelo: Sonnet 5.5 · Costo: ~25 k tokens
  - _Requisitos: 1.3, 2.2, 4.4_

- [ ] 7. Corrida real de la skill, fases 0 a 3 (prueba de punta a punta)
  - Fase 0–1: refrescar ventas (`colecta-full`) y `tablero.py propio`.
  - Fase 2: `ideas_gemini.py tendencias` y subagente de mercado con el navegador (Sonnet, solo lectura). **Pausa: eliges las categorías** (esta pausa es parte de la skill, no un bloqueo).
  - Fase 3: hasta 10 propuestas con ficha, 2 conceptos cada una, revisadas a la vista contra la puerta de originalidad, y el PDF con `reporte-visual`. **Pausa: eliges de 1 a 3.**
  - Prueba: cada criterio de R1 a R4 marcado ✅/❌ abajo con su evidencia; R5 a R8 marcados por lectura de la skill (tarea 5).
  - Herramienta: Chrome, API de Gemini y ML · Modelos: Opus 5.5 (sesión) y Sonnet 5.5 (mercado) · Costo: ~60 k tokens en sesión, ~80 k en el subagente, ~US$1.7 de Gemini
  - _Requisitos: 9.1, 9.2_

## Verificación (se llena en la fase 5 del SDD)

| Criterio | Resultado | Evidencia |
|---|---|---|
| 1.1 – 1.3 | — | — |
| 2.1 – 2.4 | — | — |
| 3.1 – 3.5 | — | — |
| 4.1 – 4.4 | — | — |
| 5.1 – 5.3 (lectura) | — | — |
| 6.1 – 6.5 (lectura) | — | — |
| 7.1 – 7.3 (lectura) | — | — |
| 8.1 – 8.4 | — | — |
| 9.1 – 9.2 | — | — |

## Costo de herramientas externas

| Herramienta | Volumen real de esta tarea | Precio | Total |
|---|---|---|---|
| `gemini-3.1-flash-image` | 1 prueba (tarea 2.1) + 25 conceptos (tarea 7) = 26 imágenes | ~US$0.067 por imagen 1K (estimado, `⚠️ confirmar` oficial) | **~US$1.75** |
| Gemini texto + `google_search` | 1 prueba + 3–5 llamadas | búsqueda gratis bajo 5,000 al mes; texto `⚠️ falta el dato` del modelo | **~US$0** + centavos |
| API de Mercado Libre | lecturas (ventas, categorías) | sin costo | US$0 |
| Publicidad ML | ninguna en esta tarea | — | US$0 |

**Tokens de Claude estimados:** ~120 k en la sesión (Opus) + ~105 k en subagentes (Sonnet).
