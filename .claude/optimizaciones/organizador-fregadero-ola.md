# Organizador_Fregadero_Ola

Archivo: `own design 3d/Pruebas de productos/Organizador_Fregadero_Ola.3mf` (+ `.png`, `.stl`).
Origen: **generador propio**, `generadores/organizador_fregadero_ola.py`. Combina el
Portacubiertos Oleaje M con el organizador de fregadero (kompakter gerippter
Spülorganizer) en una sola pieza.

## Qué es

Una sola pared con la piel del Oleaje M y tres lóbulos fundidos en planta:
- atrás a la izquierda, 2 compartimentos para cubiertos (92 mm);
- atrás a la derecha, un redondo para la botella de jabón (Ø ~70 por dentro, 105 mm);
- al frente, la zona de la esponja (40 mm), con costillas.

El labio baja en «S» de atrás hacia adelante. En el centro del frente llega al piso
y ahí sale un pico de 12 mm que escurre a la tarja.

## Cómo se llegó (11-27 a 11-29)

1. Ronda 1: vasos y charola puestos sobre una base. Rechazada: «se ve pegado, no
   fluye». Ver memoria `combinados-una-sola-ola`.
2. Ronda 2: tres bocetos de una sola pared (Ocho, Cacahuate, Riñón). El usuario eligió el **Ocho**.
3. Al Ocho se le agregó el redondo alto para el jabón.
4. Panel sintético de 200 compradores: 0/200 lo eligieron. El drenaje salió en
   200/200 objeciones. Ver memoria `panel-sintetico-compradores`.
5. Se rehízo con drenaje:
   - piso inclinado 2.5° hacia el pico;
   - huecos al pie de las 3 paredes de adentro, de 7 × 3.5 mm cada 12 mm;
   - costillas de la esponja que paran antes del frente.
6. A pedido del usuario, la pared entre cubiertos y jabón ondula 1.5 veces y la onda
   gira con la altura. Esa pared se topa contra la cara interior por rayo: recta, se
   salía por un valle de la estría en la cintura.
7. El interior ya era liso (`pared_forma` lisa); la estría va solo por fuera.

## Motor (`nucleo/cuerpo.py`)

Dos opciones nuevas, apagadas por omisión. Con ellas apagadas, la malla sale idéntica
en 6 diseños (comprobado por hash el 11-29).
- `labio_minimo` (por omisión 6.0): permite que el borde llegue al piso, para el pico.
- `desvanece_al_labio`: el desvanecido de la estría se mide contra el remate de
  cada columna. Sin esto, donde el labio baja la orilla queda dentada.

## Laminado (CLI Bambu Studio 02.08, P2S, Bambu PLA Basic)

Perfil: el rápido del Oleaje M (1 perímetro, Arachne, 0.62), con estos cambios:
- `top_shell_layers` 4;
- costura atrás (`seam_position` back);
- relleno 15 % **solo en un modificador** de 8.5 mm de alto, que cubre el piso inclinado.

| Variante | Tiempo | Peso | Nota |
|---|---|---|---|
| Relleno 15 % global | 6 h 42 | 183.3 g | ✗ las crestas de la estría se vuelven islas de relleno; ~90 mil retracciones |
| Relleno 0 % global | 4 h 21 | 163.8 g | ✗ la piel del piso queda al aire (66 min de «puente») |
| Rango de capas con `sparse_infill_density` | — | — | ✗ el CLI 02.08 truena al abrir (segfault 139); un rango solo con `layer_height` sí abre |
| **0 % + modificador 15 % hasta 8.5 mm** | **3 h 57** | **152.1 g** | ✓ relleno hasta z = 8.2 nada más |

Costo: 152.1 g × 180 $/kg + $13.96 = **$41.34**.

- Medidas: 193.3 × 157.0 × 101.0 mm, con el pico.
- Cabe justo en la caja de 20×16×11: sobran 3 mm de fondo.
- Cabe 1 por plato.
- Sin soportes.

## Pendiente

- Imprimir. Revisar:
  - que el pico gotee a la tarja y no por fuera;
  - que el agua corra por los huecos;
  - que la piel del piso salga bien sobre el 15 %.
- Probar el redondo con una botella real de lavatrastes (Ø 70 por dentro).
- Publicada el 11-29 en ML (se subió a $229 el mismo día), en negro, con fotos con IA. Cambiar la principal por una foto real al imprimir.
