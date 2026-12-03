# Portalápices Huevo Tejido

Archivo: `own design 3d/Pruebas de productos/Portalapices_Huevo_Tejido.3mf`
Origen: generador propio (`generadores/portalapices_tejido.py`, propuesta `boca_82`)

## Feedback recibido
- 2026-12-03 — combinar el «Portalapices huevo» (se vendía, pero los lápices se iban
  al frente; publicación cerrada el 11-29 por 2.6★) con la piel de mimbre de `Planter1.3mf`.
- 2026-12-03 — de las propuestas le gustó la del muro, pero «que el separador no sea
  tan alto, a la altura de la boca frontal».
- 2026-12-03 — «correr el labio superior más atrás para que se permita recostar» y
  «levantar más el labio inferior».
- 2026-12-03 — probó sin separador: el lápiz vuelve a 46° → se queda con separador.

## Diagnóstico
- Original: labio del frente a 66 de 138 mm y boca al frente; el huevo mide ~100 mm por
  dentro, así que un lápiz solo cruza todo el fondo y se tumba a 50°.
- Sin separador ninguna boca lo arregla: harían falta ~140 mm de labio frontal para
  dejarlo a 30°.
- Con la boca de antes (labio de atrás en la punta) el lápiz no podía recostarse atrás:
  la pared se cerraba encima.

## Cambios (v1)
- Huevo r 52.5 × 158, pata r 37 (era 26), volado 39°: sin soporte.
- Piel de mimbre paramétrica: 80 varas, filas de 5.2 mm, relieve 1.5 mm, ceja lisa en la boca.
- Boca en plano: labio del frente a 82 mm, el de atrás a 124 (se corta la punta del huevo).
- Muro de 2 mm al centro (y = 0), 76 mm de alto: 6 mm bajo el labio, de frente no asoma.
- Lápiz: al frente 26° (original 50°), recostado atrás 10°.
- Perfil P2S del portacontroles tejido (Arachne 0.62, 2 vueltas, capa 0.24, relleno rayo).

| | Tiempo | Peso | Costo c/u | Por plato |
|---|---|---|---|---|
| Original (huevo liso) | — | ~102 g | $32.32 | 4 |
| **v1 boca 82 + muro** | **2 h 34** | **130.1 g** | **$37.38** | 4 (10 h 16 / 520.3 g, CLI 2.9.2) |

Costo = 130.1 g × 180 $/kg + paquetería $13.96.

## Pendiente / conocido
- Imprimir y probar con lápices, plumas y plumones reales.
- 2 h del plato son relleno sólido interno (la piel entre las dos vueltas): si hace
  falta bajar tiempo, probar `filter_out_gap_fill` o 1 vuelta como en el Oleaje M.
- Publicado 12-03 en ML: MLM6698454878, $198, negro, con 6 fotos de Gemini Pro.
