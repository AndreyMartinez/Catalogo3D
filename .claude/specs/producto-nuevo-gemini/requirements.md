# Requisitos — Producto nuevo con concepto de Gemini

> Estado: cerrado (aprobado y ejecutado) · 2026-12-16 · skill afectada: `.claude/skills/producto-nuevo/`

## Introducción

Hoy `producto-nuevo` va del dato de mercado a la pieza, pero tiene tres
huecos:

- **De lo propio solo ve promedios por categoría.** `tablero.py ver` da la
  mediana de unidades por semana de cada categoría, pero no dice qué
  publicación concreta jala, cuál conviene escalar ni qué se está quedando.
- **No hay imagen de lo que queremos ofrecer antes de diseñar.** Gemini entra
  hasta la publicación y solo viste una pieza ya modelada. La decisión de qué
  diseñar se toma con fichas de texto.
- **El orden obliga a imprimir antes de vender.** El prototipo impreso va antes
  de la publicación, así que cada idea cuesta filamento y horas de máquina
  antes de saber si alguien la quiere.

El flujo nuevo:

```
0 Arranque → 1 Lo propio → 2 Lo externo → 3 Propuestas con concepto Gemini
          → 4 Maqueta 3MF fiel al concepto → 5 Publicación en ML
          → 6 Plan de publicidad → 7 Primera venta: se imprime → 8 Seguimiento
```

Una regla manda sobre todo lo demás: **todo diseño es nuestro.** Savia Raíz se
distingue por piezas innovadoras, distintas y diversas. La competencia
sirve para saber qué se compra y de qué se queja la gente; su forma no se
toma nunca, ni literal ni «parecida».

**Objetivo medible de esta tarea:** la skill ajustada se corre una vez con
datos reales y entrega propuestas originales, cada una con su imagen de
concepto y su diferenciador escrito. Las que elija el usuario quedan listas
para la fase 4.

**Fuera de alcance:** cambiar el motor de `generadores/`; terminar la spec
`pestana-idea` (puede servir en la fase 4, pero no se toca aquí); publicar en
Amazon o Shopify; mandar a Full; diseñar o publicar en esta tarea los
productos que salgan de la corrida de prueba (eso sigue con la skill).

## Requisitos

### Requisito 1 — Análisis de lo propio

**Historia:** Como dueño de Savia Raíz, quiero ver qué publicaciones y
categorías propias venden más y cuáles van en subida, para que las ideas
nuevas partan de lo que ya funciona.

#### Criterios de aceptación

1. CUANDO arranca la fase 1 Y los datos de ventas tienen más de 7 días
   ENTONCES el sistema DEBERÁ refrescarlos con `colecta-full` antes de
   analizar.
2. CUANDO termina la fase 1 ENTONCES el sistema DEBERÁ mostrar, por
   publicación, unidades y tendencia (últimas 4 semanas contra las 4
   anteriores), y por categoría su mediana. También DEBERÁ marcar qué
   escalar, qué está estable y qué se está quedando.
3. El sistema DEBERÁ sacar cada cifra de `~/.catalogo3d/` y NO DEBERÁ
   escribir ventas en el repo. SI falta un dato ENTONCES DEBERÁ marcarlo
   `⚠️ falta el dato` y no estimarlo.

### Requisito 2 — Análisis de lo externo

**Historia:** Como dueño, quiero saber qué es lo más vendido y lo que va
subiendo en el mercado, dentro y fuera de mis categorías, para detectar nichos
como la bandeja recibidor o el portacepillos.

#### Criterios de aceptación

1. CUANDO arranca la fase 2 ENTONCES el sistema DEBERÁ revisar en el navegador
   lo más vendido de Mercado Libre México (y Amazon México como referencia),
   en las categorías propias y en las adyacentes que la impresora resuelve.
2. El sistema DEBERÁ usar Gemini con búsqueda de Google para proponer nichos
   en ascenso. Lo que salga de ahí DEBERÁ quedar marcado como **indicio** hasta
   que una publicación con «+100 vendidos» lo respalde.
3. MIENTRAS navega, el sistema DEBERÁ limitarse a leer: no inicia sesión, no
   compra, no pregunta en publicaciones.
4. CUANDO termina la fase 2 ENTONCES el sistema DEBERÁ pausar con un resumen
   por categoría (demanda, banda de precio, dolores repetidos, hueco) y
   esperar a que el usuario elija las categorías.

### Requisito 3 — Diseño propio, siempre

**Historia:** Como dueño, quiero que cada propuesta sea creación nuestra y se
note distinta a la competencia, porque eso es lo que diferencia a la marca.

#### Criterios de aceptación

1. Cada propuesta DEBERÁ decir en una línea su **diferenciador**: qué tiene
   que no tenga ninguno de los más vendidos de su búsqueda.
2. El sistema NO DEBERÁ mandar a Gemini fotos ni modelos de la competencia.
   El concepto se describe con palabras y con el lenguaje de la línea.
3. SI un concepto se parece en forma a un producto de la competencia revisado
   en la fase 2 ENTONCES el sistema DEBERÁ descartarlo o rehacerlo, y decirlo.
4. El sistema NO DEBERÁ proponer marcas, logotipos ni personajes de terceros.
5. La ronda DEBERÁ ser diversa: no más de 3 propuestas de la misma categoría
   ni de la misma idea de forma.

### Requisito 4 — Propuestas con imagen de concepto

**Historia:** Como dueño, quiero ver cada idea como imagen antes de decidir,
para elegir con los ojos y no con fichas de texto.

#### Criterios de aceptación

1. CUANDO se generan las propuestas ENTONCES cada una DEBERÁ llevar al menos
   una imagen de concepto generada por Gemini a partir de texto, con la
   estética de Savia Raíz y el material real (PLA mate, colores de la línea).
2. El concepto DEBERÁ respetar los límites de impresión de
   `referencias/limites-de-diseno.md`. Una forma que pida soportes o que no
   quepa en la placa DEBERÁ ir en rojo y decir por qué.
3. CUANDO se presentan ENTONCES el sistema DEBERÁ entregar un reporte visual
   con las imágenes, la ficha, el semáforo, el costo estimado y el puntaje, y
   pausar para que el usuario elija de 1 a 3.
4. El sistema DEBERÁ registrar cuántas imágenes pidió a Gemini y su costo.
   La llave DEBERÁ seguir fuera del repo.

### Requisito 5 — Maqueta 3MF fiel al concepto

**Historia:** Como dueño, quiero que el modelo reproduzca lo que aprobé en la
imagen, para no publicar algo distinto a lo que elegí.

#### Criterios de aceptación

1. CUANDO se modela una propuesta elegida ENTONCES el sistema DEBERÁ mostrar
   el mosaico completo de `precheck.py` junto a la imagen de concepto, con una
   lista de diferencias.
2. SI algo del concepto no se puede imprimir ENTONCES el sistema DEBERÁ decir
   qué cambia y regenerar el concepto ajustado, para que la imagen y la pieza
   vuelvan a coincidir.
3. El sistema DEBERÁ escribir el `.3mf` del catálogo solo después del visto
   bueno del usuario sobre el mosaico, nunca en la misma respuesta en que lo
   pide.

### Requisito 6 — Publicar sin imprimir antes

**Historia:** Como dueño, quiero publicar en cuanto tengo el 3MF y las
imágenes, sin imprimir primero, para no gastar filamento en ideas que nadie
compra.

#### Criterios de aceptación

1. CUANDO el `.3mf` está aprobado ENTONCES el sistema DEBERÁ preparar la
   publicación de Mercado Libre: 3 títulos a elegir, precio dentro de la
   banda con costo y margen a la vista, ficha y fotos.
2. Las fotos DEBERÁN salir de `fotos_gemini.py` a partir del render del
   modelo, no de la imagen de concepto. La ficha dice la verdad de la pieza.
3. Las medidas DEBERÁN salir del modelo. Peso y tiempo DEBERÁN salir del
   laminador y quedar registrados como **estimados** hasta la primera
   impresión.
4. La publicación DEBERÁ declarar un tiempo de entrega que alcance para
   imprimir bajo pedido (`⚠️ por confirmar` en el diseño qué campo de ML lo
   permite).
5. El sistema DEBERÁ publicar por API solo con un «sí» explícito del usuario.

### Requisito 7 — Plan de publicidad para despegar

**Historia:** Como dueño, quiero un plan de anuncios para cada producto
nuevo, para que tenga visitas desde el primer día.

#### Criterios de aceptación

1. CUANDO la publicación existe ENTONCES el sistema DEBERÁ proponer un plan de
   despegue: presupuesto diario, duración, palabras clave y qué mirar
   (visitas, clics, ventas, neta por venta). Lo medido de publicidad en el
   estudio de mercado DEBERÁ servir de referencia.
2. El plan DEBERÁ incluir una regla de corte: cuándo apagar o ajustar si no
   hay ventas.
3. El sistema NO DEBERÁ activar ni cambiar anuncios ni gastar sin la
   aprobación del usuario.

### Requisito 8 — Con la primera venta, se imprime

**Historia:** Como dueño, quiero imprimir cuando ya entró la primera venta y
corregir la ficha con lo real.

#### Criterios de aceptación

1. CUANDO entra la primera venta de un producto publicado sin imprimir
   ENTONCES el seguimiento DEBERÁ avisarlo como lo primero que toca, con el
   plazo de entrega que queda.
2. CUANDO se registra la impresión ENTONCES el sistema DEBERÁ guardar gramos y
   horas reales. SI difieren de la ficha ENTONCES DEBERÁ proponer corregirla.
3. Después de la impresión, el sistema DEBERÁ proponer cambiar la foto
   principal por una foto real.
4. El seguimiento de las semanas 2, 4 y 6 y el veredicto DEBERÁN seguir como
   hoy.

### Requisito 9 — La skill se prueba de verdad

**Historia:** Como dueño, quiero que el cambio se compruebe corriendo la skill
con mis datos, para recibir de una vez las ideas de productos nuevos.

#### Criterios de aceptación

1. CUANDO la skill queda ajustada ENTONCES el sistema DEBERÁ correrla con
   datos reales de las fases 0 a 3 y entregar el reporte de propuestas con
   sus imágenes.
2. Cada criterio de los requisitos 1 a 4 DEBERÁ quedar marcado ✅ o ❌ con su
   evidencia en `tasks.md`. Los requisitos 5 a 8 DEBERÁN quedar comprobados
   leyendo el texto de la skill, porque piden un producto elegido.
