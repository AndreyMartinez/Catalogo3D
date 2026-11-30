# Portacepillos Flor (generador propio)

`generadores/portacepillos_flor.py`. Dos vasos de gajos trenzados (`maceta_gajos.cuerpo`)
sueltos sobre la bandeja del portacubiertos trenzado (`portacubiertos_trenzado.bandeja`
con 2 vasos). Sale de la ronda de propuestas del 11-29 sobre el Florero Gajos Trenzado.

## Rondas de diseño (11-29)

- **v1–v2**: 5 propuestas → «la 2 pero las 2 pequeñas y un cierre casi como flor» → B
  (boca 0.60) → «más abierta»: boca 0.72, ola 6 (pétalos), giro 90°.
- **v3**: boca en diagonal como la pared de la bandeja: `sesgo` 14 mm (sube atrás,
  solo arriba de la panza, rampa sen²).
- **v4–v5**: frente liso / pétalo del frente redondeado hacia abajo → «me entendiste
  perfecto, no me gustó». Parámetros de prueba (`ola_frente`, `ola_franja`,
  `frente_hondo`) quitados del código.
- **v6 (aprobada)**: la C de 4 diseños + otro pétalo atrás → `orientacion` 45°: con
  4 gajos el frente cae en un pliegue; dos pétalos adelante y dos atrás, V al frente.

`maceta_gajos.py` ganó `orientacion`, `sesgo` y `drenaje` (4 agujeros, giran con los
gajos); con los valores por omisión el florero v11 sale idéntico (verificado).

## v6 laminada (11-29)

Ajustes del Portacubiertos_Oleaje_M (1 vuelta Arachne, PLA, P2S, capa 0.20, sin
soporte). Precheck sin voladizos > 45°; aristas sueltas 0. Juego armado 150×78×84 mm
(cabe en la caja 20×16×11), boca 69 mm adelante → 83 atrás, boca libre ≈ 35 mm.

| Plato (CLI) | Tiempo | Peso | Por pieza |
|---|---|---|---|
| Juego (bandeja + 2 vasos) | 3 h 16 | 113.2 g | — |
| 9 vasos | 10 h 54 | 259.5 g | 28.8 g · 73 min |
| 3 bandejas (separación 5 mm) | 2 h 34 | 166.6 g | 55.5 g · 51 min |

Por juego: **113.1 g · ~3 h 17 · $34.32** (180 $/kg + paquetería $13.96,
`.catalogo3d_costos.json` al 11-29). Contra el Portacepillos Trenzado (120.5 g,
3 h 55, $36.50): −7 g, −38 min, −$2.18.

La calibración de malla para la bandeja (×0.213) no sirve aquí: real 55.5 g vs 91.8 g
de malla = ×0.60. Vaso: 28.8 / 30.8 = ×0.94 (como el florero).

`slice_info.config` escrito a mano con el resultado del CLI en los tres 3MF.

    python3 portacepillos_flor.py                       # juego, catálogo
    python3 portacepillos_flor.py --plato vasos --nombre Portacepillos_Flor_vasos
    python3 portacepillos_flor.py --plato bandejas --nombre Portacepillos_Flor_bandejas

## Pendiente
- Imprimir el juego y revisar los pétalos (ola 6 sobre 1 vuelta) y el asiento.
- Medidas reales de mango de cepillo y tapa de pasta (boca libre 35 mm).
- Muesca de orientación en el piso, si al usarlo se gira el vaso.
