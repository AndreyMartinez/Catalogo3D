---
name: producto-nuevo
description: Descubre, diseña y lanza un producto nuevo de impresión 3D, siempre de diseño propio. Parte de lo que ya vende Savia Raíz y de lo que más se vende y va subiendo en MercadoLibre México (y Amazon México como referencia), dibuja cada idea con Gemini antes de modelarla, maqueta el 3MF fiel a esa imagen, publica en MercadoLibre sin imprimir antes, arma el plan de publicidad para despegarlo e imprime con la primera venta; después le da seguimiento para decidir si escalar, potenciar o retirar. Úsalo cuando el usuario pida buscar productos nuevos, nichos nuevos, ideas con Gemini, analizar el mercado de una categoría, proponer diseños para vender, iterar un producto nuevo o revisar si un lanzamiento funcionó. Trabaja por fases con pausas para decidir juntos.
model: claude-opus-5-5
argument-hint: "[categoría o slug] — vacío para ver el tablero"
---

# /producto-nuevo — de lo que se vende a la pieza propia publicada

Este skill está pensado para **Opus 5.5** (el `model:` de arriba lo fija). Si al
cargarlo notas que corres con otro modelo, dilo en una línea y pregunta si
seguir; no lo hagas en silencio.

Es un proceso **conjunto y por fases**. Cada fase termina en una pausa donde el
usuario decide; no encadenes dos fases sin su visto bueno. Todo lo que se
produce se guarda en `.claude/productos/` del **repo principal** (los scripts
lo resuelven solos aunque corras en un worktree) para retomarlo entre sesiones.

```
0 Arranque → 1 Lo propio → 2 Lo externo ⏸ → 3 Propuestas con concepto Gemini ⏸
          → 4 Maqueta 3MF fiel al concepto ⏸ → 5 Publicación en ML ⏸
          → 6 Plan de publicidad ⏸ → 7 Primera venta: se imprime
          → 8 Seguimiento (sem 2/4/6) → veredicto
```

## La regla que manda: todo diseño es nuestro

Savia Raíz se distingue por piezas **innovadoras, distintas y diversas**. La
competencia sirve para saber qué se compra, a qué precio y de qué se queja la
gente. **Su forma no se toma nunca**, ni literal ni «parecida»:

- A Gemini no se le manda ninguna foto ni modelo ajeno. Los conceptos se piden
  solo con palabras (`ideas_gemini.py concepto` no acepta imagen de entrada).
- Cada propuesta escribe su **diferenciador**: qué tiene que no tenga ninguno
  de los más vendidos revisados. Sin diferenciador, no se presenta.
- Nada de marcas, logotipos ni personajes de terceros.

## 0. Arranque (siempre)

```bash
python3 .claude/skills/producto-nuevo/scripts/tablero.py ver
```

- Si dice **«⚠️ primera venta: imprimir»**, eso va antes que todo: salta a la
  fase 7 con ese producto.
- Si hay productos en curso, muéstralos primero: lo que toca hoy suele ser
  seguir uno (una revisión vencida, una iteración pendiente) antes que abrir
  otro. Pregunta con `AskUserQuestion` si no es obvio.
- Lee **`.claude/mercado/estudio-de-mercado.md`** (lo mantiene `estudio-mercado`
  cada domingo): hallazgos, hipótesis abiertas, costos reales (§3) y
  competencia vigente. No repitas lo que ya está medido; si una propuesta toca
  una hipótesis de su §4, dilo. Lee `.claude/mercado/competencia/` si hay una
  semana reciente.
- Lee las memorias del proyecto que aplican: las dos piezas que se fabrican,
  ventas por categoría, estilo origami, low-poly, soportes. El **costo** sale
  de `config.json` (`precio_kg`, `paqueteria`), que debe coincidir con el §3
  del estudio; si no coincide, gana el estudio y corrige el config.

Contexto de negocio (verifícalo si pasó tiempo): marca **Savia Raíz**,
MercadoLibre México, precio típico **$198–219 MXN** con «regalos sorpresa /
obsequio de siembra», impresora Bambu **P2S** (placa 256×256×256). Las
categorías con venta y su peso cambian: los saca la fase 1, no esta línea.

## 1. Lo propio — qué vendemos y hacia dónde va

Tus ventas son el primer dato de mercado. Si tienen más de 7 días, refresca
primero (el script no deja seguir con datos viejos):

```bash
python3 .claude/skills/colecta-full/scripts/traer_datos.py --dias 125
python3 .claude/skills/producto-nuevo/scripts/tablero.py propio --json
```

Por publicación: unidades de los últimos 28 días contra los 28 anteriores,
tendencia, mediana de su categoría y la etiqueta **escalar / estable / se
queda**. Una caída marcada **«sin stock»** es de inventario, no de demanda: no
la leas como señal de producto. Las cifras se citan desde esa salida; no se
escriben en el repo ni se estiman.

Saca de aquí: qué familias y qué formas jalan (son la base de las mejoras
seguras), qué se está quedando y por qué podría ser, y qué nicho propio
reciente (bandeja recibidor, portacepillos…) merece hermanos.

## 2. Lo externo — lo que más se vende y lo que va subiendo

Lee primero `referencias/mercado.md` (dónde buscar, qué significa cada señal,
qué capturar, «Lo que va subiendo»). En corto:

- **Tendencias con Gemini** (búsqueda de Google real; solo palabras, nunca
  cifras de ventas):

  ```bash
  python3 generadores/ideas_gemini.py tendencias \
      --categorias portacepillos "bandeja recibidor" mascotas plantas … \
      --tipos "portacepillos de dos vasos" "bandeja para llaves con florero" …
  ```

  Cada nicho entra como **indicio**. Si el JSON dice «sin búsqueda», repítelo.
- **El mercado en el navegador.** Delega la navegación en un subagente
  **Sonnet** (`model: "sonnet"`) con Claude in Chrome o el navegador integrado:
  es mucha lectura y poco juicio, y así no se llena esta sesión. Pídele una
  tabla corta, no las páginas. Por categoría (propias, adyacentes y los nichos
  de Gemini): 2–4 búsquedas con las palabras del comprador, «Más vendidos» de
  ML y Best Sellers / Movers & Shakers de Amazon; 15–25 publicaciones; de las
  3–5 más fuertes, opiniones de 1–3 estrellas y preguntas. Un nicho de Gemini
  pasa a dato solo si aparece una publicación con «+100 vendidos».
- Solo lectura: no inicies sesión, no compres, no agregues al carrito, no
  hagas preguntas en publicaciones, no hagas clic en anuncios.

Guarda en `.claude/productos/investigacion/AAAA-MM-DD-<categoria>.md`: la tabla,
los dolores **resumidos en tus palabras** (no copies reseñas) y una conclusión
de 5 líneas — qué vende, a qué precio, de qué se queja la gente, dónde está el
hueco.

**Pausa 1.** Por categoría: demanda (+100), banda de precio, 3 dolores
repetidos, dónde ves oportunidad, y cuáles nichos nuevos tienen dato y cuáles
solo indicio. Pregunta en qué categorías enfocar.

## 3. Propuestas con concepto de Gemini

Lee `referencias/limites-de-diseno.md` **antes** de proponer. Cada idea sale
de una de las seis recetas de `referencias/como-nacen-las-ideas.md` (hermana de
lo que sube, dos +1000 en una pieza, cambiar el material del líder, un rasgo
que mata un dolor, lo útil como pieza decorativa, geometría propia). Ese
método es el de las propuestas del 16-dic que Raphael aprobó. Cada propuesta
usa la ficha, las puertas y la rúbrica de `referencias/ficha-propuesta.md`:

- **Diez**, repartidas entre las categorías elegidas: al menos 2 que mejoren o
  amplíen algo que ya vende (fase 1) y al menos 2 en nichos nuevos. Máximo 3
  por categoría y 2 por idea de forma.
- Cada una nace de un dato (una publicación con +100 **y** un dolor) o se
  marca **indicio**.
- Estética de la línea: **elegante, moderna, minimalista**, una idea de forma
  fuerte por pieza. Busca la forma que nadie tiene, no la mejor copia.
- **Concepto:** dibuja cada idea solo con palabras, 2 variantes:

  ```bash
  python3 generadores/ideas_gemini.py concepto --slug <slug> \
      --forma "<silueta, acabado y función, en inglés>" \
      --uso "<qué lleva dentro o encima>" --medidas "<ancho × alto>" \
      --color "matte black" -n 2
  ```

  Mira **cada** imagen: si se parece a una publicación revisada en la fase 2,
  cambia la descripción y regenera (anótalo en **Parecido**); si pide
  soportes, voladizos de más de 45° o partes colgando, va en amarillo o rojo.
  Cada llamada queda en `~/.catalogo3d/gemini_uso.csv` con su costo.
- Semáforo honesto (verde / amarillo / rojo) y costo
  `gramos / 1000 × precio_kg + paqueteria`. La paquetería fija castiga lo chico.

Preséntalas como **PDF visual** en el formato que Raphael aprobó el 16-dic
(«me encantó el formato»): mensaje y KPIs, barras con el puntaje, una ficha por
propuesta con sus dos conceptos y sus líneas, y al final tu recomendación de
2–3 (una segura y una apuesta). No lo armes a mano:

```bash
python3 .claude/skills/producto-nuevo/scripts/propuestas.py fichas.json cabecera.json \
    --titulo "..." --fecha "..." --fuente "..." --salida .claude/mercado/visual/<fecha>-propuestas.json
python3 .claude/skills/reporte-visual/scripts/reporte.py <salida>.json <salida>.pdf --no-abrir
```

Lee cada hoja del PDF antes de abrírselo: nada encimado ni hojas casi vacías.
Guarda `fichas.json`, `cabecera.json` y el PDF en `.claude/productos/propuestas/`
(fuera de git): las propuestas que no se eligen hoy quedan para otra corrida.

**Pausa 2.** El usuario elige 1–3 **viendo las imágenes**. Registra **todas**
(las no elegidas se quedan en `propuesto`, con su ficha pegada en su `.md`):

```bash
python3 .claude/skills/producto-nuevo/scripts/tablero.py nuevo <slug> \
    --nombre "Nombre" --categoria portacontroles \
    --origen investigacion/AAAA-MM-DD-portacontroles.md
```

## 4. Maqueta 3MF fiel al concepto

Cada producto tiene `.claude/productos/<slug>.md` (lo crea `tablero.py nuevo`):
la ficha elegida, el concepto aprobado, cada ronda y cada decisión con su porqué.
**La imagen de concepto es el objetivo**: la pieza tiene que parecerse a ella.

- **Primero la vía barata.** Recipiente → motor (`generadores/crear.py`,
  recetas en `disenos.py`). Referencia con caras planas → poliedro dedicado
  como `huevo_lowpoly.py`. Figura → **no la modeles a mano**: modelo base con
  licencia comercial y adáptalo (memoria `estilo-origami-facetado`).
- Pide **medidas reales** de lo que va dentro (controles, cubiertos, cepillos,
  celular) antes de fijar ranuras. No las supongas.
- Cada ronda: peso, costo, voladizos, copias por placa. **Un cambio de
  concepto por ronda.** Antes de cerrar, pásalo por `/transform` (perfil,
  placa llena, soporte); no repitas aquí esa receta.

**Precheck junto al concepto — siempre, antes del 3MF.**

```bash
python3 generadores/precheck.py <pieza.3mf|.stl> --salida <scratchpad>/<slug>-vN.precheck.png
# --zona zmin,zmax agrega una fila de acercamiento a lo que se tocó
```

Mosaico 3×3 con perspectiva (frente, 3/4, costados, atrás, arriba). Trabaja
sobre una copia temporal y envía **en un mismo `SendUserFile` la imagen de
concepto y el mosaico**, antes de tablas o números, con medidas al pie y una
lista corta de diferencias: silueta, acabado, proporción y lo que no se puede
imprimir.

- Si algo del concepto **no se puede imprimir**, di qué cambia, ajusta
  `--forma` y regenera el concepto (`ideas_gemini.py concepto --slug <slug>`
  suma una versión nueva) para que imagen y pieza vuelvan a coincidir.
- Aprobar una o dos vistas no es aprobar la forma: si el usuario solo vio
  algunas, enséñale el mosaico completo.

```bash
python3 .claude/skills/producto-nuevo/scripts/tablero.py fase <slug> diseno --nota "ronda 3: ..."
```

**Pausa 3.** El usuario da el visto bueno **viendo el mosaico completo junto al
concepto**; recién entonces se escribe el `.3mf` del catálogo y se lamina —
nunca en la misma respuesta que pide la aprobación. Del laminador salen el
**peso y el tiempo estimados**: anótalos.

## 5. Publicación en MercadoLibre — sin imprimir antes

Con el `.3mf` aprobado se publica directo; se imprime cuando entra la primera
venta (fase 7). **Excepción:** las piezas que deben ajustar con un objeto real
(celular, control, cepillo eléctrico — amarillas en `limites-de-diseno.md`)
se imprimen y prueban antes de publicar.

- **Título:** con las palabras que usan los +100 vendidos de la investigación.
  Propón 3 y que elija.
- **Precio:** dentro de la banda medida, con costo y margen a la vista.
- **Ficha que dice la verdad:** medidas del modelo; peso del laminador
  marcado internamente como estimado hasta la primera impresión.
- **Fotos con IA desde el render del modelo, nunca desde el concepto.**
  `generadores/fotos_gemini.py` manda un render de referencia (crema sobre
  blanco, `render.render` a 1024) y una escena: `blanco`, `detalle`, `arriba`,
  `repisa`, `mesa`, `recamara`, `escritorio`, `recibidor`, `mano` o
  `--prompt`, y `--color` para recolorear («matte black»). La llave se guarda
  con `--guardar-llave` en una terminal (no desde el `!` del chat). Revisa
  **cada** foto contra la pieza (número de gajos, giro, estría) y que la escena
  no prometa lo que la pieza no hace (planta que no cabe en la boca, agua en
  pared de una vuelta). Una foto **en uso** y una del diferenciador. Súbelas a
  1200×1200. **La portada (foto 1) es la de uso, nunca la de fondo blanco**
  (Raphael, 16-dic); las de estudio van después.
- **Sin plazo de fabricación: el envío es inmediato.** Nunca declares
  `MANUFACTURING_TIME` ni escribas «hecho a pedido» o «se envía en N días» en
  la descripción (Raphael, 16-dic: «que sea totalmente inmediato»). La
  publicación sale con stock y con despacho normal. Al entrar una venta, la
  pieza se imprime **ese mismo día** (fase 7). Si la pieza tarda más de ~10 h
  por unidad, imprime 1 por color antes de publicar y dilo.
- **La publicación la crea el usuario** en ML. Solo si él lo pide con un «sí»
  explícito se publica por API: subir fotos (`POST /pictures/items/upload`),
  `POST /items/validate`, `POST /items` con `family_name` (≤ 60, sin color),
  `sale_terms` solo con la garantía (**sin** `MANUFACTURING_TIME`) y la descripción en
  `POST /items/{id}/description`; copiar categoría y atributos de una
  publicación hermana. Cuando exista:

```bash
python3 .claude/skills/producto-nuevo/scripts/tablero.py publicar <slug> MLM1234567890 \
    --precio 198 --gramos-est 140 --horas-est 3.2
# --ya-impreso si es la excepción que se imprimió antes
```

**Pausa 4.** Nada se publica sin el «sí» del usuario.

## 6. Plan de publicidad para despegarlo

Un producto nuevo sin visitas no se puede juzgar. Propón un plan por producto:

- **Referencia medida, no inventada:** `.claude/mercado/meses/2026-11-publicidad.md`
  (y el mes más reciente que haya) y la lectura de `product_ads/ads/search`
  que usa `estudio-mercado`: costo por venta y neta por venta de lanzamientos
  parecidos. Cítalos; no copies cifras nuevas al repo.
- **Plan:** presupuesto diario, días de prueba, palabras clave (las de los
  títulos +100 de la fase 2) y qué mirar: visitas, clics, ventas y **neta por
  venta**, nunca solo ACOS.
- **Regla de corte** (ajústala con el usuario): a los **7 días** con visitas y
  sin ventas, se revisan precio y foto principal; a los **14 días** sin venta,
  se apaga el anuncio y el veredicto pasa a «iterar o retirar».
- Activar o cambiar anuncios lo hace el usuario en Chrome, o el sistema por
  API **solo con su «sí»**. Ningún gasto sin aprobación.

**Pausa 5.** El usuario aprueba el plan y el gasto.

## 7. Primera venta: se imprime

`tablero.py ver` pone primero **«⚠️ primera venta: imprimir»** (la venta se
ve al refrescar ventas; el aviso de ML en el celular sigue mandando). Como la
publicación promete envío inmediato, se imprime **el mismo día** de la venta.
El usuario imprime y se registra lo real:

```bash
python3 .claude/skills/producto-nuevo/scripts/tablero.py fase <slug> impreso \
    --gramos 168 --horas 5.9 --nota "pelusa en filete inferior; cabe control Samsung"
```

Si gramos u horas se alejan más de 10 % del estimado, el script pide corregir
la ficha. Pide foto real: cambia la foto principal de ML por ella. Defecto →
vuelve a la fase 4 (o a `optimizar-pieza`) antes de la siguiente venta.

## 8. Seguimiento y veredicto

`tablero.py ver` marca las revisiones vencidas (semanas 2, 4 y 6 desde
publicar). Para revisar uno:

1. Refresca ventas (`colecta-full/scripts/traer_datos.py`).
2. `tablero.py ver <slug>` cruza las ventas de esa publicación contra la
   **mediana de tus publicaciones de la misma categoría** (unidades/semana).
3. Lee cómo va la publicidad contra la regla de corte de la fase 6.
4. Si el usuario quiere, mira la publicación en el navegador: visitas,
   preguntas, posición en la búsqueda principal.

| A la semana 4 | Veredicto | Qué hacer |
|---|---|---|
| ≥ mediana de su categoría | **escalar** | Full, colores, variante de tamaño |
| 30 % – mediana | **potenciar** | título/fotos/precio primero; luego una variante |
| < 30 % de la mediana | **iterar** o **retirar** | visitas sin ventas → precio o foto; sin visitas → demanda o título |

Umbrales en `config.json`. Distingue visitas sin venta (problema de oferta) de
cero visitas (demanda o búsqueda). Con menos de 8 ventas el número es ruido:
dilo.

```bash
python3 .claude/skills/producto-nuevo/scripts/tablero.py veredicto <slug> potenciar --nota "..."
```

Al cerrar un producto, escribe en su archivo **qué aprendimos**: de eso se
alimenta la siguiente ronda de propuestas. Y llévalo al estudio vivo: el
producto entra en §5 («Productos en desarrollo») al publicarse, y su veredicto
pasa a §2 (hallazgo, con su nivel de evidencia) al cerrarse. Así la rutina del
domingo lo vigila sin que nadie se acuerde.

## Cierre de la tarea

**Cierre: PR + merge automático.** Cuando el usuario dé la tarea por cerrada
(«listo», «ciérrala», «ya quedó», «PR»), sin preguntar: commit de lo
versionado, push, PR contra `main` y `gh pr merge <n> --merge`. Avisa con el
enlace del PR ya fusionado. Lo local (`.claude/productos/`, `.claude/mercado/`,
`.3mf`) no entra al commit.

## Dónde vive cada cosa

| Qué | Dónde |
|---|---|
| Tablero (estado de todos) | `.claude/productos/tablero.json` |
| Un producto: ficha, concepto, rondas, decisiones | `.claude/productos/<slug>.md` |
| Lo propio (tabla de la fase 1) | `.claude/productos/propio-AAAA-MM-DD.json` |
| Investigaciones de mercado y tendencias | `.claude/productos/investigacion/` |
| Imágenes de concepto y sus prompts | `.claude/productos/conceptos/<slug>/` |
| Uso y costo de Gemini | `~/.catalogo3d/gemini_uso.csv` |
| Umbrales, palabras por categoría, precio de Gemini | `.claude/skills/producto-nuevo/config.json` |
| Ventas reales | `~/.catalogo3d/ml_datos.json` (de `colecta-full`) |
| Conceptos y tendencias | `generadores/ideas_gemini.py` |
| Fotos de venta desde el render | `generadores/fotos_gemini.py` |
