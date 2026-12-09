# Levantar la galería en tu Mac

Guía corta para encender el Catálogo 3D de Savia Raíz en local, saber dónde
corre y qué hacer cuando algo falla.

## 1. Lo que necesitas

| Qué | Para qué | Cómo saber si ya está |
|---|---|---|
| Python 3.10 o más nuevo | Corre la galería (solo biblioteca estándar, no se instala nada) | `python3 --version` |
| La carpeta de diseños `~/Desktop/own design 3d` | Los `.3mf` que muestra la galería | Que exista en el Escritorio |
| Bambu Studio | El botón «Abrir en Bambu Studio» | Que esté en Aplicaciones |
| Node.js (opcional) | Solo para la prueba del script de la hoja | `node --version` |

## 2. Encenderla

En la Terminal:

```bash
cd ~/Desktop/codigo/Catalogo3D
```

```bash
python3 catalog3d.py
```

Se abre sola en el navegador, en **http://127.0.0.1:8770/**. En la terminal
verás un recuadro con la carpeta, cuántos `.3mf` encontró y la dirección.

- **Otra carpeta de diseños:** `python3 catalog3d.py "/ruta/a/tu/carpeta"`
- **Apagarla:** `Ctrl+C` en esa misma terminal. Si cierras la terminal, se
  apaga también.
- La terminal tiene que quedarse abierta mientras la uses.

### Si trabajas en una copia de Claude (worktree)

Cuando Claude hace cambios todavía sin fusionar a `main`, viven en
`.claude/worktrees/<nombre>/`. Para ver esa versión, entra a esa carpeta en
lugar de la principal y corre el mismo comando:

```bash
cd ~/Desktop/codigo/Catalogo3D/.claude/worktrees/<nombre>
```

```bash
python3 catalog3d.py
```

Al cerrar la tarea (PR + merge) los cambios pasan a `main`; ahí vuelves a la
carpeta principal y haces `git pull`.

## 3. Lo que vive fuera del repo

La galería guarda todo en `~/.catalogo3d/` (permisos 600). El repo es
público: nada de esto se copia ni se sube.

| Archivo o carpeta | Para qué | Si falta |
|---|---|---|
| `ml_credenciales.json`, `ml_token.json` | «La semana» en Mi negocio y las facturas de MercadoLibre | La galería abre igual; la semana pide iniciar sesión con `python3 .claude/skills/colecta-full/scripts/login.py` |
| `finanzas/` | Compras, deuda, conexión con la hoja de Google y facturas | Se crea solo al registrar la primera compra |
| `semanas/` | Una ficha por semana de MercadoLibre | Se llena sola: el reloj interno revisa cada 15 min y cada domingo a las 20:00 guarda la semana |
| `gemini_key` | Fotos y logos con Gemini (`generadores/fotos_gemini.py`) | Solo fallan esos scripts |

Las facturas también se copian a `~/Desktop/SAVIA RAIZ/Facturas/AAAA-MM Mes/`.

## 4. La hoja de Google

1. En la galería: **Finanzas › «Ver o cambiar la conexión»**.
2. **«Copiar script»** (ya trae tu clave; la copia del repo no la trae).
3. En la hoja: **Extensiones › Apps Script**, borrar todo, pegar y guardar.
4. **Implementar › Gestionar implementaciones › lápiz › Versión: «Nueva
   versión» › Implementar**. La URL no cambia.

Cada vez que la galería sube la versión del script (hoy: 4), se repite del
paso 2 al 4. La galería avisa cuando la hoja tiene una versión vieja.

## 5. Comprobar que todo está bien

```bash
python3 pruebas_galeria.py
```

```bash
node pruebas_script_hoja.js finanzas_sheets.gs
```

La primera debe terminar en `OK`; la segunda, en «todo bien». Las pruebas
usan datos inventados y una carpeta temporal: no tocan tus datos reales.

## 6. Cuando algo falla

| Síntoma | Qué pasa | Qué hacer |
|---|---|---|
| «El puerto 8770 ya está ocupado» | Ya hay otra galería prendida | Usa la que ya está abierta, o apágala con `kill $(lsof -ti tcp:8770)`. Si no, la galería toma sola el siguiente puerto libre (8771, 8772…) y lo dice en la terminal |
| «No existe la carpeta» | No encuentra `~/Desktop/own design 3d` | Pásale la ruta: `python3 catalog3d.py "/ruta"` |
| No veo «La semana» ni «Facturas del mes» | Estás corriendo la carpeta principal y los cambios siguen en un worktree | Corre la del worktree (sección 2) o espera al merge |
| La semana dice «MercadoLibre pide volver a entrar» | El token venció | `python3 .claude/skills/colecta-full/scripts/login.py`: te da una URL; autorizas y corres el mismo comando con el código `TG-…` que te devuelve |
| La semana dice «MercadoLibre pidió una pausa» | Demasiadas consultas seguidas | Esperar unos minutos; se vuelve a intentar sola |
| La semana dice «Sin internet» | No hay red | Muestra lo último guardado; se pone al día cuando vuelva la red |
| La hoja no se actualiza | Script viejo o sin publicar la nueva versión | Sección 4 |
| No se abre el navegador | Pasa a veces al arrancar desde otro programa | Abre a mano http://127.0.0.1:8770/ |

¿Qué galería está prendida y desde qué carpeta?

```bash
lsof -nP -iTCP -sTCP:LISTEN | grep -i python
```
