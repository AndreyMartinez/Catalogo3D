# Diseño — Rediseño de la galería y pestaña Finanzas

## Resumen

Tres piezas que se pueden construir y probar por separado:

1. **Etapas en vez de pestañas sueltas.** Una etapa es una carpeta. Cargados es
   «todo lo que no está en otra etapa», así las subcarpetas de producto
   (`portacubiertos/`, `Porta controles/`…) siguen funcionando sin moverlas.
2. **Un solo «mover»** en el servidor que sirve para cualquier destino.
   Generaliza el `mover_a_pruebas` que ya existe, que ya hace lo difícil
   (llevarse los hermanos `.bak`/`.png`/`.stl` y no pisar nada).
3. **Finanzas en un módulo aparte** (`finanzas.py`). Lleva un registro local
   privado y lo **refleja entero** en Google Sheets.
4. **Deuda = compras a crédito + abonos aparte.** El saldo de cada compra no se
   guarda: se calcula de los abonos. Un abono del día es una sola entrada con
   sus partes (cuánto fue a cada compra), así se puede borrar entero y la
   cascada se rehace sola.

Lo que ordena la parte de Sheets: la conexión no lleva OAuth ni Google Cloud.
Firmar con la cuenta de servicio de Google pide RSA, y eso no está en la
biblioteca estándar. El flujo OAuth sí se podría, pero pide crear un proyecto
en Google Cloud. En cambio se usa un **Apps Script dentro de la propia hoja**,
publicado como aplicación web. La galería le manda las compras por HTTPS con
`urllib` y una clave secreta. Se configura en cinco minutos desde la galería y
no hace falta instalar nada.

## Lo que ya existe (investigado)

| Pieza | Dónde | Nota |
|---|---|---|
| Página completa (HTML+CSS+JS en un string) | `catalog3d.py:950` `pagina_html()` | ~1,950 líneas de página; 8 pestañas en `<header>` (`:1270`) |
| Filtro de pestañas | JS `activos()` `:1464`, `esMio()`, `cambiarVista()` `:2175` | «Por cargar»/«Con información» ya son `tieneInfo(d)` sobre la misma lista |
| Mover con hermanos | `mover_a_pruebas()` `:415` | Hermanos = mismo nombre + `.` (`gato.png`, `gato.3mf.v2.bak`); si uno choca no mueve ninguno |
| Datos que siguen al diseño | `migrar_ml()` `:728` | Llave = ruta relativa en `.catalogo3d_mercadolibre.json` |
| Ventas del mes | `.catalogo3d_negocio.json`, `_normalizar_venta()` `:589` | Guarda `archivo`; hoy **no** se migra al renombrar → se arregla aquí |
| Selección múltiple y barra flotante | JS `seleccion`, `actualizarBarra()` `:1519` | Hoy el lote solo mueve desde Descargas |
| Rutas seguras | `_resolver_relativo()` `:306` | Se reutiliza para origen y destino |
| Marca | `marca/logo_oficial.jpg`, crema `#F1EDE2`, carbón `#1D1913`, rosa `#C97380` | En el repo; la galería lo sirve desde ahí |
| Pruebas automáticas de la galería | — | No hay; se agrega `pruebas_galeria.py` (unittest, stdlib) |

## Arquitectura

```mermaid
flowchart LR
  subgraph pagina["Página (catalog3d.py → pagina_html)"]
    NAV[Barra lateral<br>Catálogo · Taller · Negocio]
    GRID[Tarjetas + menú ⋯]
    MOV[Diálogo «Mover a…»]
    FIN[Pestaña Finanzas]
  end
  subgraph servidor["catalog3d.py (Handler)"]
    API1["/api/designs (+ etapas, subcarpetas)"]
    API2["/api/mover_a · /api/carpeta_nueva"]
    API3["/api/finanzas/*"]
  end
  F[finanzas.py]
  D[(~/Desktop/own design 3d)]
  P[("~/.catalogo3d/finanzas/<br>compras.json · comprobantes/ · sheets.json")]
  GS[["Google Sheets<br>«Compras Savia Raíz»<br>Apps Script /exec"]]
  NAV --> GRID --> MOV --> API2 --> D
  FIN --> API3 --> F --> P
  F -->|"POST {secreto, accion}"| GS
```

### Navegación y diseño visual (Req. 1, 2)

```
┌──────────────┬─────────────────────────────────────────────────┐
│ (sello Arepo)│  Cargados · 38        [ buscar…      ]          │
│ Savia Raíz   │  Todos 38 · Faltan datos 6 · Completos 32       │
│              │ ┌────────┐┌────────┐┌────────┐┌────────┐        │
│ CATÁLOGO     │ │ ☐   ⋯  ││        ││        ││        │        │
│ ● Cargados 38│ │ miniat.││        ││        ││        │        │
│   En prueba 24│ │        ││        ││        ││        │        │
│   Empresarial│ │Nombre  ││        ││        ││        │        │
│   Desahuciad.│ │124 g·$33·$64·+$31 ││        ││        │        │
│ TALLER       │ │[faltan datos]     ││        ││        │        │
│   Crear      │ └────────┘└────────┘└────────┘└────────┘        │
│   Descargas  │                                                 │
│ NEGOCIO      │                                                 │
│   Mi negocio │                                                 │
│   Finanzas   │                                                 │
│ ──────────── │                                                 │
│ Filamento/kg │                                                 │
│ Paquetería ⚙ │                                                 │
└──────────────┴─────────────────────────────────────────────────┘
```

- **Barra lateral** fija de 232 px con el sello, los tres grupos y, abajo, los
  dos ajustes globales que hoy viven en la cabecera (filamento/kg y
  paquetería). Por debajo de 860 px la barra pasa arriba como una tira
  horizontal desplazable y los ajustes se van a un botón ⚙.
- **Sello**: `GET /marca/logo` sirve `marca/logo_oficial.jpg`. Si no
  existe, se muestra solo el texto «Savia Raíz».
- **Conteo** junto a cada etapa (Req. 1.7), calculado de la misma lista.
- **Paleta**: fondo crema `#F1EDE2`, tarjetas `#FFFDF8`, texto carbón
  `#1D1913`, acento rosa `#C97380` (etapa activa, botones principales) y verde
  `#3f7d5a` solo para ganancia positiva. Sombras suaves y radio de 14 px.
- **Tarjeta**: miniatura cuadrada; casilla arriba a la izquierda y menú `⋯`
  arriba a la derecha (Abrir en Bambu, Renombrar, Mover a…, Vincular ML, Ver
  en ML, Eliminar). Debajo, el nombre y **una fila**: peso · costo · retorno ·
  ganancia. Si faltan datos, una etiqueta «faltan datos» (Req. 2.4). El panel
  de costos que ya existe se abre al tocar la fila de números; adentro no
  cambia nada (Req. 2.5).
- **Renombrar** desde el menú pone el nombre en modo edición en el lugar
  (mismo `guardar(i)` de hoy). Eliminar sigue pidiendo confirmación.
- **Búsqueda** (Req. 1.9): campo arriba del grid que filtra `listaVista` por
  `nombre` sin acentos ni mayúsculas.
- **Última pestaña** (Req. 1.8): `localStorage['galeria.vista']` y
  `['galeria.filtro']`.

Vistas JS (renombre de las claves de `vista`):

| Clave nueva | Antes | Lista |
|---|---|---|
| `cargados` | `mios` + `pendientes` + `cargados` | `etapa(d)==='cargados'`, luego `filtro` todos/faltan/completos |
| `prueba` | `pruebas` | `etapa(d)==='prueba'` |
| `empresarial` | `corporativo` | `etapa(d)==='empresarial'` |
| `desahuciados` | — | `etapa(d)==='desahuciados'` |
| `crear`, `descargas`, `negocio` | igual | igual |
| `finanzas` | — | panel propio |

## Componentes e interfaces

### Servidor — etapas y mover (`catalog3d.py`)

```python
ETAPAS = {            # clave -> carpeta de primer nivel
    "prueba":       "Pruebas de productos",
    "empresarial":  "Corporativo",       # la etiqueta dice Empresarial
    "desahuciados": "Desahuciados",
}

def etapa_de(subcarpeta: str) -> str
    # 'prueba' | 'empresarial' | 'desahuciados' | 'cargados'
    # mira solo el primer tramo: "Corporativo/Stratboost" es empresarial

def destinos(carpeta) -> list[dict]
    # [{"ruta": "", "etiqueta": "Cargados (raíz)", "etapa": "cargados"},
    #  {"ruta": "portacubiertos", "etiqueta": "Cargados › portacubiertos", ...},
    #  {"ruta": "Pruebas de productos", "etiqueta": "En prueba", ...}, ...]
    # Subcarpetas de primer nivel que no son etapa ni empiezan con «_».

def mover_diseno(carpeta, archivo, destino_rel) -> (ok, msg, final, movidos)
    # = mover_a_pruebas generalizado. destino_rel "" = raíz.
    # movidos = [[origen_rel, destino_rel], ...] de todos los hermanos,
    # para que Deshacer los regrese uno por uno.

def mover_lote(carpeta, archivos, destino_rel) -> list[resultado]

def crear_subcarpeta(carpeta, nombre) -> (ok, msg, ruta)
    # solo primer nivel, sin / \ : * ? " < > |, sin «_» al inicio,
    # no puede llamarse como una etapa

def migrar_datos(carpeta, viejo, nuevo)
    # migrar_ml + reescribe d["archivo"] en las ventas de cada mes de
    # .catalogo3d_negocio.json. Lo usan rename, mover y deshacer.
```

`mover_a_pruebas` queda como `mover_diseno(..., ETAPAS["prueba"])` y desaparece
`/api/mover_pruebas`. `escanear` agrega `d["etapa"]`. `/api/designs` agrega
`"destinos": destinos(carpeta)` y `"etapas": ETAPAS`.

Endpoints nuevos (POST JSON):

| Ruta | Cuerpo | Respuesta |
|---|---|---|
| `/api/mover_a` | `{archivos:[...], destino:"Desahuciados"}` | `{ok, resultados:[{archivo, ok, mensaje, nombre_final, movidos}]}` |
| `/api/deshacer_mover` | `{movidos:[[o,d],...]}` | igual; mueve `d → o` en orden inverso y migra datos |
| `/api/carpeta_nueva` | `{nombre}` | `{ok, mensaje, ruta}` |

**Deshacer** (Req. 3.7): el aviso guarda `movidos` en memoria durante 8
segundos. Deshacer valida cada par con `_resolver_relativo` y no pisa nada: si
alguien ya puso un archivo en el origen, ese par se reporta y se salta.

### Página — diálogo «Mover a…» (Req. 3)

Un modal con la lista de `destinos` agrupada por etapa. La etapa actual sale
deshabilitada. Abajo, «+ Nueva subcarpeta en Cargados» (Req. 3.8). Sirve igual
para una tarjeta (menú `⋯`) que para la selección (botón «Mover a…» en la
barra flotante, que ahora aparece en todas las etapas y no solo en Descargas).

### `finanzas.py` (nuevo, raíz del repo, solo stdlib)

```python
DIR = Path.home() / ".catalogo3d" / "finanzas"     # 700
REGISTRO = DIR / "compras.json"                    # 600
COMPROBANTES = DIR / "comprobantes"                # <id>.<ext>
CONEXION = DIR / "sheets.json"                     # 600 {url, secreto}

PROVEEDORES = ["MercadoLibre", "Amazon", "Tienda física", "Otro"]
CATEGORIAS  = ["Filamento", "Paquetería", "Insumos", "Equipo",
               "Herramienta y refacciones", "Publicidad", "Servicios",
               "Impuestos", "Otro"]
UNIDADES    = ["kg", "pieza", "paquete"]

def cargar() -> dict                   # {"compras": [...], "pendiente": bool}
def validar(c) -> (compra | None, errores: dict[campo, msg])
def guardar_compra(c) -> (ok, compra, errores)   # alta o edición por id
def borrar_compra(id) -> ok            # también borra su comprobante
def guardar_comprobante(id, nombre, b64) -> (ok, msg)  # pdf/jpg/png/heic ≤10 MB
def resumen_mes(compras, "2026-12") -> {total, por_categoria}
def a_csv(compras) -> str              # utf-8 con BOM, para que Excel lo abra bien
def leer_conexion() / guardar_conexion(url) -> genera secreto si no hay
def script_apps(secreto) -> str        # finanzas_sheets.gs con el secreto puesto
def sincronizar() -> {ok, mensaje, entraron, saltadas}
```

`catalog3d.py` lo importa como a `generadores/` (si falta, la pestaña muestra
un aviso). Endpoints:

| Ruta | Método | Uso |
|---|---|---|
| `/api/finanzas` | GET | `{compras, pendiente, conectado, catalogos:{proveedores,categorias,unidades}}` |
| `/api/finanzas/guardar` | POST | `{compra}` → `{ok, compra, errores}` |
| `/api/finanzas/borrar` | POST | `{id}` |
| `/api/finanzas/comprobante` | POST | `{id, nombre, base64}` |
| `/api/finanzas/comprobante?id=` | GET | sirve el archivo (solo ids del registro) |
| `/api/finanzas/sincronizar` | POST | `{}` → resultado de `sincronizar()` |
| `/api/finanzas/conexion` | GET / POST | GET: `{conectado, script}`; POST `{url}` guarda y hace una prueba |
| `/api/finanzas/csv` | GET | descarga `compras-savia-raiz.csv` |

### Sincronización con Google Sheets (Req. 5)

```mermaid
sequenceDiagram
  participant P as Página
  participant S as catalog3d / finanzas.py
  participant G as Apps Script (/exec)
  P->>S: guardar compra
  S->>S: escribe compras.json, pendiente=true
  S-->>P: ok (la compra ya está a salvo)
  P->>S: sincronizar (en segundo plano)
  S->>G: {secreto, accion:"leer"}
  G-->>S: filas de todas las pestañas de año
  S->>S: filas sin id que no existan → compras nuevas
  S->>G: {secreto, accion:"reemplazar", compras:[todas]}
  G->>G: reescribe 2026, 2027… y Resumen
  G-->>S: ok
  S->>S: pendiente=false
  S-->>P: «Sincronizado · 1 entró desde la hoja»
```

- **Siempre reflejo completo** (`reemplazar`), no fila por fila. Es idempotente
  y así ediciones y borrados no necesitan seguimiento propio. Con cientos de
  compras al año, el cuerpo pesa unos pocos KB.
- **Leer antes de escribir**: lo que se haya capturado directo en Sheets (filas
  sin `id`) entra al registro antes de reescribir, así no se pierde (Req. 5.6).
  Para no duplicar, una fila sin id se compara contra el registro por
  `(fecha, concepto, monto)`. Lo que se edite en Sheets **sobre filas con id**
  se pisa, porque la galería manda (Req. 5.7). La fila 1 de cada hoja lo dice.
- **Columnas** de cada pestaña de año: Fecha · Proveedor · Categoría · Concepto
  · Cantidad · Unidad · Monto · $/kg · Factura · Nota · id. La pestaña
  **Resumen** usa fórmulas `SUMIFS` por mes × categoría que escribe el propio
  script.
- **`finanzas_sheets.gs`** se versiona en el repo **con `__SECRETO__` en lugar
  de la clave**. La galería lo enseña ya con la clave puesta para copiarlo. Se
  guarda la clave en `sheets.json` (600), nunca en el repo.
- **Configuración en pantalla** (Req. 5.3), cinco pasos con botón «Copiar
  script»: crear la hoja → Extensiones › Apps Script → pegar → Implementar ›
  Aplicación web (ejecutar como «yo», acceso «cualquiera») → pegar la URL
  `/exec` en la galería. Al pegarla se hace una prueba `leer` y se dice si
  quedó.
- **Redirección**: `/exec` contesta 302 hacia `script.googleusercontent.com`.
  `urllib` sigue el 302 de un POST convirtiéndolo en GET sin cuerpo, y eso es
  justo lo que espera Google. Es lo primero que se prueba en la tarea de
  Sheets.
- Llamadas con `timeout=20`. Se sincroniza al guardar, al borrar, al abrir la
  pestaña si `pendiente`, y con el botón «Sincronizar».

### Página — pestaña Finanzas (Req. 4, 6)

- Arriba: selector de mes (‹ diciembre 2026 ›), total del mes grande y una
  barra por categoría. Al lado, el estado de Sheets: «✓ Sincronizado»,
  «● 3 sin sincronizar · Sincronizar» o «Conectar Google Sheets».
- **Formulario** de una línea que se parte en dos en pantallas angostas. La
  fecha arranca en hoy. El proveedor y la categoría son botones-chip, no
  `<select>`, para capturar en dos clics. Si la categoría es Filamento, la
  unidad pasa a kg y aparece al instante «= $312/kg» (Req. 4.2). El
  comprobante se adjunta arrastrando o con 📎.
- **Lista del mes** ordenada por fecha, cada fila con ✎ y 🗑 (Req. 4.4); 📎
  abre el comprobante. Al editar, el formulario se llena con la fila.
- Botones al pie: «Traer de la hoja» (sincroniza y dice cuántas entraron y
  cuántas se saltaron) y «Descargar CSV».
- **Mi negocio** (Req. 6.2): una línea informativa «Compras registradas en el
  mes: $X → ver en Finanzas», leída de `/api/finanzas`. **No** entra en
  utilidad ni margen; eso es la siguiente tarea.

### Deuda (Req. 7)

Así lleva hoy la deuda el usuario en «Salvia gastos»: cada compra tiene
«Pendiente de pago» Sí/No y una celda «Abono» donde va sumando lo que recibe
cada día (`=633+555+1411+410+827`). Cuando una compra se cubre, lo que sobra
se lo pone a la siguiente. La galería hace esa misma cascada.

```mermaid
flowchart LR
  A["Abono del día<br>$300 · 5 dic"] --> R{"repartir()"}
  R -->|"$200 · termina"| C1["Filamento 29 nov<br>saldo 200 → 0 · pagada"]
  R -->|"$100 · empieza"| C2["Cajas 1 nov<br>saldo 900 → 800"]
  R -.->|"si sobra"| S["«Sobraron $X»<br>no se guarda"]
```

**`finanzas.py`, funciones nuevas** (todas puras salvo las que guardan):

```python
def saldos(datos) -> {id_compra: {"abonado", "saldo", "pagada_el"}}
def fila_de_pago(datos) -> [compra…]       # pendientes sin «meses», en orden
def repartir(datos, monto) -> (partes, sobrante)   # no guarda; vista previa
def abonar(fecha, monto, nota, compra=None) -> (ok, abono, sobrante, errores)
def borrar_abono(id) -> ok
def pagar_primero(id) -> ok                 # prioridad = mínima − 1
def deuda(datos) -> {total, terminando, fila, a_meses, por_mes, abonos}
```

- **Saldo** = `monto − Σ partes de esa compra` si la compra es a crédito; si
  no, 0. **Pagada el** = fecha del abono que la dejó en 0. Nada de esto se
  guarda, así borrar un abono regresa la compra a pendiente sin pasos extra
  (Req. 7.6, 7.7).
- **Fila de pago** (Req. 7.2): compras a crédito con saldo > 0 y sin `meses`.
  Orden: primero las que tienen `prioridad` (de menor a mayor), luego las que
  ya tienen abonos (la que se está terminando), luego por fecha y `creada`.
  «Pagar esta primero» le pone `prioridad = mínima − 1`.
- **`repartir`** recorre la fila: a cada compra le da `min(resto, saldo)`
  hasta acabar el dinero. Lo que quede es `sobrante` y no se guarda (Req. 7.5).
  La vista previa y el guardado usan la misma función; al guardar se recalcula
  bajo el candado y se devuelve el reparto real.
- **Abono directo** (Req. 7.8): `compra=id` hace un abono de una sola parte a
  esa compra, esté o no en la fila (así se paga la mensualidad de algo a
  meses). No puede pasar del saldo.
- **A meses** (Req. 7.9): `mensualidad = monto / meses`; `van =
  floor(abonado / mensualidad + 0.001)`; `faltan = meses − van`.
- **Por mes** (Req. 7.10): `entró` = Σ monto de compras a crédito con fecha
  en el mes; `abonado` = Σ partes de abonos con fecha en el mes; `cierre` =
  acumulado. Desde el primer mes con deuda hasta hoy, con los meses vacíos.
- **Gasto del mes** sigue siendo Σ monto de las compras del mes, a crédito o
  no; los abonos nunca entran ahí (Req. 7.11). `resumen_mes` no cambia.
- **Validación**: editar el monto de una compra por debajo de lo abonado, o
  pasarla de pendiente a pagada con abonos, se rechaza con «ya abonaste $X».
  Borrar una compra con abonos pide confirmación y quita sus partes; un abono
  que se queda sin partes se borra.

**Endpoints nuevos:**

| Ruta | Método | Uso |
|---|---|---|
| `/api/finanzas/abono` | POST | `{fecha, monto, nota, compra?, vista_previa?}` → `{ok, partes, sobrante, errores}` |
| `/api/finanzas/abono/borrar` | POST | `{id}` |
| `/api/finanzas/primero` | POST | `{id}` |
| `/api/finanzas/historial` | POST | `{accion:"ver", hoja}` / `{accion:"importar", hoja, categorias}` |

`GET /api/finanzas` suma `abonos` y `deuda` (lo que devuelve `deuda()`).

**Página:**

- **Formulario**: chips «Pagada · Pendiente» (Pagada por defecto). Con
  Pendiente aparece «a meses» (número, opcional).
- **Tarjeta Deuda**, tercera junto a «Compras del mes» y «Filamento»: saldo
  total, «Terminando: Filamento 29 nov · faltan $200» y botón **Abonar**.
- **Diálogo Abonar**: monto (grande), fecha (hoy), nota. Mientras se escribe
  el monto, pide la vista previa y la pinta como lista: «$200 terminan
  Filamento 29 nov · $100 empiezan Cajas 1 nov». Si sobra, lo dice en ámbar.
- **Vista Deuda** dentro de Finanzas (control «Compras · Deuda» bajo el
  encabezado):
  - columnas por mes con el saldo al cierre y, debajo, «+entró / −abonado»;
  - **fila de pago**: compra, fecha, saldo, barra de lo abonado, botones
    «Primero» y «Abonar» (directo);
  - **a meses**: «Impresora 3D · $2,000/mes · van 3 de 12», botón «Pagar
    mensualidad»;
  - **abonos**: fecha, monto, nota, a qué se repartió, 🗑.
- En la lista del mes, una compra con saldo lleva la etiqueta «debe $X».

**Sheets** (Req. 7.12, 7.13):

- Pestañas de año: columnas **Fecha · Proveedor · Categoría · Concepto ·
  Cantidad · Unidad · Monto · $/kg · Factura · Estado · Abonado · Saldo ·
  Meses · Nota · id**. Monto se queda en G para no mover el `SUMIFS` del
  Resumen. El script ahora lee las columnas **por encabezado**, no por
  posición.
- Pestaña **Deuda**, escrita con valores que calcula Python (no fórmulas):
  saldo total; fila de pago; compras a meses; abonos con su reparto
  («Filamento 29 nov $200 · Cajas 1 nov $100»); y cierre por mes.
- Los abonos solo se capturan en la galería. Una fila escrita en Sheets con
  Estado «Pendiente» y Abonado > 0 entra como compra a crédito con un abono
  directo en su fecha y la nota «desde la hoja».

### Usar la hoja que ya existe (Req. 8.1, 8.2)

El script guarda en `PropertiesService` qué pestañas creó: un mapa de nombre
lógico (`Resumen`, `Deuda`, `Por revisar`, `2026`…) a nombre real.

- Al crear una pestaña: si el nombre está libre, la usa; si existe y **no**
  está en el mapa, crea «Resumen (galería)» y lo anota en el mapa. Nunca
  limpia ni borra una pestaña que no esté en el mapa.
- `hojasDeAnio()` y el borrado de «Por revisar» solo miran el mapa.
- `leer` también solo mira el mapa: lo que tenga «Salvia gastos» no entra
  por «Traer de la hoja», solo por «Traer historial».
- `leer` contesta `version: 2`. Si la galería ve un script sin versión, dice
  «Tu script es viejo: vuelve a copiarlo» y no escribe.

### Historial de «Salvia gastos» (Req. 8.3–8.8)

```mermaid
sequenceDiagram
  participant P as Página
  participant S as finanzas.py
  participant G as Apps Script
  P->>S: historial {accion:"ver", hoja:"Salvia gastos"}
  S->>G: {accion:"valores", hoja}
  G-->>S: getValues() de la pestaña (fechas como yyyy-MM-dd)
  S->>S: leer_historial(valores) → compras propuestas
  S-->>P: vista previa: por mes, deuda vs «Total Deuda General», duplicadas
  P->>S: historial {accion:"importar", categorias:{fila: categoría}}
  S->>S: guarda compras + abonos (bajo candado), pendiente=true
  S->>G: sincronizar (como siempre)
```

- **El análisis lo hace Python** (`leer_historial(valores)`, pura), no el
  script; así se prueba sin Google con una copia de los valores.
- **Bloques**: una fila de encabezado es la que tiene una celda «Compra»; de
  ahí salen las columnas de Precio, Fecha, Pendiente de pago y Abono de dinero
  por nombre. El bloque sigue hasta el próximo encabezado. Se saltan las filas
  sin texto en «Compra»: son los subtotales y las vacías.
- **Mes** del bloque = el mes que más se repite en sus fechas, no el título
  (hay un segundo «Junio» que es julio). Una compra sin fecha toma el día 1 de
  ese mes y nota «sin fecha en la hoja».
- **Estado**: «Sí…» → a crédito, y si tiene Abono > 0 lleva un abono directo
  en la fecha de la compra con nota «historial»; «No» → pagada.
- **Categoría propuesta** por palabras del concepto: filamento → Filamento;
  impresora → Equipo; caja, bolsa, burbuja, paquete, plástico → Paquetería;
  tierra/tiera, humus, arena, tarro, semilla, obsequio, regalo, papel,
  opalina, etiqueta, sticker, hilo, vaso, joyero, cinta, textil → Insumos;
  luz, internet → Servicios; impuesto → Impuestos; repuesto → Herramienta y
  refacciones; lo demás → Otro. Proveedor: «Otro» (la hoja no lo dice).
- **Cuadre**: busca la celda «Total Deuda General» y compara contra la deuda
  que resultaría. Si no cuadra, dice la diferencia y qué filas la causan
  (por ejemplo un abono en una fila «No»).
- **Duplicadas**: misma `_clave` (fecha, concepto sin acentos, monto) que una
  compra del registro → se marcan y no se importan (Req. 8.7).
- **Diálogo**: tabla por mes con un `<select>` de categoría por fila (aquí sí
  `<select>`: es una revisión de una vez, no captura diaria), totales y la
  frase del cuadre. Botón «Importar N compras». Nada se guarda antes.
- La pestaña de origen solo se lee (`getValues`); el script no tiene ninguna
  acción que escriba fuera de su mapa (Req. 8.8).

## Datos

`~/.catalogo3d/finanzas/compras.json`:

```json
{
  "version": 1,
  "pendiente": false,
  "compras": [
    {
      "id": "c_3f9a1b2c4d",
      "fecha": "2026-12-04",
      "proveedor": "MercadoLibre",
      "categoria": "Filamento",
      "concepto": "PLA Bambu negro mate 4 rollos",
      "cantidad": 4, "unidad": "kg",
      "monto": 1249.00,
      "factura": true,
      "nota": "",
      "comprobante": "c_3f9a1b2c4d.pdf",
      "creada": "2026-12-04T18:20:11", "editada": null
    }
  ]
}
```

- `id`: `"c_" + secrets.token_hex(5)`. El monto es el total en pesos con IVA.
  `$/kg` no se guarda: se calcula al vuelo.
- `fecha` en ISO, así el mes sale de `fecha[:7]`, el mismo formato `RE_MES`
  que usa Mi negocio (Req. 6.1).
- Escritura atómica (`.tmp` + `os.replace`) bajo un candado, con permisos 600.
  El directorio se crea con 700.
- No se toca `.catalogo3d_negocio.json` salvo para migrar `archivo` de ventas
  al mover o renombrar.
- **Versión 2** agrega a cada compra `credito` (bool), `meses` (int o null) y
  `prioridad` (número o null), y al registro una lista `abonos`:

```json
{
  "id": "a_91c0de7f2b",
  "fecha": "2026-12-05",
  "nota": "depósito ML",
  "partes": [
    {"compra": "c_3f9a1b2c4d", "monto": 200.0},
    {"compra": "c_77ab01e9c3", "monto": 100.0}
  ],
  "creado": "2026-12-05T09:12:40"
}
```

  El monto del abono es la suma de sus partes. Un registro versión 1 se lee
  como versión 2 con `credito=false` y `abonos=[]`.

## Errores

| Qué falla | Qué ve el usuario |
|---|---|
| Destino con un archivo del mismo nombre | Toast «Ya existe «X.png» en Desahuciados». No se mueve ninguno de sus hermanos |
| Lote con fallos parciales | «Se movieron 4 · 1 no: …»; las que fallaron siguen seleccionadas |
| Ruta fuera de la carpeta / nombre de subcarpeta inválido | «Ruta no válida» / «Ese nombre no se puede usar» |
| Deshacer con el origen ocupado | «2 regresaron · 1 no: ya hay otro «X» en el origen» |
| Compra inválida | El campo se marca en rojo con su motivo y no se guarda |
| Comprobante > 10 MB o tipo raro | «Solo PDF o foto de hasta 10 MB». La compra se guarda sin él |
| Sin internet / Google tarda o falla | La compra queda guardada y el chip dice «● N sin sincronizar». Reintenta solo |
| Clave incorrecta o script viejo | «La hoja rechazó la clave: vuelve a copiar el script» |
| URL que no es `script.google.com/.../exec` | Se rechaza antes de guardarla |
| `finanzas.py` ausente | La pestaña Finanzas explica que falta el módulo; lo demás funciona |
| Abono ≤ 0 o abono directo mayor al saldo | «Falta $X para terminarla» y no se guarda |
| Abono sin deuda pendiente en la fila | «No hay compras pendientes en la fila» |
| Editar monto por debajo de lo abonado | «Ya abonaste $X a esta compra» |
| Pestaña de historial que no existe | «No encontré la pestaña «X» en la hoja» |
| Historial sin bloques reconocibles | «No encontré encabezados Compra / Precio / Fecha» |
| Script viejo (sin `version`) | «Tu script es viejo: vuelve a copiarlo» y no se escribe |

## Pruebas

`pruebas_galeria.py` (unittest, stdlib, carpetas temporales; sin red):

- `etapa_de` con raíz, `portacubiertos`, `Pruebas de productos`,
  `Corporativo/Stratboost` y `Desahuciados`.
- `mover_diseno`: se lleva `.bak`/`.vN.bak`/`.png`/`.stl`; choque = no mueve
  nada; destino fuera de la carpeta = rechazo; crea `Desahuciados/` al primer
  uso; `migrar_datos` mueve la llave de ML y el `archivo` de las ventas.
- Deshacer devuelve todo a su lugar y respeta choques.
- `crear_subcarpeta` rechaza `../x`, `_oculta` y `Desahuciados`.
- `finanzas.validar`: falta fecha/concepto/monto, monto ≤ 0 o texto.
- Mezcla de `leer`: fila sin id nueva entra; repetida por (fecha, concepto,
  monto) se salta; las filas con id no duplican. Se prueba con `urlopen`
  simulado.
- `a_csv` abre con BOM y separa con comas.
- `repartir`: termina la primera y pasa el resto; respeta `prioridad`; salta
  las de `meses`; devuelve sobrante; con fila vacía no reparte.
- `abonar` + `borrar_abono`: la compra cubierta pasa a pagada con la fecha del
  abono; al borrar regresa a pendiente con su saldo.
- Abono directo mayor al saldo se rechaza; editar monto bajo lo abonado se
  rechaza.
- `deuda()['por_mes']`: entró, abonado y cierre con meses vacíos en medio.
- `leer_historial` con una copia anonimizada de la forma de «Salvia gastos»
  (bloques, subtotales, segundo «Junio», compra sin fecha, «Si»/«No», abono
  parcial): compras, meses, deuda y cuadre correctos; segunda importación no
  duplica.
- Migración: un `compras.json` versión 1 se lee sin errores.
- Hoja versión 2 con `urlopen` simulado: un script sin `version` no conecta
  ni escribe; cada fila lleva estado, abonado y saldo; la pestaña Deuda llega
  en bloques parejos; una fila «Pendiente» de la hoja entra con su abono; un
  estado raro o un abonado mayor al monto se quedan por revisar.
- `finanzas_sheets.gs` corrido en node (`pruebas_script_hoja.js`, se salta si
  no hay node) contra una hoja de mentiras: «Resumen», «Deuda», «2026» y
  «Por revisar» ajenas quedan intactas y en su lugar; las propias salen como
  «X (galería)»; leer encuentra las columnas por encabezado aunque se meta una
  en medio; una pestaña propia renombrada sigue siendo suya; `valores` solo
  lee.

A mano en la galería:

- Navegar las 8 vistas y comprobar que los conteos cuadran (Cargados =
  total − prueba − empresarial − desahuciados).
- Mover un diseño a Desahuciados y deshacer.
- Renombrar, eliminar, peso manual, paquetería, Mi negocio y Crear siguen
  igual.
- Ancho de 375 px.

Contra Google, una vez con la hoja real del usuario («anotación de gastos y
base»): conectar sin que cambien «Costos», «Cotizaciones» ni «Salvia gastos»;
traer el historial y revisar que la deuda cuadre; registrar, editar y borrar
una compra; un abono del día que termine una compra y empiece otra; capturar
una fila directo en Sheets y traerla; probar sin wifi.

## Decisiones

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Etapa = carpeta de primer nivel; Cargados = el resto | Marcar la etapa en un JSON | El Finder y los skills ven lo mismo que la galería; las subcarpetas de producto no se tocan |
| «Corporativo» en disco, «Empresarial» en pantalla | Renombrar la carpeta | Lo eligió el usuario; no se rompen rutas en ML ni en skills |
| Un `mover_diseno` genérico | Un endpoint por etapa | Un solo camino probado; Deshacer sale gratis con la lista `movidos` |
| Apps Script como puente a Sheets | OAuth con proyecto en Google Cloud; cuenta de servicio | La cuenta de servicio pide RSA (fuera de stdlib); OAuth pide crear un proyecto. El script se configura en 5 minutos |
| Reflejo completo en cada sincronización | Agregar/editar fila por fila | Idempotente, sin estado por fila; borrar y editar funcionan solos |
| Registro local como fuente de verdad | Sheets como base | Funciona sin internet y con el repo público; los datos quedan en `~/.catalogo3d` |
| `finanzas.py` aparte | Meterlo en `catalog3d.py` | La galería ya pasa de 3,000 líneas; finanzas crecerá con el análisis de costos |
| Compras solo informativas en Mi negocio | Restarlas ya de la utilidad | Filamento comprado ≠ filamento gastado; mezclarlo es justo la siguiente tarea |
| Proveedor/categoría como chips | `<select>` | Dos clics por compra; capturar rápido es lo que hace que se use |
| Abonos como entradas propias con partes | Una celda «abonado» por compra, como en la hoja | Se puede borrar un abono del día entero y ver cómo se repartió; la deuda por mes sale de las fechas de los abonos |
| Saldo calculado, no guardado | Guardar `saldo` y `pagada` en cada compra | Un solo dato de verdad; borrar o editar un abono no deja saldos viejos |
| Compras a meses fuera de la cascada | Todas en la misma fila | Si no, el abono del día se iría a una impresora de decenas de miles antes que al filamento |
| Pestañas propias en `PropertiesService` | Reconocerlas por la nota de la fila 1 | Un texto lo puede borrar el usuario; el mapa no. Y así nunca se toca una pestaña ajena con el mismo nombre |
| Historial leído por Python | Que el script lo convierta | Se prueba sin Google y no hay lógica de negocio en el script |
| Importar una vez y dejar «Salvia gastos» intacta | Sincronizar con esa pestaña para siempre | Su forma (bloques por mes, subtotales, fórmulas a mano) no aguanta que la reescriba un programa |
