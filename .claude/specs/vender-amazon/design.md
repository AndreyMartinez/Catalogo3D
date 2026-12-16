# Diseño — Vender en Amazon México

## Resumen

Un skill nuevo, `vender-amazon`, que **orquesta tres fuentes** y aporta lo
que ninguna de ellas sabe: cómo cobra Amazon a este negocio y cuándo un
anuncio deja de pagar.

1. **El conector oficial «Amazon Selling Partner»** (plugin instalado, MCP en
   `sellingpartner-ai.amazon.com/mcp`, autorizado con el OAuth de Seller
   Central) para leer ventas, visitas, publicaciones y el cierre del mes, y
   para cambiar precios con vista previa y aprobación.
2. **El navegador integrado** para lo que ningún API nos da: el desglose de
   cada venta (Vista de transacciones), los anuncios (consola de Amazon Ads)
   y el botón «Solicitar una reseña».
3. **Un script de cálculo sin red, `margen.py`**, con las reglas de Easy Ship,
   retenciones y comisión, y la regla de corte de anuncios.

El hallazgo que ordena el diseño: **con el conector oficial ya no hace falta
un cliente propio de la SP-API**. Lo que la sesión del 19 al 24 de noviembre
resolvió con scripts temporales (reporte de tráfico, estado de oferta, PATCH
de precio) lo hacen herramientas del conector, con su propia vista previa y
sin credenciales en disco. Lo que queda como código nuestro es aritmética
del negocio, que no necesita red ni secretos. El skill deja de depender del
PR #34 (`publicar-amazon`), que sigue siendo para publicar.

### Lo que se investigó

- **Plugin «Amazon Selling Partner»** (12 skills, 3 comandos). Herramientas
  que usan sus skills, llamadas por el conector (directo o por el
  meta-tool `call_tool`):
  - `analytics_getMetricMetadata` → IDs reales de métricas (inventario,
    tráfico, ventas), columnas agrupables. `seller-analytics` exige
    descubrirlas antes de consultar: nunca adivinar nombres.
  - `analytics_getMetricData` → valores por rango, filtro, agrupación y
    cubeta de tiempo (sesiones, vistas, unidades por ASIN y día).
  - `sales_getOrderMetrics` → unidades y ventas por ventana, por SKU.
  - `listings_searchListingsItems` → estado, oferta, atributos, issues
    (`includedData=summaries,offers,attributes,issues`).
  - `listings_patchListingsItem` → cambios con `VALIDATION_PREVIEW` primero
    y aprobación; incluye `purchasable_offer`.
  - `finances_monthEndClosing(year, month, entityId)` → cierre de un mes
    **completado**: ingresos netos, liquidaciones, pagos y su estado. No da
    el desglose por pedido.
  - `fbaInventory_*`, `fbaInbound_*` (FBA: fuera de alcance hoy).
  - Skills útiles tal cual: `listing-searchability` (título, viñetas y
    palabras clave: atiende el problema de visibilidad del 11-19),
    `listing-troubleshooter`, `/sp-sales-drop`, `finance-month-end-closer`.
  - **No trae**: anuncios, solicitudes de reseña, estimación de tarifas ni
    precio que ve el comprador.
- **Lo medido en la sesión 11-19→24** (y la memoria `amazon-mexico`):
  - Desglose de un pago de pedido: lo que pagó el comprador (precio + envío),
    IVA retenido 8 % y ISR retenido 2.5 % sobre artículo + envío sin IVA,
    comisión ($0 durante la exención de vendedor nuevo) y aparte un cargo
    «Easy Ship shipping chargeback» igual al envío que pagó el comprador; el
    pago queda «Diferido» hasta la entrega. Ese desglose solo está en Seller
    Central → Pagos → Vista de transacciones (las cifras reales, en la
    memoria del canal, fuera del repo).
  - Debajo de $299 Amazon cobra el envío al comprador y lo pasa como tarifa
    de Easy Ship (neto $0 al vendedor); no existe casilla ni promoción de
    envío gratis; las plantillas de envío no lo cambian.
  - Reporte de tráfico con ~2 días de atraso; el precio nuevo tardó ~2 h en
    verse.
  - Consola de anuncios («Amazon Ads Agent»): crear en `/cb?entityId=…`,
    no dibuja nada con el panel del navegador oculto, la tabla pide
    ~1400 px, a veces 429 al cargar el creador (recargar).
    Medido el 2026-12-16: con el panel oculto la tabla sí sale con viewport
    de 1500 px y leyendo `document.body.innerText` (columnas a la derecha:
    hacer scroll horizontal por JS). El creador `/cb/sp` y la configuración
    de campaña se llenan por refs de `find`/`read_page`; los calendarios
    abren seis meses adelante y se retroceden con «previous month»; en
    Configuración el cambio de fecha se aplica con «Aplicar» y el de
    presupuesto con «Guardar».
  - Saldo de la promoción de vendedor nuevo: Facturación → Promociones →
    «Progreso de la oferta» (lo gastado) y «Recompensas» (el crédito ya
    otorgado). Ganar el crédito no es tenerlo: aparece tras el cierre de
    la oferta.
  - El nombre de una campaña no prueba qué anuncia: abrir el grupo de
    anuncios (`/cm/sp/campaigns/<id>/ad-groups/<id>/ads`) y leer los SKU.
  - Un SKU creado fuera de `publicar-amazon` no queda en `publicadas.json`
    ni en el catálogo multicanal: antes de decir que algo no está en
    Amazon, buscarlo por SKU/ASIN en la API o en el creador de campañas.
- **Cómo hacen los otros skills**: scripts `argparse` con pruebas `unittest`
  en `scripts/prueba_*.py`; costo de pieza desde
  `own design 3d/.catalogo3d_costos.json` y pesos desde
  `.catalogo3d_mercadolibre.json` (`estudio-mercado/scripts/semana.py`).

## Arquitectura

```mermaid
flowchart LR
  U[Usuario] --> S[SKILL vender-amazon]
  S -->|publicar| P[publicar-amazon]
  S -->|visibilidad, issues, cierre de mes| PS[skills del plugin]
  S -->|leer y cambiar| MCP[Conector Amazon Selling Partner]
  S -->|depósito por venta, anuncios, reseñas| B[Navegador integrado]
  S --> M[scripts/margen.py]
  M --> K[config.json]
  M --> C[(costos y pesos del catálogo)]
  S --> L[(~/.catalogo3d/amazon/ y memoria)]
```

Archivos:

- `.claude/skills/vender-amazon/SKILL.md` — procedimiento y reglas.
- `.claude/skills/vender-amazon/config.json` — números **públicos** de Amazon
  MX con fecha de medición y las reglas de corte (fracciones del margen).
- `.claude/skills/vender-amazon/scripts/margen.py` — cálculo sin red.
- `.claude/skills/vender-amazon/scripts/prueba_margen.py` — pruebas.
- `CLAUDE.md` — fila nueva en la tabla de skills y mención del conector.

## Componentes e interfaces

### Qué herramienta para cada pregunta

| Pregunta | Herramienta | Notas | Req. |
|---|---|---|---|
| ¿Cómo van ventas y visitas? | `analytics_getMetricMetadata` → `analytics_getMetricData` (sesiones, vistas, unidades por ASIN y día); `sales_getOrderMetrics` para unidades | Avisar el atraso de ~2 días; «sin dato» ≠ 0; diagnóstico visibilidad / conversión | 3 |
| ¿Por qué no me encuentran? | skill `listing-searchability` del plugin | Vista previa y «sí» por cambio | 1.4 |
| ¿Cuánto me queda por venta? | navegador: Pagos → Vista de transacciones → «Pago del pedido» + `margen.py venta` | Tabla estilo ML | 4.1–4.4 |
| ¿Cómo cerró el mes? | skill `finance-month-end-closer` | Solo meses completos | 4.2 |
| ¿Qué precio pongo? | `margen.py precio` (simula) → `listings_patchListingsItem` con vista previa → «sí» | Respaldo de `purchasable_offer` antes; confirmar con `listings_searchListingsItems` después | 5 |
| ¿Anuncio, sigo o apago? | navegador (consola) para gasto y clics + `margen.py corte` | Neta por día, no ACOS | 6 |
| ¿Qué pedidos tengo? | navegador: Pedidos → Administrar pedidos (pendientes y fecha límite); `listings_searchListingsItems` para stock | El conector no lista pedidos | 7.1, 7.3 |
| ¿Pido reseña? | navegador: detalle del pedido → «Solicitar una reseña» | Con «sí» por pedido | 7.2 |

### `margen.py` — comandos

```bash
S=.claude/skills/vender-amazon/scripts
python3 $S/margen.py precio <SKU> <precio> [<precio> …]      # retorno a uno o más precios
python3 $S/margen.py venta --pagado <total> --envio <envío> --retenciones <ret> \
        --comision <com> --easy-ship <cargo> --sku <SKU>    # tabla de una venta real
python3 $S/margen.py corte --gasto <gasto> --ventas <n> --margen <margen>   # veredicto
```

- **`precio`**: por cada precio, lo que paga el comprador (precio + envío
  según umbral y peso), retenciones, comisión hoy (exención) y después,
  Easy Ship neto, pieza + paquete y margen antes de anuncios. Cada renglón
  con su etiqueta medido / suposición. Con varios precios, columnas lado a
  lado (así se compara $198 contra $299).
- **`venta`**: recibe los montos que se leyeron en Seller Central, calcula
  depósito, resta pieza + paquete y da la ganancia; compara contra el
  depósito que dice Amazon y avisa si no cuadra por más de $1.
- **`corte`**: anuncio por venta = gasto ÷ ventas, y el veredicto con
  `reglas_corte`: < 0.5 × margen «seguir y subir», ≤ 1 × «bajar puja»,
  > 1 × «apagar»; 0 ventas con gasto ≥ 2 × margen «apagar», menos que eso
  «esperar».

Peso de la pieza: SKU → MLM (`~/.catalogo3d/amazon/publicadas.json`) → `.3mf`
con ese MLM en `.catalogo3d_mercadolibre.json` → `peso_g`. Si falta, el
supuesto del config, marcado. Sin red, sin credenciales, solo biblioteca
estándar.

### Fórmula

```
base           = (precio + envio_comprador) / 1.16
envio_comprador = 0 si precio ≥ umbral; si no, tabla comprador por peso
retenciones    = (iva + isr) × base
comision       = 0 mientras dure la exención; después tasa_categoria × precio / 1.16
easy_ship      = envio_comprador si precio < umbral (neto 0);
                 si no, tabla vendedor por banda de precio y peso
deposito       = precio + envio_comprador − retenciones − comision − easy_ship
pieza          = peso_g / 1000 × precio_kg + paquete
margen         = deposito − pieza
```

Ejemplo a $198 con envío $44.03 (debajo del umbral): base 208.65, retenciones
0.105 × 208.65 = 21.91, depósito 242.03 − 21.91 − 0 − 44.03 = 176.09. La
fórmula cuadró a ±$0.01 con un depósito real medido en Seller Central.

### `SKILL.md` — secciones

1. Cuándo usarlo; cuándo pasar a `publicar-amazon` o a un skill del plugin.
2. Antes de empezar: ¿está autorizado el conector? (si no, decir cómo y
   seguir con navegador y cálculos); leer `publicadas.json`, `campanas.json`
   y la memoria del canal.
3. Cómo cobra Amazon (con fecha, y «si tiene más de 30 días, vuelve a
   medirlo»).
4. Ventas y visitas con el conector.
5. Cuánto me queda por venta (receta del navegador + `margen.py venta`) y el
   mes (`finance-month-end-closer`).
6. Precio y envío: `margen.py precio`, las alternativas al «envío gratis»,
   respaldo, vista previa del conector, «sí», confirmar a las horas.
7. Anuncios: qué producto (ventas y anuncio por venta en ML), crear en la
   consola, leer gasto y clics, `margen.py corte`, sin cupones ni promos por
   defecto.
8. Pedidos y reseñas.
9. Después de cada decisión: `campanas.json`, memoria, revisión programada,
   corregir el skill si Amazon cambió.
10. Qué no entra al repo.

## Datos

**En el repo — `config.json`** (públicos: tarifas de Amazon y tasas de ley):

```json
{
  "medido": "2026-11-24",
  "umbral_envio_gratis": 299,
  "retencion": {"iva": 0.08, "isr": 0.025},
  "comision": {"exencion_vendedor_nuevo": true, "categoria": {"CADDY": 0.15}},
  "easy_ship": {
    "comprador": [[0.5, 44.03], [1, 58.59], [2, 78.33]],
    "vendedor": [
      {"desde": 150, "hasta": 298, "tabla": [[0.3, 35], [0.5, 36], [1, 38], [9, 39]]},
      {"desde": 299, "hasta": 498, "tabla": [[0.3, 53], [0.5, 56], [1, 59.5], [2, 67]]},
      {"desde": 499, "hasta": null, "tabla": [[0.3, 66], [0.5, 70], [1, 74], [2, 84]]}
    ]
  },
  "reglas_corte": {"subir_bajo": 0.5, "apagar_sobre": 1.0, "sin_venta_margenes": 2.0},
  "supuestos": {"peso_pieza_g": 130, "peso_envio_kg": 0.5}
}
```

**Fuera del repo** (`~/.catalogo3d/amazon/`, 700/600):

- `publicadas.json` (existe): SKU → MLM, ASIN, precio.
- `campanas.json` (nuevo; lo escribe Claude al lanzar o cambiar):
  `[{id, nombre, productos, presupuesto, puja, inicio, fin, revision}]`.
- `respaldo_precio_<SKU>_<fecha>.json` antes de cada cambio de precio.
- `ventas.json` (nuevo): una fila por venta con el desglose leído en Seller
  Central y la ganancia de `margen.py venta`; es la historia que convierte
  los supuestos en medidos.

## Errores

| Qué falla | Qué ve el usuario |
|---|---|
| Conector sin autorizar | «Autoriza el conector Amazon Selling Partner (OAuth de Seller Central) para leer ventas y precios»; sigue con navegador y cálculos. |
| Herramienta del conector con error o sin permiso | Qué no se pudo leer y el camino alterno en Seller Central; no reintenta en bucle. |
| `analytics` sin los últimos días | «sin dato (atraso ~2 días)», nunca 0. |
| Vista previa del PATCH inválida | Enseña los issues; no aplica; el respaldo se queda. |
| La consola o Seller Central no dibujan con el panel oculto | Pedir mostrar el panel (Cmd+Shift+B); no reportar ceros. |
| `margen.py` sin peso o costo | Usa el supuesto y lo marca «suposición». |
| `margen.py venta` no cuadra con el depósito de Amazon | Muestra la diferencia; un cargo nuevo de Amazon es motivo para corregir el skill. |

## Pruebas

`scripts/prueba_margen.py` (`unittest`, sin red):

- `venta` y `precio` reproducen el ejemplo de $198 + $44.03: depósito $176.09 ± 0.02.
- `precio 198` da envío al comprador $44.03 y Easy Ship neto 0; `precio 299`
  da envío 0 y Easy Ship de la banda $299–498.
- Comisión $0 con exención y 15 % sin IVA sin ella.
- `corte` en los bordes: 0.5×, 1×, sin venta con 2× y con menos.
- Sin peso en el catálogo usa el supuesto y lo marca.

A mano, con el conector autorizado: ventas y visitas del 19-11 al 24-11
contra lo que dan los scripts de la sesión (cifras en la memoria del canal);
vista previa de un
cambio de precio sin aplicarlo. Y `git grep` de números de pedido, ID de
campaña y `ENTITY` no encuentra nada en el repo.

## Decisiones

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Lecturas y cambios por el conector oficial | Cliente propio (`sp_api.py` del PR #34 o los scripts de la sesión) | Sin credenciales en disco, con vista previa y permisos de Seller Central; un cliente menos que mantener. |
| Delegar en los skills del plugin (visibilidad, cierre de mes, diagnóstico) | Reescribirlos | Ya existen y los mantiene Amazon. |
| Nuestro código = solo cálculo sin red | Script con red | Lo que el plugin no sabe es la aritmética del negocio; sin red se prueba entero. |
| Desglose por venta, anuncios y reseñas en navegador | Pedir roles extra o registrar la app en Amazon Ads | El conector no los trae; los trámites son decisión del usuario. Se anota como mejora. |
| Números de Amazon en `config.json` con fecha | En el SKILL o en el código | Un lugar, y la fecha dice cuándo volver a medir. |
| Reglas de corte como fracción del margen | Montos fijos | Siguen valiendo si cambia el precio o termina la exención. |
| Datos del negocio en `~/.catalogo3d/amazon/` y memoria | En el repo | El repo es público. |
| Skill aparte de `publicar-amazon` | Juntarlos | Frontera clara: antes y después de `BUYABLE`; el PR #34 se fusiona o no por su lado. |
