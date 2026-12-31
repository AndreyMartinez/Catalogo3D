# Portacubiertos Oleaje M

Archivo: `own design 3d/Pruebas de productos/Portacubiertos_Oleaje_M.3mf` (+ `.png`, `.stl`;
antes en `portacubiertos/`, movido a pruebas desde la galería el 10-19)
Origen: **generador propio** (clave `portacubiertos`, perfil `oleaje`), a partir de una
foto de referencia: óvalo con estría fina vertical y dos panzas con cresta en «M».
Desde la v3 tiene 3 compartimentos y la medida del Portacubiertos Torsión.

Los parámetros completos van dentro del .3mf (`Catalogo3D:parametros`). Los que se
salen de la receta `portacubiertos` (v2; la v3 cambia lo que dice su sección):

```json
{"contorno": "superelipse", "ancho": 180, "fondo": 102, "redondeo": 47, "alto": 115,
 "acabado": "ondulado", "onda_amplitud": 0.7, "onda_paso": 3.6,
 "acabado_desvanece": 6, "acabado_cierre": 1.0,
 "perfil": "oleaje", "perfil_intensidad": 0.064, "oleaje_ondas": 2,
 "oleaje_inclinacion": 0.04, "oleaje_giro": 0.5, "oleaje_desfase": 0.8,
 "oleaje_m": 0.23, "oleaje_m_ancho": 0.40,
 "pared": 1.95, "piso": 1.2, "ranuras": 2, "filas": 2,
 "divisor_grosor": 2.0, "divisor_alto": 75, "divisor_forma": "ola", "divisor_ola": 3.0,
 "drenaje_diametro": 0, "base_redondeo": 6, "grano": 0.6, "segmentos": 600}
```

### Parámetro «cresta en M» (`oleaje_m`) — en el motor desde el PR #16 (10-19)

En la foto, la cresta de cada panza sube hacia los extremos y se hunde al centro
del frente y de la espalda, como el borde de arriba de una «M». El perfil
`oleaje` no lo hacía (las panzas dan la vuelta pareja). Se probó con un parche en
una copia temporal de `generadores/nucleo/perfiles.py` (función `oleaje`, dentro de
`angular`, justo después de calcular `fase`):

```python
m_caida = float(p.get("oleaje_m", 0.0))            # antes de def angular
m_ancho = max(0.05, float(p.get("oleaje_m_ancho", 0.35)))
...
        if m_caida > 0.0:
            u = math.cos(theta)
            # Se apaga en la boca y en la base: el labio queda óvalo limpio.
            fase += (m_caida * math.exp(-(u / m_ancho) ** 2)
                     * math.sin(math.pi * min(1.0, max(0.0, z))))
```

más dos `num(...)` en `disenos.py` (`oleaje_m` 0–0.30, `oleaje_m_ancho` 0.10–1.0).
Sin el `sin(πz)` la boca se deformaba vista desde arriba. Pasar de 0.25 dispara el
voladizo (51° con 0.25/0.40): por eso la intensidad del perfil bajó a 0.064.
Integrado al motor con la receta `portacubiertos_oleaje_m` en
[AndreyMartinez/Catalogo3D#16](https://github.com/AndreyMartinez/Catalogo3D/pull/16)
(fusionado a `main`, commit 48067e9). Según esa sesión, la pieza regenerada sale
idéntica al .3mf de la v2.

## Feedback recibido
- 2026-10-18 — «Quiero que creemos este portacubiertos» (foto); antes del 3MF,
  la imagen y la viabilidad.
- 2026-10-18 — «las olas tienen como la parte superior de una M, y es un poquito
  más ovalado» → cresta en M + planta superelipse (exponente ~2.6) en vez de óvalo
  de pista.
- 2026-10-18 — «la pared un tris más gruesa de las divisiones y del borde».
- 2026-10-19 — «con la rápida y optimízala»; «¿se puede reducir los 154 g?».
- 2026-12-31 — «quiero ampliar el tamaño… más alto, ancho y largo» → eligió la opción A.
- 2026-10-19 — «la pared puede ser más alta y dividida en 3, tener este mismo ancho
  y alto» (tarjeta del Portacubiertos_Torsión_3ranuras) → eligió la opción con el
  mismo fondo también.

## Diagnóstico
- **Tiempo con pared 2.2 maciza (perfil normal, 2 vueltas, hilo interior 0.62):**
  21 h 16 m la placa de 2 y 183 mil retracciones. La vuelta interior se parte en
  un triangulito por estría (dibujo de la capa z=60), con relleno de hueco entre
  ellos. Es el mismo fenómeno del portacepillos ([[tiempo-lo-manda-el-numero-de-trazos]]).
  «Sigue el relieve» lo empeoró (32 h) y Arachne con 2 vueltas también (37.7 h y 22 h).
- **Receta rápida:** 1 vuelta + Arachne con los hilos de 0.62 se tocan en el valle
  solo si valle = pared − relieve ≈ 2 × 0.62 → **pared 1.95** con relieve 0.7. Con
  2.2 quedaban dos cáscaras separadas ~0.25 mm en el valle (variante G). Con 1.95 se
  tocan en el valle y quedan huecos dentro de las crestas (patrón aceptado en el
  portacepillos rápido).
- **Drenaje:** quitado por el bug documentado en [portacubiertos-nuevo](portacubiertos-nuevo.md)
  (pared de 0.03 mm donde los agujeros caen en las puntas del óvalo). La foto no
  tiene agujeros.
- **Capa 0.24:** más lenta que 0.20 (24 mil retracciones contra 9 mil). Descartada.
- **Peso:** la palanca real es el piso (2.0 → 1.2 mm ≈ −8 g por pieza). La
  estimación de gramos del motor no sirve para comparar alturas de divisor (salía
  al revés); solo cuenta lo laminado.
- **Costo:** precio_kg 167, paquete «Paquetería» $16.38 (41 % del costo en la v2).
- Voladizo máximo 46.7° (cierra), sin soportes. Plato P2S: 2 piezas en 193 × 240 mm.

## Versiones (CLI Bambu Studio 02.08, P2S, Bambu PLA Basic; por pieza)

| v | pared | piso | divisores | drenaje | perfil | tiempo | peso | costo |
|---|---|---|---|---|---|---|---|---|
| v1 | 2.2 | 2.0 | 2.0 × 88 | 5 mm | 2 vueltas clásico, interior 0.62 | 10 h 38 m | 214.6 g | $52.22 |
| — | 1.95 | 2.0 | 2.0 × 88 | 5 mm | rápida | 3 h 46 m | 152.2 g | $41.79 |
| — | 1.95 | 2.0 | 2.0 × 88 | no | rápida | 3 h 33 m | 154.3 g | $42.14 |
| — | 1.95 | 1.2 | 2.0 × 88 | no | rápida | 3 h 19 m | 145.9 g | $40.75 |
| v2 (2/plato) | 1.95 | 1.2 | 2.0 × 75 | no | rápida | 3 h 19 m | 140.8 g | $39.89 |
| v3 (3/plato, 195.5×78×102, 3 compartimentos) | 1.95 | 1.2 | 2.0 × 100 | no | rápida | 2 h 34 m | 105.1 g | $33.93 |
| v4 (2/plato, escalada en Bambu ×0.916/×1.039/×0.879 → 179.2×81.1×89.6) | 1.79–2.03 | 1.05 | 2.0 × 87.9 | no | rápida | 2 h 20 m | 89.9 g | $31.39 |
| **v5** (3/plato, regenerada 179.3×81.1×89.6) | 1.95 | 1.2 | 2.0 × 87.6 | no | rápida | **2 h 20 m** | **93.7 g** | **$32.02** |
| **v6** (2/plato, 194.1×90.1×100.0) | 1.95 | 1.2 | 2.0 × 98 | no | rápida | **2 h 42 m** | **114.7 g** | **$34.61** |

Perfil rápido (en `project_settings.config` y en `different_settings_to_system`):
`wall_loops` 1, `wall_generator` arachne, `outer/inner_wall_line_width` 0.62,
`filter_out_gap_fill` 0, `resolution` 0.05, `sparse_infill_density` 0 %,
`top_shell_layers` 3, `infill_combination` 1. Base de ajustes: `portacubiertos nuevo.3mf`
(0.20 mm Standard P2S, Bambu PLA Basic, 21 mm³/s).

## 2026-10-19 (v2) — «con la rápida y puedes optimizar la pieza»
Cambios v1 → v2: pared 2.2 → 1.95, receta rápida, sin drenaje, piso 2.0 → 1.2,
divisores 88 → 75 mm (40 mm bajo la boca, como en la foto).
Placa de 2: 21 h 16 m / 429.2 g → **6 h 39 m / 281.6 g**. Por pieza: −7 h 19 m,
−73.8 g, −$12.33. Respaldos: `Portacubiertos_Oleaje_M.3mf.v1.bak` y `.png.v1.bak`
(`.3mf.bak` = la misma v1, primer archivo).

## 2026-10-19 (v3) — «la pared puede ser más alta y dividida en 3, tener este mismo ancho y alto»
Medida del Portacubiertos_Torsión_3ranuras (196.0 × 78.4 × 102.2 por fuera). Se
mostraron dos opciones: A con el fondo actual (195.5 × 113.5 × 102, ~188 g) y B igual
al Torsión. El usuario eligió la B. Cambios v2 → v3: planta 180×102 → 184×66.5
(redondeo 47 → 30, mismo exponente de superelipse), alto 115 → 102, `ranuras` 2 → 3 y
`filas` 2 → 1, divisores 75 → 100 mm (2 mm bajo la boca). `perfil_intensidad`
0.064 → 0.055 porque las mismas panzas en menos altura subían el voladizo a 51°;
queda en 46.5°. Plato: 3 piezas en 195.5 × 248 mm (separación 7 mm).
Placa: 2 piezas en 6 h 39 m / 281.6 g → **3 piezas en 7 h 42 m / 315.2 g**. Por
pieza: −45 m, −35.7 g, −$5.96. Respaldos: `.3mf.v2.bak` y `.png.v2.bak`.
Parámetros que cambian respecto de la v2:
`{"ancho": 184, "fondo": 66.5, "redondeo": 30, "alto": 102, "perfil_intensidad": 0.055,
"ranuras": 3, "filas": 1, "divisor_alto": 100}`.

## 2026-10-25 (v4, ajuste del usuario en Bambu) — medidas en MercadoLibre
El usuario escaló la v3 a mano en Bambu Studio (sin regenerar): x 0.9164, y 1.0391,
z 0.8785, 2 piezas por plato. Por fuera queda **179.2 × 81.1 × 89.6 mm** (antes
195.5 × 78 × 102). Al escalar en Bambu también se escalan pared, piso y divisores (la pared
de 1.95 queda ~1.8 de frente y ~2.0 de fondo): ya no coincide con la receta rápida
de 1.95. No hay `.v3.bak` (el archivo se sobrescribió desde Bambu); la v3 se reconstruye
con los parámetros de arriba.

Publicación **MLM3674350731** «Organizador De Cubiertos Olas Más Obsequios Negro»
($209, flex/xd_drop_off): Ancho 8 → **17.9 cm**, Profundidad 8 → **8.1 cm**, Altura 10 →
**9 cm** por API (PUT 200, verificado). El ancho de 8 cm era un error previo de la ficha.
Paquete sin cambio (20 × 16 × 11, 198 g).

Medido el 10-26: el escalado disparejo dejó la pared en 1.79 (puntas) – 2.03
(frente) y el voladizo en **50.3°** (p99.9 por área; 256 mm² arriba de 45°, la v3
tenía 75 mm²). CLI: placa de 2 en 4 h 39 m / 179.8 g. Respaldo: `.3mf.v4.bak` y
`.png.v4.bak`.

## 2026-10-26 (v5) — «optimizar y ver si llegan a caber 3»
Regenerada con el generador a la medida exterior de la v4 (las medidas de ML no
cambian). Cambios respecto de la v3: `ancho` 184 → 169.4, `fondo` 66.5 → 71.2,
`alto` 102 → 89.6, `divisor_alto` 100 → 87.6, `perfil_intensidad` 0.055 → 0.050
(0.055 daba 47.3° y aviso de soporte; 0.045 daba 41.6° pero panzas más tenues).
Pared 1.95 pareja, voladizo **44.8°** (39 mm² arriba de 45°).
Plato: silueta 179.3×81.05 (97.6 % convexa: encimar no ahorra); 3 en fila con
5 mm entre panzas y 1.4 mm al borde; en la primera capa la huella es 4.85 mm más
angosta por lado → 14.7 mm entre bases y 6.3 al borde. Sin borde en el laminado.
CLI: **3 piezas en 6 h 59 m / 281.0 g** (v4: 2 en 4 h 39 m / 179.8 g). Por pieza el
tiempo queda igual (2 h 20 m) y +3.8 g (+$0.63) por la pared pareja; la ganancia es
una corrida de 3 en vez de 2 (un cambio de placa menos cada 3 piezas).
Miniatura y `.stl` del catálogo regenerados.

## 2026-12-31 (v6) — «ampliar el tamaño de este producto, más alto, ancho y largo»
Regenerada con el generador (misma pared, piso y grosor de divisor). Cambios v5 → v6: `ancho` 169.4 → 183.5,
`fondo` 71.2 → 79.5, `alto` 89.6 → 100, `divisor_alto` 87.6 → 98, `redondeo` 30 → 33.5. Exterior
179.3×81.1×89.6 → **194.1×90.1×100.0 mm**; compartimento 51.2 → 55.7 mm. Malla cerrada, 362,864 triángulos;
voladizo p99.9 44.0° → 43.2°. Precheck visto y aprobado. Descartada la B (194.1×100.6×106.0, ≈129 g):
deja 4 mm a lo alto de la caja 20×16×11.

| CLI Bambu 02.09 (`--slice 1`, misma corrida) | v5 | **v6** |
|---|---|---|
| Plato | 3 piezas · 7 h 07 · 281.05 g | **2 piezas · 5 h 25 · 229.47 g** |
| Por pieza | 2 h 22 · 93.7 g | **2 h 42 · 114.7 g** |
| Costo (180 $/kg + $13.96) | $30.83 | **$34.61** |

Los $32.02 de la v5 en la tabla de arriba son con precios anteriores. Caben 2 por plato: con 3, el fondo
no puede pasar de ~84 mm. Perfil sin tocar; centros en Y 74 y 182 (18 mm entre piezas). El `.3mf` trae el
`slice_info.config` del laminado CLI: 229.47 g es el plato de 2, no una pieza.
Respaldos: `.3mf.v5.bak`, `.png.v5.bak`, `.stl.v5.bak`.

**Plataformas (SR-PU-005 Portacubiertos Olas, confirmada por fotos): 19.4 × 9 × 10 cm**, releídas.
- ML MLM3674350731 y MLM6563382316 (pausadas, sin stock): WIDTH/DEPTH/HEIGHT; la descripción no trae medidas.
- Amazon 5Z-W3LH-N087: `item_depth_width_height` (decía 19.6×7.8×10.2, la v3). ACCEPTED, 0 problemas.
- Shopify 10442322936024: **sin revisar**, el conector está apagado en la oficina.
- Respaldo: `~/.catalogo3d/respaldo_medidas_SR-PU-005_2026-12-31.json`. Caja 20×16×11 sin cambio.

## Pendiente / conocido y no resuelto
- Amazon declara 450 g de pieza y 198 g de paquete; con la v6 (114.7 g) hay que corregir ambos.
- Revisar las medidas en Shopify.
- Imprimir la v6: confirmar que la pared sale maciza en los valles (no dos
  cáscaras), que el voladizo de ~43° bajo la panza de arriba no se cae, que la
  estría se ve como en la foto y que los cubiertos caben en los compartimentos
  angostos (~55 mm en la cintura).
- La receta `portacubiertos_oleaje_m` del motor es la v2 (la heredan los organizadores de baño y fregadero); si la v6 se queda,
  actualizarla (y el snapshot `RECETAS` de `pruebas.py`).
- `crear.py --help` truena con `KeyError: 'opciones'` (bug del listado de parámetros).
- Lo que queda de tiempo es pared exterior (5.9 h de las 7.6 h de la placa), frenada
  por el tope de 21 mm³/s del filamento. No se subió.
- Si hace falta rascar peso: divisores 2.0 → 1.6 mm (~−8 g, va contra lo que pidió
  el usuario).
