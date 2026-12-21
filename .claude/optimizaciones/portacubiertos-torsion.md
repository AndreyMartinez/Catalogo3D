# Portacubiertos_Torsión_3ranuras

Archivo: `own design 3d/portacubiertos/Portacubiertos_Torsión_3ranuras.3mf`
Origen: **generador propio** (`generadores/`), diseño "libre" (no una receta fija de
`DISENOS` — se armó a mano desde la pestaña Crear/Idea con parámetros custom:
contorno óvalo, acabado torsión, perfil barril, 3 ranuras, drenaje).
Backup del original en `Portacubiertos_Torsión_3ranuras.3mf.bak`.
A diferencia de las demás piezas del registro, esta NO se edita hackeando el .3mf
— se regenera con `python3 generadores/crear.py libre --param valor ...` (ver
skill, sección 1: "si viene de `generadores/`, usar `crear.py`").

## Feedback recibido
- 2026-09-21 — Entre las curvas del acabado queda como "hilos" que no dan un
  toque liso. Reducir un poco el tamaño para bajar el gramaje, y aplicarle todos
  los ajustes de calidad.

- 2026-09-24 — (con foto de la impresión real, negro) Siguen saliendo hilos/rebabas
  sueltos a lo largo de las crestas de la torsión, se ve sucio de los lados. Además:
  optimizar tiempo de impresión sin perder calidad, y que quepan 3 en la bandeja
  sin perder mucho tamaño.

## Diagnóstico
- Parámetros originales (extraídos de la metadata `Catalogo3D:parametros`
  embebida en el propio .3mf — el generador la guarda siempre):
  ancho 177, fondo 76, alto 112, `onda_amplitud=1.2`, `pared=2.0`.
- **La causa de los "hilos" está documentada en el propio código** (`cuerpo.py`
  línea ~200): el motor limita `onda_amplitud` a `(pared - 0.8) / hunde` porque
  por debajo de 0.8mm de pared en el valle de la estría "el laminador no mete dos
  hilos ahí" — literalmente el mismo término que usó el usuario. Con pared=2.0 y
  onda_amplitud=1.2, el valle quedaba EXACTO en el mínimo de 0.8mm — al filo del
  límite, no técnicamente "recortado" (no disparó el aviso automático) pero sin
  ningún margen, lo que explica el acabado marginal reportado.
- Reproducido con `crear.py libre` y los parámetros originales: 218.1×95.1×112.2mm,
  206g, sin avisos (porque no está literalmente clippeado, solo al límite).

- 2026-09-24 — **Causa real de los hilos (la de 09-21 era solo parte):** la cara
  interior de la pared era lisa y la exterior ondulada, así que el espesor oscilaba
  entre ~1.25 y ~2.75 mm a lo largo de cada estría. Con 2 perímetros (0.84 mm) el
  laminador pasa de "2 hilos" a "2 hilos + relleno/gap fill" en cada cresta: por eso
  las rebabas siguen la diagonal de las crestas de la torsión. Sobrevoladizo NO es
  la causa (máx. 33° respecto a la vertical en las caras laterales).
- 2026-09-24 — Tiempo (rebanado real por CLI de Bambu Studio con perfil P2S + PLA
  Basic P2S): la pieza vieja (169 g, 0.20 mm, 2 perímetros, 15%) = **5.27 h**, con
  Gap infill 0.78 h, Travel 1.6 h. Los 632k triángulos con facetas de 0.5 mm no
  frenan tanto como parecía una vez cargado el filamento correcto (sin filamento
  el CLI asume 2 mm³/s y da 16-20 h: NO usar esos números).

## Cambios aplicados
- 2026-09-21: `onda_amplitud` 1.2→**0.75mm** — deja el valle en ~1.25mm de pared en
  vez de exactamente 0.8mm (el mínimo absoluto), con margen real. Verificado con
  `crear.py`: ya no aparece ningún aviso de relieve recortado.
- 2026-09-21: tamaño reducido ~10% en las 3 dimensiones (ancho 177→160,
  fondo 76→69, alto 112→102) — de 218.1×95.1×112.2mm a **195.4×85.7×102.2mm**.
- 2026-09-21: calidad — `grano` 0.6→0.4 pedido (el motor lo relajó solo a 0.5mm
  por presupuesto de malla, avisó y sugirió subir `onda_paso` o bajar
  `torsion_vueltas` si se ve escalonado — a 0.5mm no se ve escalonado en el
  render, se dejó así), `segmentos` 480→600, `capas` 64→80.
- Archivo regenerado completo (.3mf + .stl + .png) en el mismo lugar con
  `crear.py`, reemplazando el original (con backup).

- 2026-09-24 (generador): parámetro nuevo `pared_forma` ("lisa" | "sigue", por
  defecto "lisa", no cambia ninguna receta existente) en `disenos.py` +
  `nucleo/cuerpo.py`: con "sigue" la cara interior copia el relieve
  (`anillo_int`/`aro_i` restan `acabado(s,z)` al desplazamiento) y el plano medio
  para divisores pasa a `-pared/2`. Pruebas del generador: 89/89 OK.
- 2026-09-24 (pieza): `pared_forma=sigue`, `pared` 2.0→**1.7** (= 4 perímetros de
  0.42, sin relleno dentro de la pared), `fondo` 69→**63** (eje Y 85.7→78.4 mm; ancho
  y alto intactos: 196.0×78.4×102.2 mm) para que quepan 3 en Y. Peso del generador
  169→**147 g** por pieza.
- 2026-09-24 (3 copias): un solo objeto, 3 `<item>` con transform, apilados en Y con 7 mm
  entre sí (centros Y 42.6/128/213.4, márgenes ~3.4 mm), X centrado en 128. Malla
  recentrada en el origen (estilo Bambu) + `Metadata/model_settings.config` con 3
  `model_instance`. Verificado con el propio rebanador (CLI, `--arrange 0`): las 3
  caen en un solo plato P2S (256×256), 11.1 h en total. El arrange automático de
  Bambu las acomoda con 1 mm de hueco, así que sobra aire.
- 2026-09-24 (perfil P2S embebido, `Metadata/project_settings.config`, base "0.16mm
  Standard @BBL P2S"): `layer_height` 0.16, `wall_loops` 4, `sparse_infill_density`
  5%, `bottom_shell_layers` 8, `top_shell_layers` 5, `enable_support` 0 (voladizo máx
  33°), `ironing_type` no, `seam_position` back, `resolution` 0.02, `enable_prime_tower`
  0 (una sola tinta; con la torre activada el arrange de Bambu reservaba espacio).
  Todas en `different_settings_to_system` (Tropiezo #1). Ojo: copiar SOLO los ids de
  preset no basta — hay que volcar también las llaves de impresora/proceso
  (`printable_area`, etc.) o Bambu se queda con el plato de 180 mm de la A1 mini.
- Respaldos: `.3mf.bak` (206 g original), `.3mf.v2.bak` (169 g de la sesión 09-21).

## Resultado real
- 2026-09-24 (rebanado por CLI, 1 pieza): 0.16 mm → **3.69 h** (vs 5.27 h la vieja,
  −30 %); 0.20 mm → 2.99 h; 0.24 mm → 2.71 h. Se dejó 0.16 por calidad de la
  torsión. Las 3 en un plato: ~11.1 h.
- Del propio generador (esto SÍ es el número real, no un estimado — el motor de
  `cuerpo.py` calcula el volumen exacto de la malla, a diferencia de las piezas
  compradas donde solo Bambu Studio rebanando da el número real):
  206g → **169g** (−18%), 605,444 → 621,200 triángulos (más resolución pese a
  pesar menos).
- (09-21) Falta que el usuario abra el nuevo archivo en Bambu Studio, rebane, e imprima
  para confirmar que el acabado ya no muestra "hilos" en la práctica — el ajuste
  resuelve la causa documentada en el código, pero no hay una impresión física
  todavía que lo confirme.

## Pendiente / conocido y no resuelto
- Ninguno de los "3 tropiezos" de piezas compradas aplica aquí (no hay
  `project_settings.config` ni transforms que tocar — el generador propio no
  tiene esos problemas). Si en el futuro se quiere ajustar el perfil de
  impresión de Bambu Studio para esta pieza (paredes, relleno, etc.), eso sí
  sigue las reglas normales del skill una vez que el usuario la abra y guarde en
  Bambu Studio por primera vez.
- 2026-09-24: falta imprimir y ver la foto del resultado — que el espesor parejo
  elimine las rebabas es el diagnóstico más sólido, pero no está confirmado
  físicamente. Si persisten, probar `wall_generator` classic y/o bajar `outer_wall_speed`.
- Si el gramaje real de Bambu (tras Rebanar) se aleja de 147 g por pieza, es por el
  gap infill; el CLI no reporta peso (sale 0.00).
- El catálogo ahora verá 3 piezas por archivo: el gramaje por pieza = total / 3.

## 2026-11-24 (v4) — "me están quedando como hilos sueltos o salidos por dentro y por fuera … y que se sienta un poquito más pesadita"

**Qué había (v3):** el usuario la reescaló a mano en Bambu el 10-26 (×0.950 / ×0.973 / ×0.872 →
186×76×89 mm) y al guardar se perdió el perfil embebido de 09-24: quedó «0.20mm Standard @BBL P2S»
puro (2 perímetros clásicos, 15 % grid, costura alineada, 220 °C) y **sin**
`different_settings_to_system`. La pared (1.7 × escala ≈ 1.6 mm) no cabía en 2 hilos: el hueco
del medio se llenaba con relleno disperso + relleno de hueco (17 min por plato) → tramitos y saltos
que dejan hilos, y la pared iba medio hueca (113 g laminados contra 125 g de pared llena).

**Cambios v3 → v4:**
- Malla regenerada con el generador a la medida del escalado (no estirada): `ancho` 152, `fondo`
  61.3, `alto` 89, `divisor_alto` 88.5, `onda_paso` 16.07 (= 16.92 × 0.95), **`pared` 1.7 → 1.9**
  (`pared_forma` sigue); 186.4×76.3×89.2 mm, cerrada, 512k triángulos. Precheck aprobado.
- Perfil (todas en `different_settings_to_system`): `wall_generator` classic → **arachne**,
  `wall_loops` 2 → **4** (pared llena, sin relleno ni relleno de hueco), `bottom_shell_layers`
  3 → 5 (piso de 2 mm macizo), `seam_position` aligned → back, `reduce_crossing_wall` 0 → **1**
  (los saltos van por dentro de la pared, no cruzan el compartimento), `resolution` 0.012 → 0.05,
  `nozzle_temperature` 220 → **210**.
- 3 por plato, mismas posiciones Y (44.9 / 128 / 211.1, 6.8 mm entre piezas).

| CLI Bambu, plato de 3 | v3 | v4 |
|---|---|---|
| Tiempo del plato | 6 h 32 | 7 h 41 |
| Por pieza | 2 h 11 · 113.0 g | **2 h 34 · 129.3 g** |
| Costo por pieza (180 $/kg + $13.96) | $34.30 | **$37.23** |
| Relleno de hueco | 17 min | 0 min |
| Retracciones del plato | 9 864 | 11 740 |

Variantes probadas: sin `reduce_crossing_wall` 7 h 11 (los saltos vuelven a cruzar el aire);
`wall_loops` 3 da lo mismo que 4 (Arachne reparte igual). Se quedó la de 7 h 41.
`peso_g` de la tarjeta en `.catalogo3d_mercadolibre.json` 112 → 129.3.
Respaldos: `.3mf.v3.bak`, `.png.v3.bak`.

**Pendiente:** imprimir y ver si quedan hilos. Si sí: secar el filamento (50 °C 6–8 h), luego
`retraction_length` 0.8 → 1.0. Si se vuelve a escalar a mano, regenerar con el generador.

## 2026-11-25 (v5) — "quiero que las paredes sean lisas bonitas, y que no se le salgan hilos"

**Feedback:** fotos de la impresión en negro: franja vertical de pelitos a media cara larga
(por fuera) y algunos en el canto. El usuario no sabía si había impreso la v4; el archivo del
catálogo sí era la v4 (guardado 11-24 15:58), y la franja cae justo donde la v4 pone la
costura `back`, así que lo más probable es que fuera la v4.

**Diagnóstico** (G-code de la v4 por CLI, `hilos.py` en el scratchpad de la sesión: mide cada
salto contra el polígono de la pared exterior de su capa, con arcos G2/G3):
- Dentro de cada pieza, limpio: los únicos cruces de compartimento son en el piso (z < 10).
- **Entre piezas, no:** con 3 por plato, en cada una de las 446 capas la boquilla termina la
  pieza en la *pared de afuera* (1,301 de 1,338 saltos) y brinca 160–240 mm a la siguiente.
  Cada despegue desde la cara visible deja un pelito; apilados en el mismo punto (costura
  back = centro de la cara larga de atrás) forman la franja.
- Imprimir por objeto no se puede: 89 mm de alto contra `extruder_clearance_height_to_rod`
  32.5 de la P2S.

**Cambios v4 → v5** (solo perfil, malla y `model_settings.config` idénticos; todas en
`different_settings_to_system`):
- `wall_sequence` inner wall/outer wall → **inner-outer-inner wall**: cada pieza termina en
  una pared interior y el salto sale desde dentro del grosor. Despegues desde la pared de
  afuera: 1,301 → **2**.
- `seam_slope_type` none → **external** + `override_filament_scarf_seam_setting` 1 (costura
  en rampa; verificado: 212k extrusiones con Z variable en el G-code).

| CLI Bambu, plato de 3 | v4 | B (solo orden) | **v5 = D** (orden + rampa) |
|---|---|---|---|
| Tiempo del plato | 7 h 41 | 7 h 49 | **7 h 58** |
| Por pieza | 2 h 34 · 129.3 g | 2 h 36 · 129.3 g | **2 h 39 · 129.3 g** |
| Costo por pieza (180 $/kg + $13.96) | $37.23 | $37.23 | **$37.23** |
| Despegues desde la cara de afuera | 1,301 | 2 | 2 |

Probado y descartado: z-hop 0.8 en espiral (C) no cambia dónde despega y suma 20 min más.
Respaldos: `.3mf.v4.bak`, `.png.v4.bak` (miniatura igual: la forma no cambió).

**Pendiente:** imprimir y mandar foto. Si quedan pelitos *repartidos* (no en franja):
filamento húmedo → secar 50 °C 6–8 h; después `retraction_length` 0.8 → 1.0.

## 2026-12-21 (v6) — "que sea un poquito más ancho, lo veo como muy delgado"

**Qué se cambió:** solo el fondo. `fondo` 61.3 → **67** en el generador (`crear.generar("libre", …)`
con los mismos parámetros embebidos de la v5); largo y alto intactos. Exterior 186.4×76.3×89.2 →
**185.6×83.2×89.2 mm** (+7 mm de fondo, ~+9 %). Malla cerrada, 534,608 triángulos, el mismo aviso de
grano 0.5 mm que la v5. Se descartó la opción B (`fondo` 72 → 89.3 mm) porque deja solo 2 por plato.
Precheck y comparación vistos y aprobados por el usuario.

**Armado:** el `.3mf` de la v5 como plantilla. Se cambió la malla (recentrada en el origen), los
parámetros embebidos, `face_count` y las posiciones Y de las 3 copias en `3dmodel.model` y
`model_settings.config`: centros en 43.19 / 128 / 212.81, con 1.57 mm entre piezas y a los bordes
(3 × 83.2 = 249.7 de 256). Perfil v5 sin tocar (`project_settings.config` idéntico). Miniatura del
plato = render del generador.

| CLI Bambu, plato de 3 (`--slice 1`, perfil embebido) | v5 | **v6** |
|---|---|---|
| Tiempo del plato (modelo) | 7 h 58 | **8 h 22** |
| Por pieza | 2 h 39 · 129.3 g | **2 h 47 · 134.4 g** |
| Costo por pieza (180 $/kg + $13.96) | $37.23 | **$38.15** |

La v5 se volvió a laminar en la misma corrida y dio exacto 7 h 58 y 387.88 g por plato, así que la
comparación es directa. `peso_g` de la tarjeta 129.3 → 134.4.
Respaldos: `.3mf.v5.bak`, `.png.v5.bak`, `.stl.v5.bak`.

**Plataformas (§5½):** no hay nada que cambiar. La pieza no está en `multicanal/catalogo.json` y
ninguna de las 43 publicaciones de ML tiene sus medidas. El «Portacubiertos Acanalado 3
Compartimentos» (SR-PU-001, 16.8×7.6×9.9) es otra pieza, de canales rectos. Si se publica, usar
18.6×8.3×8.9 cm.

**Pendiente:** imprimir la v6 y ver que las 3 no se toquen en el plato (1.57 mm de hueco en la
panza del barril).
