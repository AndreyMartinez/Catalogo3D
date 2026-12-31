# Dispensador de tierra de 7 dosis (herramienta de empaque)

Archivo: `own design 3d/Pruebas de productos/Dispensador_Tierra_7dosis_P2S.3mf` (+ `.png`).
Diseño propio, modelado en 3D Builds (no hay generador en `generadores/`).
No se vende: llena las bolsitas de humus que van con la maceta de regalo.

## Pedido
- 2026-12-30/31 — Medir la tierra y dejarla lista para empacar. La tierra va en una
  bolsa delgada con cierre, unos 40 ml. Pasó por: cono con compuerta → vaso de
  voltear → vaso con compuerta (~35 g) → **tolva con palanca, 7 dosis por recarga**.

## Hueco medido de las macetas (malla, al ras)
| Maceta | ml | Boca |
|---|---|---|
| pinguin_pot_P2S | 29 | 28 mm |
| MiniPlanter_Cat_P2S | 33 | 28×26 mm |
| fox_planter_6x | 38 | 35×32 mm |
| Planter_Hearth_60mm | 53 | 41 mm |

## Diseño (v1)
- Disco giratorio de eje vertical con hueco pasante de 40.1 ml que se abre hacia abajo.
  Se descartó el tambor: hueco ciego y garganta angosta, malos para humus húmedo.
- 4 piezas: base con boquilla, rotor con palanca (139°), tolva a presión y rastrillo.
- Tolva: ~353 ml a la línea, ~455 ml al borde (7 dosis = 280 ml). 216 mm de base, 248 de alto.
- Boquilla pensada para bolsa de 7 cm de ancho (supuesto, sin confirmar).

## Resultado (CLI de Bambu, P2S, 0.20 Standard, PLA Basic, sin soporte)
| Placa | Piezas | g | Tiempo |
|---|---|---|---|
| 1 | Base | 264.1 | 4 h 31 |
| 2 | Rotor, tolva, rastrillo | 236.7 | 4 h 56 |

Total **500.8 g · 9 h 27**. Paredes: rotor 4, las demás 3. Relleno: base y tolva 15 %, rotor 20 %, rastrillo 30 %.

## Pendiente
- Imprimir. Sin probar: que el humus húmedo no se atore, el clic de la tolva y la
  holgura del rotor (0.25–0.4 mm; eje 0.3 mm por lado).
- Fijarlo a la mesa (4 agujeros de 4.5 mm): ligero, se desliza o vuelca al jalar la palanca.
- Cernir el humus: piedras o grumos pueden atorar. No meter los dedos en la tolva.
- Confirmar el ancho de la bolsa.
