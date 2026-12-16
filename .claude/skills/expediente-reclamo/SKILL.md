---
name: expediente-reclamo
description: Arma un expediente formal de queja con evidencia real — capturas de pantalla de la consulta con la empresa, del panel y de los correos, con las frases clave resaltadas — en un PDF de diseño serio de negocios (portada con partes y cifras, resumen, cronología, pruebas numeradas con «Qué demuestra», peticiones y la conversación completa en anexo), más el texto listo para pegar en Concilianet/PROFECO sin caracteres prohibidos y la lista de archivos a subir. Úsalo cuando el usuario quiera reclamar o escalar un caso contra MercadoLibre, Amazon, un banco, una paquetería o cualquier proveedor («queja en Profeco», «Concilianet», «reclamo», «expediente», «que no quede duda de sus errores», «arma la evidencia»), o pase un número de caso/consulta para documentarlo.
---

# Expediente de reclamo con evidencia real

Un expediente convence cuando **cada cifra está ligada a una captura real**. Nada de
burbujas transcritas ni gráficas propias: el usuario las rechazó por «muy regulares».
Lo que funciona es la página real de la empresa, cortada mensaje por mensaje, con la frase
resaltada en amarillo y una barra roja al margen, más una línea de «Qué demuestra» debajo.

Scripts en `scripts/`. Requieren Python con `reportlab`, `pypdf`, `Pillow` y `numpy`, y macOS
para el OCR (Vision). Los datos de cada caso viven **fuera del repo**, en
`~/.catalogo3d/reclamos/<caso>/` o en una carpeta privada del usuario.

## Flujo

1. **Reunir la evidencia antes de escribir.** Hay que conseguir:
   - la consulta completa en la web de la empresa;
   - el estado del caso («En revisión», «Terminada el…»);
   - los correos de la empresa: la oferta, los avisos y las respuestas. Búscalos en Gmail;
   - el panel donde se ve el problema, como cobros, saldos o bonificaciones;
   - las capturas que el usuario tomó en su momento (por ejemplo en `~/Desktop/imagenes`). Ojo: en esos nombres macOS usa un espacio especial (U+202F) antes de «p. m.».

   **Verifica antes de afirmar.** Si un número cambió, abre el desglose. En el caso de la bonificación, «disponible $0» resultó ser «solo usaron una parte y el resto desapareció».
2. **Capturar la página larga por tramos** con Chrome. Sigue `referencia/captura.md`: región fija, pasos de scroll, mouse fuera de la región y la misma geometría en todas las tomas.
3. **Cortar por mensaje:** `python3 scripts/tira.py tiras.json`. Une las tomas y corta en las líneas grises entre mensajes. Después arma una hoja de miniaturas y revísala para saber qué bloque es cada mensaje. Los bloques 0 a 2 suelen ser el encabezado.
4. **Escribir el caso** en un `armar_caso.py`, que genera `caso.json`. El esquema está en `referencia/caso-ejemplo.json`.
   - Lista los mensajes en orden: bloque, fecha, quién y etiquetas.
   - Cuenta con código (peticiones, agentes, adjuntos, respuestas automáticas) y valida los conteos con `assert`.
   - Así las cifras del resumen salen de los datos y no de la memoria.
5. **Resaltar:** `python3 scripts/marcar.py caso.json`.
   - Corre el OCR de macOS, resalta las frases de `marcas` y oculta datos de terceros (`ocultar`).
   - Cada frase debe caber en un solo renglón del OCR. Al final tiene que decir `frases sin encontrar: []`.
6. **Armar el PDF:** `python3 scripts/expediente.py caso.json`. Hace dos pasadas para que el índice lleve números de página, y lo abre al terminar.
7. **Revisar cada página.** Renderiza con `pdftoppm -r 45` y haz hojas de 8 páginas. Busca cortes, imágenes chicas, cifras partidas en la portada y huecos grandes.
8. **Preparar el texto para Concilianet:** `python3 scripts/texto_concilianet.py caso.json`.
   - Concilianet no acepta `{ } [ ] < > ^ ' ´ ° ¬ ¨ ~`. El script los cambia y avisa si algo pasa del límite.
   - Deja versiones larga, media y corta de los hechos y de lo que se pide.
9. **Entregar:**
   - Manda el PDF al chat con `SendUserFile` (render), con una vista rápida de 4 páginas clave.
   - Escribe un `00-texto-para-concilianet.md` con qué pegar y qué archivos subir, en orden.
   - **El usuario presenta la queja**: nunca se sube ni se envía nada en su nombre.

## Estructura que convence (en este orden)

| Sección | Qué lleva |
|---|---|
| Portada | Rótulo, título de dos líneas, partes (reclamante, proveedor con domicilio, consulta, monto, corte), 5 cifras (monto en rojo, días, veces que pidieron lo mismo, agentes, $0 resuelto) e índice con páginas |
| 1 Resumen ejecutivo | 5–6 hallazgos numerados. Cada uno: frase en negrita, cita textual de la empresa y «Ver sección» |
| 2 Cronología | Tabla con fecha, hecho y prueba |
| 3 El dinero | Tabla del cálculo (ofrecido / aplicado / cobrado / debido) y las capturas que lo prueban |
| 4 Lo reconocen… y se desdicen | Sus propias frases: «reconoce», «promete fecha», «no puedo determinar» |
| 5 N veces los mismos datos | Una prueba por petición, con cuántos archivos ya se habían mandado |
| 6 Lo que hicieron en vez de resolver | Respuestas automáticas, avisos, cierres, estado actual y un bloque de razones de por qué deben responder |
| 7 Lo que pido | 3–4 peticiones concretas (monto, explicación por escrito, fecha, que no se repita) y los anexos |
| Anexos | La conversación completa en capturas: número, fecha, quién y etiquetas de color por mensaje |

## Reglas

- **Ver antes que leer.** Cada afirmación remite a una prueba y cada prueba es una captura real. El texto va corto y con citas literales entre «».
- **Tono constructivo, firme y con hechos.** Nunca «ilegal», «fraude» ni insultos. Las interpretaciones van como «lo considero…» seguidas de los hechos que las sostienen. Ver la memoria `reclamos-constructivos`.
- **Honestidad.** Si algo juega en contra (por ejemplo, el usuario escribió «prefiero cerrar el caso»), se dice y se explica el contexto. No se inventan montos ni causas: lo que no se puede probar con una captura no va como hecho.
- **Privacidad.** Se ocultan los nombres, el RFC y los datos de compradores u otros terceros. Las credenciales nunca aparecen.
- **Respuestas automáticas.** Las de la plataforma a veces llevan el ícono del usuario. Se aclara en la línea de quién.
- **Diseño.** Azul marino `#14213d`, Georgia en títulos y Arial en texto, tamaño carta, encabezado y pie en cada página («Página n de N»). Viene en `expediente.py`: no se rediseña por caso.

## Casos hechos (datos fuera del repo)

- Medidas Full (`~/.catalogo3d/perdidas-medidas/concilianet_v2.py`): es la primera versión, de la que salió este skill.
- Bonificación de publicidad (`~/.catalogo3d/reclamos/<consulta>/armar_caso.py`): primer caso armado con este skill. Sirve de ejemplo completo.
