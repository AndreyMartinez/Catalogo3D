# Organizer_Duova_ (comprado, «Desk Organizer Oval 1»)

Archivo: `~/Desktop/own design 3d/Organizer_Duova_.3mf`. Organizador de escritorio
ovalado con estría vertical fina: caja con divisores en H + vaso redondo. Malla de
242 424 caras, cerrada. Fondo macizo de 15 mm (los compartimentos empiezan a z=15).

## Diagnóstico (2026-12-03)

- Perfil de fábrica: 0.20 Standard @BBL P2S, 2 vueltas clásicas, rejilla 15 %, sin
  planchado, sin soporte. Nunca se había laminado («sin laminar» en la galería).
- Original 180×75×99 mm, 1 por plato: **6 h 53 · 192.2 g · $48.56** (CLI).
- Pared exterior: 1.7 mm en el valle de la estría y 2.3 mm en la cresta (relieve
  0.55 p90, 1.0 máx). Divisores de 3.2–3.4 mm.
- Causa del tiempo: 2 vueltas clásicas = 4 hilos ≈ 1.74 mm caben en el valle pero no
  llenan la cresta → por capa ~123 islas de relleno sólido + ~129 de relleno de hueco
  y 50–65 saltos (Internal solid 58 min, Gap infill 42 min, Travel 74 min).

## v1 (2026-12-03) — aprobada con el mosaico del plato

Escala **uniforme ×1.06** (191×80×105 mm, misma forma) y **3 por plato** en filas
a lo largo de Y, 5 mm entre piezas, 3.75 mm al borde. ×1.06 es el tope para 3; más
grande caben 2. Sigue cabiendo en la caja 20×16×11.

Ajustes de laminado (la malla no se tocó):

| Clave | Antes | v1 | Por qué |
|---|---|---|---|
| `sparse_infill_pattern` | grid | lightning | fondo macizo de 15 mm: −37 min/pieza |
| `minimum_sparse_infill_area` | 15 | 0 | las crestas ya no se vuelven relleno sólido |
| `ensure_vertical_shell_thickness` | enabled | partial | idem (valores válidos: none/partial/enabled) |
| `filter_out_gap_fill` | 0 | 20 | quita el relleno de hueco de cada cresta y sus saltos |
| `outer_wall_acceleration` | 6000 | 10000 | estría fina = tramos cortos |
| `wall_sequence` | inner/outer | inner-outer-inner wall | salto entre las 3 piezas sin pelitos |
| `seam_position` | aligned | back | idem |

Capa 0.20 (el usuario la eligió sobre 0.24 para no ver escalón en base y labio).

Resultado CLI, plato de 3: **12 h 08 · 492.4 g → 4 h 03 · 164.1 g · $43.50 por pieza**
(−41 % de tiempo por pieza, −$5.06, +6 % de tamaño). Peso manual 164.1 g por pieza
en `.catalogo3d_mercadolibre.json`. Miniatura regenerada con `--export-png`.
Original en `Organizer_Duova_.3mf.bak`.

Variantes medidas (1 pieza a ×1.06, CLI 2.9.2):

| Variante | Tiempo | Peso |
|---|---|---|
| solo escala | 7 h 12 | 226.0 g |
| Arachne 2 vueltas | 10 h 00 | 230.9 g |
| `inner_wall_line_width` 0.62 | 9 h 06 | 215.7 g |
| rayo | 6 h 31 | 189.8 g |
| rayo + crestas sin sólido + gap 2 + acel. | 5 h 24 | 170.8 g |
| **+ `filter_out_gap_fill` 20 (v1)** | **4 h 00** | **164.1 g** |
| v1 con capa 0.24 | 3 h 34 | 164.0 g (plato de 3: 10 h 49) |

## Lo que cambió por dentro (por fuera igual)

- Las crestas de la estría quedan huecas: la pared son 4 hilos continuos (~1.74 mm).
- Los divisores (3.3 mm) quedan como dos caras de 2 hilos con aire al centro, unidas
  en los extremos y arriba (antes llevaban rejilla). Un poco menos rígidos.

## Pendiente

- Imprimir el plato y revisar: rigidez de los divisores, que el piso de los
  compartimentos (5 capas sobre rayo) no salga con almohadilla, y que no haya pelitos
  entre piezas.
- Si el piso sale con almohadilla: `top_shell_layers` 5→6.
- Sin publicación en ML todavía.
