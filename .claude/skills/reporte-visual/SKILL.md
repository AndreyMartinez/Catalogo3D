---
name: reporte-visual
description: Convierte cualquier análisis del negocio (cierre de mes, semana, publicidad por producto, ganancia, plan de colecta, comparación de versiones de una pieza) en un PDF visual con poco texto, que se abre solo — tarjetas con cifras, gráficas de barras, cascada de a dónde se va el dinero, semáforos y máximo 3 acciones — y se la enseña al usuario. Úsalo siempre que el usuario pida «hazlo visual», «en gráficas», «más fácil de leer», «un tablero», «no tanto texto», y también al terminar un análisis largo de otro skill (estudio-mercado, colecta-full, producto-nuevo, optimizar-pieza): el usuario prefiere ver a leer.
---

# Reporte visual

El usuario lee mejor una página con cifras grandes y gráficas que una pared de
texto. Este skill toma lo que ya se analizó y lo pone en una página: **el
análisis lo hace otro skill o la sesión; aquí solo se presenta.**

```bash
python3 .claude/skills/reporte-visual/scripts/reporte.py analisis.json salida.pdf
```

**Entrega siempre en PDF**: el usuario no ve el HTML en el panel del
navegador. El script imprime el PDF con Chrome sin ventana (o Edge, Brave o
Chromium), deja el `.html` al lado y **abre el PDF** en la Mac (Vista
Previa). `--no-abrir` para revisarlo antes. Solo biblioteca estándar.

## Reglas de lectura fácil

1. **Arriba, una sola frase** (`mensaje`) que conteste «¿cómo vamos?».
2. **Máximo 4 tarjetas** (`kpis`) con lo que más importa. Cada una lleva una
   etiqueta de color con una palabra: `bien`, `ojo`, `mal` o `neutro` (dicen
   «Bien», «Cuidado», «Mal»), o la palabra que se ponga en `palabra`
   («Alta», «No paga», «3 ventas»). **Sin iconos ni circulitos**: al usuario
   le cuesta leerlos; la palabra sola se entiende.
3. **Cada gráfica responde una pregunta**, y la pregunta es su título: «¿El
   anuncio se come lo que deja la pieza?», no «Publicidad por unidad».
4. **Notas de una línea.** Si hace falta un párrafo para explicar una
   gráfica, la gráfica está mal elegida.
5. **Máximo 3 acciones** (`acciones`), cada una con su porqué corto y su
   evidencia (`medido` / `correlación` / `suposición`).
6. **El detalle va al final y plegado** (`tabla`): ahí sí van todas las
   filas y todos los números, para quien quiera revisarlos.
7. Nombres cortos y en palabras del usuario («Cubiertos Curvo Ondas»), sin
   el MLM. El MLM va en la tabla plegada si hace falta.
8. Orden: frase → tarjetas → lo que cambió en el tiempo → la causa → a dónde
   se va el dinero → por producto → acciones → tabla.

Si el usuario pidió algo concreto (por ejemplo «cuántas ventas pagan la
publicidad»), esa gráfica va justo después de las tarjetas.

## Bloques

El JSON lleva `titulo`, `fecha`, `fuente` (una línea con de dónde salen los
datos) y `bloques`, una lista de bloques. Cada bloque lleva su `tipo`, y
opcionales `titulo` y `sub`.

| Tipo | Para qué | Campos |
|---|---|---|
| `mensaje` | La frase de arriba | `texto`, `estado` |
| `kpis` | Tarjetas con cifra grande | `items`: `etiqueta`, `valor` (texto ya formateado, corto), `estado`, `palabra`, `delta`, `nota` |
| `reparto` | **De cada venta, cuánto se lleva cada quien** — una barra por producto | `partes` (nombres, mismo orden en todas las filas), `filas`: `nombre`, `nota`, `valores` |
| `meta` | Lo que hay contra lo que hace falta (ventas contra ventas que pagan el anuncio) — barra y raya negra | `etiqueta_valor`, `etiqueta_meta`, `unidad`, `filas`: `nombre`, `valor`, `meta`, `palabra` |
| `columnas` | Algo en el tiempo (semanas, días); negativos hacia abajo en rojo | `unidad` (`"$"` o `""`), `filas`: `etiqueta`, `valor`, `destacar` |
| `barras` | Ranking por producto. Con negativos se vuelve gana/pierde con eje en cero | `unidad`, `filas`: `nombre`, `valor`, `nota`, `destacar` |
| `cascada` | De las ventas a lo que queda, paso por paso | `inicio`, `etiqueta_inicio`, `etiqueta_fin`, `pasos`: `nombre`, `valor` (positivo = lo que se resta) |
| `consumo` | Lo que deja contra lo que cuesta, por fila; semáforo según el % | `etiqueta_deja`, `etiqueta_cuesta`, `umbral_ojo` (60), `filas`: `nombre`, `nota`, `deja`, `cuesta` |
| `acciones` | Las 3 cosas que hacer | `items`: `texto`, `por_que`, `evidencia` |
| `tabla` | El detalle, plegado por defecto | `columnas`, `filas` (celdas sueltas o `{"v", "num", "estado"}`), `plegada` |
| `lado_a_lado` | Dos o tres bloques en una fila | `bloques` |
| `nota` | Una línea gris suelta | `texto` |
| `fichas` | Propuestas con sus imágenes (conceptos de `producto-nuevo`) — una tarjeta por propuesta | `items`: `nombre`, `categoria`, `estado`, `palabra`, `puntaje`, `imagenes` (rutas), `lineas` (pares `[etiqueta, texto]`) |

Ejemplo mínimo (cifras inventadas):

```json
{
 "titulo": "Semana 48",
 "fecha": "23–29 nov",
 "fuente": "API de ML (medido).",
 "bloques": [
  {"tipo": "mensaje", "estado": "ojo", "texto": "Vendimos menos porque Full se quedó sin stock."},
  {"tipo": "kpis", "items": [
   {"etiqueta": "Ventas", "valor": "27", "estado": "mal", "delta": "−44 % vs semana anterior"}]},
  {"tipo": "barras", "titulo": "¿Qué ganó y qué perdió?", "unidad": "$", "filas": [
   {"nombre": "Producto A", "valor": 300}, {"nombre": "Producto B", "valor": -120}]},
  {"tipo": "acciones", "items": [
   {"texto": "Mandar colecta", "por_que": "Producto A en 0", "evidencia": "medido"}]}
 ]
}
```

## Qué gráfica para qué

- Una cifra que manda → tarjeta, no gráfica.
- Cambio en el tiempo → `columnas` (4–12 barras; más, agrupa).
- Comparar productos → `barras`, ordenadas de mayor a menor.
- Ganancia o pérdida por producto → `barras` con negativos.
- «¿Cuánto me queda de cada venta?» → `reparto` (se entiende mejor que la
  cascada; úsala por defecto).
- «¿Me alcanza?» (ventas contra ventas que pagan la publicidad, stock contra
  lo que se vende) → `meta`. Si las cifras son chicas (0.4 al día), pásalas a
  la semana.
- «¿A dónde se fue el dinero del mes?» → `cascada`.
- «¿El costo se come el margen?» (publicidad, envío, promo) → `consumo`.
- Más de ~15 filas → las 10–12 que importan en la gráfica; el resto en la
  tabla plegada.

Colores: azul = lo normal o lo que gana; rojo = lo que pierde; naranja = un
costo; gris = la referencia; rosa (de la marca) = la fila que se quiere
señalar (`destacar`). El semáforo siempre lleva icono y palabra, nunca solo
color.

## Dónde se guarda y cómo se enseña

- **Datos del negocio** (ventas, ganancia, publicidad, stock):
  `.claude/mercado/visual/AAAA-MM-<tema>.json` y `.html`. Esa carpeta está
  fuera de git: el repo es público y las cifras nunca entran.
- Si la sesión corre en un worktree, copia también los dos archivos a la
  carpeta principal del proyecto (`<raíz>/.claude/mercado/visual/`), para que
  no se pierdan al cerrar el worktree.
- **No lo publiques como Artifact** ni lo subas a ningún servicio sin que el
  usuario lo pida: son cifras privadas.
- Genera con `--no-abrir`, **lee el PDF** (Read con `pages`) y revisa que no
  haya textos encimados, barras vacías, cifras cortadas ni hojas medio vacías.
  Corrige y vuelve a generar. Luego ábrelo: `open salida.pdf`.

## Al contestar en el chat

Cuando hay PDF, el chat lleva **solo**: la frase de arriba, las 3
acciones en una línea cada una, y la ruta del archivo. Todo lo demás está en
la página.
