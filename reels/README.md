# Reels (Clips de MercadoLibre e Instagram)

`reel_ml.py` monta el clip: toma de video + textos con «pop» + sello de Arepo en la esquina.
Reglas de ML en su docstring (vertical, sin precio ni envío, logo chico, 10–60 s).

## Tomas con Google Flow (desde 2026-12-14)

1. **Medidas reales primero.** Sacar dimensiones del `.3mf` del catálogo (parámetros embebidos
   o `precheck.leer`) y renderizar en negro con `nucleo.render` (vista 3/4). No partir solo de la
   foto de ML: varias publicaciones tienen fotos que ya no coinciden con la pieza.
2. Si la foto de ML coincide con la pieza, se anima directo; si no, foto realista en Flow
   (Nano Banana, 9:16) con el render como referencia y las medidas en cm en el prompt.
3. Animar 11 s (Omni 1.2 Flash, 720p, 9:16: 36 puntos). En el prompt: el contenido que de verdad
   cabe (ver `.claude/optimizaciones/<pieza>.md`) y escala con objetos conocidos.
4. Revisar fotogramas cada ~1.5 s contra el render. Flow a veces mete un fundido doble: se corta
   (ej. bandeja: 0–9.1 s + 9.6–11 s, queda ≥ 10 s para ML).
5. Guion en `guiones/`, montaje con `reel_ml.py` y versión `_ML` a ~4 Mbps.
6. Para subir por el navegador (Clips e Instagram) el archivo debe pesar < 3.8 MB: 2 pasadas a
   ~2.3 Mbps. En Instagram: recorte 9:16 y **etiqueta de IA activada** (obligatoria).

| Pieza | Guion | Clip ML | Instagram |
|---|---|---|---|
| Portacontroles Tejido v2 | `portacontroles_tejido.json` | 12-14 en revisión | 12-14 |
| Portacepillos Trenzado v2 | `portacepillos_trenzado.json` | 12-14 en revisión | 12-14 |
| Bandeja recibidor con florero | `bandeja_florero.json` | 12-14 en revisión | 12-14 |
| Regla del 3 (floreros + gato, educativo) | `regla_del_3.json` | — (solo Instagram) | programado 12-21 20:00 |
| Portacontroles aros «Regalos Sorpresa» v3 | `portacontroles_aros.json` | 12-16 en revisión (borrar #Kb6kI3 al publicarse) | — |
| Portacepillos Flor Doble gris (negro → gris) v4 | `portacepillos_flor_gris.json` | 12-16 en revisión (MLM6781534854, en las dos variantes) | — |

**Aros (MLM5325516982):** `portacontroles02.3mf` no es la pieza que se vende (tapa y base planas más
anchas); fotos y toma salen de la foto real de ML: 8 aros redondos iguales, sin borde arriba.

### Cambios de Flow (2026-12-16)

- Flow ahora es un agente por proyecto (`flow.google.com`): las referencias se suben con «+ → Subir», se agregan a la petición y se pide en lenguaje natural. El formato (9:16) se fija en Ajustes → valores predeterminados de imagen y de video.
- Foto con Nano Banana 3 a 2K. Animar desde el visor de la imagen: Omni 1.2 Flash 720p **8 s = 24 puntos**.
- Flow tiende a encoger o agrandar piezas: pedir la corrección con las medidas en cm («el gato mide lo mismo que el florero grande») funcionó a la primera.
- Reel educativo antes/después: foto fija con zoom (antes) → animación (después) → foto fija con zoom hacia afuera (cierre). 16 s.
- Con primer y último cuadro (interpolación) Omni acepta de 3 a 10 s: **10 s = 30 puntos**.
- Si el primer y el último cuadro tienen encuadres distintos, Omni mete un fundido con imagen doble. Para una acción continua: los dos cuadros con el **mismo encuadre** y «cámara totalmente fija». Para pasar a un plano cerrado: acercamiento digital calibrado (medir la caja del producto en las dos tomas) + fundido de 0.3 s.
- Omni duplica objetos cuando la mano recoge varias cosas («un tubo de pasta de más»): pedir «cada objeto que se recoge desaparece, ninguno se duplica» y revisar cuadro a cuadro.
- Lo que Raphael aprobó (Portacepillos Flor v4): primero el producto en su lugar real (baño con lavabo: «¿Cepillos tirados en el lavabo?», «Dos vasos para cepillos y pasta»), después el gancho (transición negro → gris con solo las etiquetas «Negro» / «Gris»). Sin medidas en pantalla, sin cortes donde algo aparece de la nada.
- Los Clips de ML aceptan hasta ~28 MB desde la publicación (Calidad → «Crea un video»): se sube la versión `_ML`, no hace falta la de < 3.8 MB.

Tomas y salidas viven fuera del repo: `~/Desktop/own design 3d/Pruebas de productos/reels/`.
