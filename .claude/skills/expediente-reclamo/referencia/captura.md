# Capturar una página larga con Claude in Chrome

Sirve para la conversación de una consulta, una lista de cargos o un hilo de correos.

1. Abre la página y mide su geometría con `javascript_tool`:
   `innerWidth`, `innerHeight`, `devicePixelRatio` y `document.documentElement.scrollHeight`.
2. Toma una captura de pantalla a escala 0.5 para ubicar la columna del contenido, en coordenadas del *frame*
   (el ancho del frame lo dice la respuesta, por ejemplo 1545×784).
3. **Saca el mouse de la región** con `hover` en una esquina, por ejemplo `[60, 770]`. Si no, el puntero queda dentro de la evidencia.
4. Recorre la página. En cada tramo:
   - `window.scrollTo(0, y)` y espera unos 400 ms;
   - luego `computer zoom` con la región fija de la columna. Ejemplo: `[400, 0, 1145, 784]` da 1065×1120 px.

   Usa pasos de un poco menos que el alto visible (740 para 812 px CSS) y una última toma en el fondo de la página.
   **Siempre a escala 1**: el archivo que se guarda tiene el tamaño de la imagen que regresa.
5. Las tomas quedan en la carpeta `tool-results` de la sesión como `mcp-claude-in-chrome-blob-<n>-<sufijo>.png`.
   Cópialas a `capturas/origen/<scrollY>.png` (5 dígitos) y anótalas en `tiras.json` así:
   `{"capturas": "...", "tiras": {"<caso>": {"origen": ".../origen", "tomas": [["00000", 0], ["00740", 740], ...]}}}`.
   La escala por defecto es `1120/812`. Si la región cambia, pon `"escala"` y `"alto_css"`.
6. **No mezcles geometrías.** Si a la mitad cambia `innerHeight` (aparece una barra, por ejemplo), toda la tira se recaptura.
   Para quitar un defecto puntual, como el puntero, toma la misma posición limpia, escálala al ancho de la tira,
   alinea con la búsqueda de desfase (diferencia mínima en ±30 px) y pega solo los renglones dañados.
7. En los modales, por ejemplo el detalle de una bonificación, despliega las filas antes de capturar y haz zoom solo al modal.
8. Para los correos, abre el hilo en Gmail (Chrome) y captura el encabezado (remitente, fecha y hora) con el cuerpo.
   Con eso basta: no hace falta descargar nada.

Al terminar, cierra la pestaña que abriste.
