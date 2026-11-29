# Loop_Remote_Control_Holder_by_Pork_3D(2)

Archivo: `own design 3d/Porta controles/Loop_Remote_Control_Holder_by_Pork_3D(2).3mf`
Origen: comprado — Pork3D (Pork3D.com), "Loop Remote Control Holder". Backup del
original (2 piezas, 116 g c/u): `...(2).3mf.bak`. Diseño en cuña (anillo extruido en Z,
78.8 mm de alto, huella 192.7×81.1 mm), 4 ranuras en la pared inclinada, mismo mesh
(`object_5.model`) para ambas piezas, escala 0.8759, ya con perfil P2S y plato 256.

## Feedback recibido
- 2026-09-24 — Aplicar las mismas optimizaciones de espacio para que quepan 3,
  agujeros (ranuras) un poco más grandes, e imprimir un poco más rápido sin perder
  calidad.

## Diagnóstico
- Las 2 piezas originales ocupaban 163 mm de Y (huella apilada 81.1 c/u, hueco de ~1 mm);
  3 apiladas serían ~245 mm + huecos: no cabía con margen seguro.
- La huella es una **cuña** (45 mm de alto a la izquierda, 81 a la derecha): girando una
  copia 180° su borde inclinado encaja contra el de la otra (pitch ~57 mm en vez de 81).
- 4 ranuras de 22.2×57.4 mm (mundo) en la pared inclinada (12.8°), paso 36.4 mm, costillas
  de 14.2 mm. Las paredes son ~10 mm de espesor (relleno importa mucho); en los extremos
  de cada ranura hay un labio biselado de 10 mm de profundidad.
- Tiempo/peso reales de la cinta original (rebanado CLI con P2S + Generic PLA P2S, coincide
  con la predicción guardada 6.63 h): **6.52 h las 2 piezas** (3.26 h c/u); sparse infill
  (crosshatch 12%) = 2.35 h, paredes 3.0 h, travel 0.63 h.
- El `Metadata/layer_heights_profile.txt` traía un perfil adaptativo viejo (0.08–0.2 mm,
  para z 0–90, sobrante de otra orientación) que no se aplicaba (394 capas a 0.2); se quitó
  para que no pueda activarse por error.

## Cambios aplicados
- 2026-09-24 (geometría, boolean con manifold3d en el marco del mesh): 4 cortadores
  redondeados (r=2) con ranura **+3.0 mm de ancho (25.2 mm) y +3.6 mm de alto (61.0 mm)**
  cada una; costillas 14.2→11.2 mm; profundidad de corte -3…12 mm respecto a la cara
  exterior (a menos de ~10 mm deja un resto del labio y produce rebabas finas). Malla
  resultante watertight/winding OK, volumen −3.5% (380.4→366.9 cm³ mesh).
- 2026-09-24 (layout): 3 `<item objectid="2">` del mismo objeto (se eliminó el objeto 3,
  duplicado; `model_settings.config` con 3 `model_instance` y 3 `assemble_item`, mismos ids
  que `3dmodel.model`). Copia A abajo (rot 0), copia B **girada 180° sobre Z** encajada en
  su borde inclinado (hueco mínimo 7.6 mm), copia A' encima (hueco plano 10 mm), X=128.
  Centros Y 53.3 / 111.8 / 202.8, huella total 230.6 mm de 256 (márgenes ~12.7 mm).
  Verificado con distancia raster (0.25 mm) y con el propio rebanador (CLI, `--arrange 0`):
  las 3 en un plato.
- 2026-09-24 (velocidad, `project_settings.config`): `sparse_infill_pattern`
  crosshatch→**adaptivecubic**, `sparse_infill_density` 12%→**10%** (ya en
  `different_settings_to_system`). Sin cambios a capas (0.2), paredes (2), velocidades ni
  costura → la superficie exterior es idéntica.
  - Comparativa por pieza (CLI): original 3.26 h / 116 g → nuevo **2.67 h / ~100 g**
    (−18% tiempo, −14% peso). Las 3 juntas: **8.0 h**, ~299 g (peso estimado sumando E del
    gcode ×1.108 de calibración contra los 232.89 g reales de la cinta original).
  - Descartados: `lightning` 10% (1.97 h/pieza, ~71 g) por dejar las paredes de 10 mm casi
    huecas; `grid` 10% (2.87 h) y `grid` 8% (2.75 h) ahorran menos que adaptive cubic;
    subir a 4 perímetros (12.4 h) es más lento.
- Se quitaron `Metadata/plate_1.gcode`/`.md5` (rebanado viejo de otra geometría — evita
  mandar a imprimir un gcode desactualizado) y se regeneró `plate_1.png` (la tarjeta del
  catálogo). `slice_info.config` quedó con el peso viejo (232.89 g, 2 piezas) hasta que
  el usuario vuelva a rebanar y guardar.

## Resultado real (pendiente)
- Falta que el usuario abra, rebane y confirme: tiempo (~8.0 h predicho), gramaje (~300 g
  las 3) y que las ranuras nuevas se vean bien.

## Pendiente / conocido y no resuelto
- Al rebanar el 3-piezas el CLI imprime 2 líneas `ZFiller: encounter idx from clip` (aparece
  también con la malla original en este layout, solo con las 3 copias; no afecta el resultado
  "Success"). Probablemente solapamiento de brim (auto_brim 5 mm) — inofensivo.
- El filamento del proyecto es Generic PLA (12 mm³/s máx); con Bambu PLA Basic (21 mm³/s)
  saldría más rápido, pero no se cambió por no saber qué carrete usa el usuario.
- CLI de Bambu Studio: para rebanar un .3mf generado/editado a mano hay que pasar
  `--load-settings "<maquina aplanada>;<proceso>"` con la máquina **resuelta** (con
  `printable_area` heredado del padre) y `--load-filaments`, si no usa un plato de 180-200 mm
  y un filamento de 2 mm³/s (tiempos absurdos de 16-20 h). Ver [portacubiertos-torsion.md].

## 2026-11-29 (v2) — «tiene quejas de que es muy pequeño… que sea más grande»

Publicación: familia ML 7340756797742224 (MLM5768399154 y MLM6171331422 negro, MLM6052014100
gris, MLM6087773774 morado; 100 vendidos, 4.3★). Única queja escrita: 1★ del 10-08 «está
diseñado solo para controles delgados»; además un 2★ y dos 4★ sin texto.

**Diagnóstico.** Ranuras de 25.2 × 61 mm (la v1 ya les había sumado +3 × 3.6): un control de
decodificador o de aire acondicionado mide 28–32 mm de grueso en la zona de las pilas. El
largo (193 mm) no puede crecer: la caja es de 20 × 16 × 11. Sí sobra fondo y alto.

**Decisión del usuario:** 3 ranuras grandes en el mismo largo (no 4), 37 × 72 mm, sin pedir
medidas de controles; editar la misma publicación.

**Cambios** (malla nueva con manifold3d sobre la original; script en el scratchpad de la sesión):
- Fondo (Z de impresión) +11 mm cortando a la mitad, donde la pieza es extrusión pura:
  78.8 → **89.8 mm**. Pieza en uso **193 × 90 × 81 mm**.
- Pared inclinada (12.81°, 10.05 mm de grueso): las 4 ranuras se rellenan barriendo el perfil
  de una costilla a lo largo de la pendiente, y se cortan **3 ranuras de 37.3 mm** (u 61–98.3,
  109.5–146.9, 158.1–195.4) con costillas de 11.2, el mismo labio (8.91 mm recto + chaflán
  45° por dentro) y esquinas r 2. Por fuera miden 37.3 × 72.0 mm.
- Piso: se quitan los 4 escalones y se rehace la canaleta (perfil de x=140) con **3 escalones**
  alineados a las ranuras: el filo derecho de cada ranura por dentro es la pared del escalón
  siguiente, la rampa va de −14.5 a −3.5 mm de ese filo y sube a 25.5 (igual que la v1),
  recortados por la envolvente del escalón original (x=82). Bolsas de 33–34 mm.
- La primera y la última ranura cortan 0.6 mm de más hacia la curva: con el corte justo
  quedaba una aleta de 0.4 mm entre el relleno y la pared vieja.
- Mismo plato de 3 (la planta en XY no cambia); miniatura nueva.

**Aviso de Bambu «floating cantilever».** Sale en cualquier versión con ranuras de 37 mm y no
en la v1 ni en la v2 sin ranuras (se probaron: puente de 21 y 15 mm con esquinas a 45°,
chaflán de 45° por todo el grueso, esquinas a 45°; todas siguen avisando, capa 405 ≈ 81 mm =
cierre de la ranura). En el G-code el cierre sale como `Bridge` + overhang wall + floating
vertical shell, igual que la v1 (que cierra con puente de 23 mm). Se dejó el labio original.
**Revisar en la primera impresión** que el cierre de las ranuras (la punta de arriba en el
plato) no cuelgue.

| CLI Bambu, plato de 3 | v1 | **v2** |
|---|---|---|
| Tiempo del plato | 8 h 07 | **8 h 33** |
| Por pieza | 2 h 42 · 97.9 g | **2 h 51 · 106.4 g** |
| Costo (180 $/kg + $13.96) | $31.58 | **$33.11** (+$1.53) |
| Ranura | 25.2 × 61 mm (×4) | **37.3 × 72 mm (×3)** |
| Medidas en uso | 193 × 79 × 81 | **193 × 90 × 81** |

Respaldos: `…(2).3mf.v1.bak`, `…(2).png.v1.bak` (el `.bak` sin número sigue siendo el de
fábrica). Respaldo de la publicación: `~/.catalogo3d/respaldo_loop_2026-11-29.json`.

**Publicación (11-29, por API, las 4 variantes):** medidas 19.3 × 9 × 8.1 cm (paquete sigue
20 × 16 × 11); descripción nueva «PARA CONTROLES GRANDES» con «3 espacios de 3.7 x 7.2 cm: caben
controles de hasta 3.3 cm de grueso y 7 cm de ancho» (corrige la gris, que decía 4 espacios, y la
morada, que solo decía «Powered by MakerWorld»); 5 fotos 1200×1200: render negro (principal),
foto de medidas rotulada, y sala / mueble / acercamiento de Gemini con 3 ranuras. Título sin
tocar. **Mismo día, a pedido del usuario** («nada de medidas, fotos de alta calidad con Gemini»):
se cambiaron por 6 fotos de Gemini Pro (`--modelo gemini-3-pro-image --tam 2K`, 2048² → 1200²):
estudio vacía, estudio con 3 controles, mueble de TV, sala, buró y mano metiendo un control. El PUT seguido a dos publicaciones del mismo user product da 409: reintentar con pausa.

**Pendiente:** imprimir la v2 (los pedidos desde el depósito ya deben salir así), meter un
control grueso de verdad, revisar el cierre de las ranuras y, si se quiere, sumar una foto real impresa.
