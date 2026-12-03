# Organizador_Bano_Ola

Archivo: `own design 3d/Pruebas de productos/Organizador_Bano_Ola.3mf` (+ `.png`, `.stl`).
Origen: **generador propio**, `generadores/organizador_bano_ola.py`. Combina la foto de
3 vasos estriados en charola (baño) con el Portacubiertos Oleaje M.

## Qué es

Dos piezas:
- **Cuerpo**: tres lóbulos fundidos en fila: cepillos a la izquierda, pasta o peine al
  centro y cotonetes a la derecha (más chico, 70 mm).
  - El labio baja en S del par alto (104 mm) al lóbulo chico.
  - Dos tabiques en las cinturas.
  - Piel del Portacubiertos Torsión: estría de 16 mm que gira, pared 1.9 que la sigue, barril 0.07.
  - Drenaje de 4 mm cada 11 mm, que no cae bajo los tabiques ni las costillas.
- **Base ceñida «diagonal»**, como la bandeja del Trenzado y del Flor:
  - Mide 46 mm atrás y 24 adelante, en S, con labio de media caña.
  - La cara de adentro sigue al cuerpo a cada altura con 0.8 mm.
  - 4 costillitas de 1.6 mm, para que el cuerpo no quede parado en el agua.

Juego armado: 189 × 72 × 107 mm; cabe en la caja 20×16×11.

## Cómo se llegó (12-02 a 12-03)

1. **Oleaje + charola en otro color** (gris/negro, cambio de filamento por capa) → «no me agradó».
2. **Un solo color con torsión** → se quedó el borde en S.
3. **Bandejita** integrada, lisa y baja. El usuario pidió una base que se adapte al
   cuerpo «sin espacio de sobra», como el Portacepillos Flor.
4. **4 bases ceñidas** (copa, ola, pétalos, estriada). Eligió la copa y luego la pidió
   **en diagonal**, como los otros portacubiertos.

## Asiento de la base (lo difícil)

El asiento se mide por rayos, y en cada rayo r(z) es una parábola: sube con la altura,
para que el cuerpo entre desde arriba. Dos trampas:

- **Promediar por ángulo se queda corto.** Donde la pared va sesgada, el cuerpo se metía
  hasta 6.7 mm en la base. Se cambió a `requerido()`: cada punto del corte es un disco de
  radio 0.8, el rayo debe salir de él, sin promediar y acumulado hacia arriba. A lo que
  falta se le aplica máximo ±10 y luego promedio ±10, así nunca queda debajo.
- **Rayos desde un solo centro hacen «orejas»** en una planta alargada con cinturas: el
  rayo roza el lóbulo de la punta casi de lado. Se cambió a `Rayos`: normales de una
  elipse ajustada a la planta, que salen del eje largo en (c·cos t, 0) con
  c = (a² − b²)/a. Pegan de frente en cada lóbulo.

Holgura medida contra la malla, hasta 46 mm: **0.77–1.23 mm** en todo el contorno.

## Motor

`nucleo/cuerpo.py` ganó `drenaje_evitar_x`, una lista de x donde no van agujeros
(tabiques o costillas que el generador pone por su cuenta). Vacía por omisión, así que
la malla sale idéntica.

## Laminado (CLI Bambu Studio 02.09, P2S, PLA Basic)

Perfil: el rápido del Oleaje M (1 vuelta Arachne 0.62, relleno 0 %), más lo del Torsión v5:
- `wall_sequence` inner-outer-inner;
- costura atrás + scarf external, con override;
- `bottom_shell_layers` 8, para que los pisos de 1.2 y 1.6 mm salgan macizos.

| Plato | Tiempo | Peso | Costo (180 $/kg + $13.96) |
|---|---|---|---|
| Juego (base + cuerpo) | **2 h 19** | **124.4 g** | **$36.35** |

- Reparto aproximado por extrusión en el G-code: cuerpo ~84 g, base ~40 g.
- Sin avisos del CLI y sin soportes.

```
python3 generadores/organizador_bano_ola.py --piel torsion --ancho 172 --fusion 16 --base diagonal --3mf
```

Sin `--3mf` saca los STL del juego, el cuerpo y la base para el precheck. `--bases` saca
las 4 bases en un mosaico.

## Fotos

Hechas con Gemini Pro a 2K en negro mate, en
`Pruebas de productos/fotos/Organizador_Bano_Ola_negro/ML_1200/`: 01 lavabo (portada),
02 blanco, 03 arriba, 04 repisa, 05 detalle y 06 mano.

## v2 japandi (12-03)

La v1 con torsión «visualmente no me gustó». Se propusieron 3 japandi (lóbulos con
borde en S, lóbulos con boca pareja, caja japandi con patitas): eligió **lóbulos con
borde en S** y pidió la base **lisa**.

- Piel `japandi`: ondulado de 4.65 mm de paso y 0.7 de amplitud (la estría del
  Spülorganizer y el Portacontroles Japandi), perfil recto, pared 1.9 que sigue.
- Base: la misma diagonal ceñida (46 → 24 mm), lisa, contrasta con las cañas.
- Holgura medida: **0.77–1.11 mm**.
- Archivo: `Pruebas de productos/Organizador_Bano_Japandi.3mf` (+ `.png`, `.stl`).

| Plato | Tiempo | Peso | Costo |
|---|---|---|---|
| v1 torsión | 2 h 19 | 124.4 g | $36.35 |
| **v2 japandi** | **3 h 38** | **134.8 g** | **$38.22** |

El tiempo sube por la pared de afuera (9 530 s de 13 123): cada caña de 4.65 mm es
un cambio de dirección. Si hace falta bajarlo, abrir el paso de la caña.

```
python3 generadores/organizador_bano_ola.py --piel japandi --ancho 172 --fusion 16 --base diagonal --3mf --nombre Organizador_Bano_Japandi
```

Fotos japandi: Gemini Pro 2K en negro mate, en
`Pruebas de productos/fotos/Organizador_Bano_Japandi_negro/ML_1200/` (01 lavabo, 02 blanco,
03 repisa, 04 arriba, 05 detalle, 06 mano). Se pidió **encuadre cerrado** en el prompt
(«fills about 85 percent of the image width»): en las de la v1 la pieza ocupaba ~65 % y
en la publicación se veía chica.

## Publicación

12-03: **MLM3894230159** «Organizador De Baño Portacepillos Japandi Más Regalos» (ML le agrega
«Negro»), $229, cat. Porta Cepillos Dentales MLM189301, clásica + envío gratis (xd_drop_off),
stock 2, 6 fotos japandi. Publicada sin pieza impresa.

## Pendiente

- Imprimir y probar:
  - que el cuerpo entre y salga de la base;
  - que el agua corra por el drenaje.
- Medir un plato lleno: 3 cuerpos o 3 bases.
