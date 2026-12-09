# Portacontroles Japandi

Generador propio: `generadores/portacontroles_japandi.py` → `Portacontroles_Japandi.3mf` (raíz de `own design 3d/`; antes en `Pruebas de productos/`).

## Origen (11-29)

Foto de referencia de un portacepillos blanco moteado:
- caja de esquinas muy redondas (radio 22 en planta);
- estría de cañas redondas verticales en los dos tercios de arriba;
- banda lisa abajo, al ras de las crestas, con el canto redondeado;
- cuatro patas de madera.

Las patas van aparte, con un perno que entra en agujeros ciegos del fondo macizo de 6 mm. Pegadas a la caja, el fondo quedaría volando y pediría soportes. Van del mismo negro que la caja: el usuario las quiere negras (11-29). El 3MF lleva el filamento en negro (#161616) para que Bambu lo enseñe así.

## Versiones

- **v1**: 150 mm de largo, 3 huecos de 46.7, alto 120 + patas 12. Solo precheck.
- **v2** («más largo»): 200 mm, 4 huecos de 46.8 × 86, 98 de hondo (piso subido 16 mm). Divisores generalizados a N huecos. 3MF en `.v2.bak`.
- **v3**: misma forma por fuera. La cara de adentro sigue a la estría: pared de 2.0 pareja.
  - En la v2 la cara de adentro era lisa y cada caña quedaba como una isla de relleno sólido (3.4 h de relleno sólido interno y 76 mil retracciones).
  - Con la pared pareja, el relleno sólido bajó de 202 a 41 min. Ahora mandan las paredes.

- **v4** (elegida por el usuario, 11-29): la variante D. Mide 200 × 76 × 100 + patas 12 (202.8 × 78.8 × 112 en total).
  - 4 huecos de 46.8 × 72 con 84 de hondo; alza 10.
  - Pared 2.0 con 4 hilos (el usuario la quiere «pesadita»).
  - **3 por plato** con las 12 patas al costado.
  - 3MF en `Pruebas de productos/`; v2 y v3 en `.bak`.
  - Laminado del archivo final: plato 15 h 52 / 684.9 g → **5 h 17 · 228.3 g · $55.06 c/u**.
- **v5** (11-29, para publicar): 197 mm de largo (`ancho` 194). La v4 medía 202.8 y no cabía en la caja de envío 20×16×11, que mide 200 por dentro.
  - Huecos de 45.3 × 72; lo demás igual.
  - Con las patas puestas (112 de alto) va acostada en la caja: 197 × 112 × 79 en 200 × 160 × 110.
  - 3MF en `Pruebas de productos/`; v4 en `.bak`.
  - Laminado: plato 15 h 36 / 671.7 g → **5 h 12 · 223.9 g · $54.26 c/u** (v4: 5 h 17 · 228.3 g · $55.06).
- **v6** (11-29, controles de lado): el usuario quiso las fotos con los controles de lado (canto al frente, como libros) en vez de cara al frente. De lado el hueco solo necesita el grosor del control, así que bajó a 37 (el mismo 37 × 72 del Loop) y la pieza se acortó.
  - `ancho` 161: **163.8 × 78.8 × 112** con patas; 4 huecos de 37 × 72, 84 de hondo. Fondo, alto, pared y patas igual.
  - Sigue en **3 por plato** (lo manda el fondo de 79).
  - 3MF en `Pruebas de productos/`; v5 en `.3mf.v5.bak`.
  - Laminado: plato 13 h 46 / 597.3 g → **4 h 35 · 199.1 g · $49.80 c/u**.
- **Publicada** el 11-29 como **MLM6674992760** «Organizador De Control Remoto Japandi Más Regalos Sorpresa».
  - $219, stock 5, clásica, envío gratis propio (xd_drop_off).
  - Categoría MLM191167, atributos copiados del Trenzado (MLM3713176381).
  - 6 fotos con IA, sin la de medidas (el usuario la quitó).
  - En el tablero de `producto-nuevo` como `portacontroles-japandi`.

## 2026-12-06/07 (v7) — «las patas se le caen» → «se rompió, que las patas sean de rosca»

Ya impreso (v6). El perno liso era Ø 6.0 en un agujero de Ø 6.4: se caían.

- **Intento 1 (12-06, descartado):** perno con 6 costillas a presión, juego de prueba Ø 6.6/6.8/7.0. Al meterlas se rompió la pieza. Lección: en PLA, el ajuste a presión en un fondo impreso revienta; mejor rosca con holgura.
- **v7 (12-07): patas de rosca.**
  - Perno roscado Ø 10, paso 2.5, filete 0.9 con flancos a 45° (imprime de pie sin soporte), 6.5 de largo (≈ 2.6 vueltas), chaflán en la punta.
  - Agujero roscado en la caja con 0.3 de holgura por lado, 7.2 de hondo y chaflán de entrada en la boca.
  - Fondo macizo 6 → 8 mm y alza 10 → 8: los compartimentos siguen de 84 de hondo; por fuera, igual (163.8 × 78.8 × 112).
  - Las cajas v6 ya impresas (agujero liso Ø 6.4) no sirven con estas patas.
  - 3MF en la raíz de `own design 3d/`; v6 en `Portacontroles_Japandi.3mf.v6.bak` (y `.png.v6.bak`).

| Versión | Plato (3) | Tiempo c/u | Peso c/u | Costo c/u |
|---|---|---|---|---|
| v6 (perno liso) | 13 h 46 · 597.3 g | 4 h 35 | 199.1 g | $49.80 |
| **v7 (rosca)** | **13 h 49 · 597.0 g** | **4 h 36** | **199.0 g** | **$49.78** |

**Resultado real (12-08):** impresa y probada: la rosca entra a mano y aprieta bien («espectaculares»).

## Laminado (CLI Bambu Studio, P2S, Bambu PLA Basic)

Perfil del Tejido v4 (Arachne 0.62, capa 0.24, rayo 10 %, aceleración exterior 10000) más:
- `seam_position` back;
- `wall_sequence` inner-outer-inner.

Plato de 2 cajas + 8 patas. Los números van por caja, con sus 4 patas. Costo = g × 180 $/kg + $13.96.

| Variante | Tiempo | Peso | Costo | Nota |
|---|---|---|---|---|
| v2: adentro liso, valle 2.0, 2 vueltas | 7 h 14 | 339.7 g | $75.10 | islas de relleno en cada caña |
| **v3: pared pareja 2.0, 2 vueltas (4 hilos)** | **6 h 44** | **296.8 g** | **$67.38** | el 3MF actual |
| A: pared 1.8, 2 vueltas | 6 h 00 | 272.8 g | $63.05 | Arachne sigue dando 4 hilos más delgados |
| C: pared 2.0, alto 100 | 5 h 47 | 254.7 g | $59.80 | cambia la proporción aprobada |
| B: pared 1.24, 1 vuelta (2 hilos) | 4 h 12 | 200.7 g | $50.09 | el Tejido v2 con 1.24 llegó roto; aquí la estría ondula la pared y la endurece, pero no está probado |

El usuario quiere conservar los 4 hilos («que se sienta pesadita»). Lo que se movió fue el tamaño. Con fondo 76 caben **3 por plato**: las 12 patas van en columnas en el margen del costado. El acomodo se generalizó para eso.

| Variante (pared 2.0, 4 hilos) | Tiempo | Peso | Costo |
|---|---|---|---|
| D: 200 × 76 × 100, alza 10 (huecos 46.8 × 72, 84 de hondo) | 5 h 17 | 228.3 g | $55.05 |
| v5: 197 × 76 × 100 (huecos 45.3 × 72) | 5 h 12 | 223.9 g | $54.26 |
| **v6: 164 × 76 × 100 (huecos 37 × 72, controles de lado)** | **4 h 35** | **199.1 g** | **$49.80** |
| E: 200 × 76 × 110, alza 13 (91 de hondo) | 5 h 45 | 248.2 g | $58.63 |

En D, 217 de los 317 min por pieza son de pared. Lo demás (viajes 40, puente 14, sólido 18) ya no da para mucho.

Conclusión: el tiempo lo manda el número de hilos de pared × las capas. Ni bajar a 1.8 ni bajar el alto acercan esto al Tejido ($47). Solo la pared de 2 hilos lo logra.

## Pendiente

- Imprimir la v4 (todo en negro, patas incluidas) y hacer prueba de caída.
- Fotos de ML (v6, 11-29): `Pruebas de productos/fotos/Portacontroles_Japandi_negro_ML/` 01–06, controles de lado, Gemini Pro 2K. Las de la v5 (de frente) en `v5_de_frente/`; los borradores en `v6_borradores/`. Gemini pone los controles de frente si no se le dice «como libros en un librero, solo se ve el canto»; aun así 1 de cada 2 sale mal.
- Publicación actualizada (11-29): 6 fotos nuevas, largo 16.4 cm, peso 200 g y descripción (huecos 3.7 × 7.2, control de lado; se quitó «y tu celular», ya no cabe). Respaldo en `~/.catalogo3d/respaldo_japandi_MLM6674992760_2026-11-29.json`. El paquete sigue en 20 × 16 × 11 / 300 g.
- ~~Imprimir la v7 y probar la rosca~~ → 12-08 impresa: «funcionó, las patitas así espectaculares». Holgura 0.3 se queda.
- Revisar en el G-code los saltos entre piezas (pelitos).
