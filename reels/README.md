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
| Torre de tocador dos alturas v1 | `torre_tocador.json` | 12-16 en revisión | — |

**Aros (MLM5325516982):** `portacontroles02.3mf` no es la pieza que se vende (tapa y base planas más
anchas); fotos y toma salen de la foto real de ML: 8 aros redondos iguales, sin borde arriba.

### Cambios de Flow (2026-12-16)

- Flow ahora es un agente por proyecto (`flow.google.com`): las referencias se suben con «+ → Subir», se agregan a la petición y se pide en lenguaje natural. El formato (9:16) se fija en Ajustes → valores predeterminados de imagen y de video.
- Foto con Nano Banana 3 a 2K. Animar desde el visor de la imagen: Omni 1.2 Flash 720p **8 s = 24 puntos**.
- **Cuadro inicial y final** (torre, 12-16): el cuadro final se saca del inicial con una edición («mismo encuadre… ahora el mostrador está ordenado») para que coincidan exacto. Así no hay fundido doble. Omni ordenó cepillos y algodón en 10 s (30 puntos) con «cada objeto que se recoge desaparece, ninguno se duplica»; aun así se coló un cepillo de más ~1 s. El cambio de color negro → gris en ola, de abajo arriba, salió limpio a la primera en 8 s.
- **Subir archivos a Flow desde Claude:** se intercepta `HTMLInputElement.prototype.click` con JS para que el input de archivo quede en el DOM, y se le pasa el archivo con `file_upload`.
- Flow tiende a encoger o agrandar piezas: pedir la corrección con las medidas en cm («el gato mide lo mismo que el florero grande») funcionó a la primera.
- Reel educativo antes/después: foto fija con zoom (antes) → animación (después) → foto fija con zoom hacia afuera (cierre). 16 s.

Tomas y salidas viven fuera del repo: `~/Desktop/own design 3d/Pruebas de productos/reels/`.
