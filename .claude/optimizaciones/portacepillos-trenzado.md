# Portacepillos Trenzado Doble

Archivo: `own design 3d/Pruebas de productos/Portacepillos_Trenzado.3mf` (+ `.png`, `.stl`)
Origen: **generador propio**, el mismo del Portacubiertos Trenzado
(`generadores/portacubiertos_trenzado.py`) en chico. Registro del grande:
[portacubiertos-trenzado.md](portacubiertos-trenzado.md).

    python3 generadores/portacubiertos_trenzado.py --salida "<carpeta>" \
        --nombre Portacepillos_Trenzado --largo 144 --alto-vaso 85 \
        --alto-bandeja 54 --alto-frente 27

## v1 (10-23) — «hazlo más pequeño… que sea para guardar porta cepillos»
El usuario vio la tarjeta del Portacubiertos Trenzado v10 («me re encantó») y lo pidió
más chico para portacepillos. Misma forma; medida tomada del Portacepillos02RAPIDO
(vaso Ø61.5 × 95, bandeja 144 × 79).

- `--largo 144`: `ajustar_al_largo` angosta los vasos parejo → radios 29.7 / 33.0 / 24.0
  (piso / panza / boca), **66 × 85 mm**, boca de 48 mm; costillas 16 → **12** (mismo ancho
  cada una). Bandeja 54 mm atrás / 27 al frente (×0.83, igual que los vasos).
  Pared, labio, separación, holgura y rendijas de 2.2 mm sin cambio.
- Juego armado **143.8 × 75.3 × 88.1 mm**. Precheck aprobado (el usuario hizo renders
  y pidió publicar).

| Juego (CLI, perfil embebido) | Tiempo | Peso | Costo |
|---|---|---|---|
| Portacubiertos v10 (2 vasos 92 × 100) | 6 h 33 | 211.8 g | $51.75 |
| **Portacepillos v1 (2 vasos 66 × 85)** | **3 h 55** | **120.5 g** | **$36.50** |

Costo = g × 167 $/kg + paquetería $16.38. Un juego por plato (sobra plato para 2).

## Publicación
- 2026-10-23: **MLM3700062373** «Portacepillos De Baño Trenzado Doble Más Regalos Negro»,
  $219, 3 u, premium (gold_pro), envío gratis, despacho propio (xd_drop_off), paquete
  20×16×11 / 300 g, categoría MLM189301, 5 fotos (renders del usuario; principal la de
  fondo blanco). Publicada por API (`POST /items`; la cuenta es de modelo de producto
  de usuario: va `family_name`, el campo `title` lo rechaza).

## Pendiente
- **Flex no quedó activo** (tags `self_service_out`): activarlo a mano como en el gato.
- Imprimir el primer juego antes de que entre la primera venta; confirmar que la boca de
  48 mm aguanta 2 cepillos + pasta y que no se voltea con cepillos eléctricos.
- Platos con 2 juegos (cabe en 256 mm) para bajar tiempo por juego: sin probar.

## 2026-12-07 — tamaño actual del archivo (sin registro previo)
El `.3mf`/`.stl` del 12-07 ya no es la v1: parámetros embebidos (`Catalogo3D:parametros`)
`radio_panza` 38.6 → vasos **77 × 97.7 mm**, boca Ø56, 14 costillas a 35°, `cerrado` 1
(piel continua: ranuras de 2.2 mm cerradas, el vaso NO es calado). Bandeja 165.6 de largo,
**62.1 atrás / 31 al frente**, cintura 14 entre vasos. Juego ~166 × 86 × 98.

## 2026-12-14 — reel y hallazgo de fotos
- Las fotos de MLM3700062373 muestran vasos calados y bandeja baja pareja: **no coinciden con la
  pieza**. Pendiente rehacerlas desde el render (riesgo de reclamo y de rechazo del clip).
- Reel v1 (toma de Flow desde la foto de ML) descartado por el usuario: «no se parece».
- Reel **v2**: render armado en negro (`nucleo.render`, vista 20°/24°) → foto realista en Flow
  (Nano Banana, 9:16) → Animar 11 s (Omni 1.2 Flash, 720p, 36 puntos). Guion
  `reels/guiones/portacepillos_trenzado.json`. Subido a Clips (en revisión) e Instagram.
