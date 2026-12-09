/**
 * Compras Savia Raíz — puente entre la galería (pestaña Finanzas) y esta hoja.
 * Versión 4.
 *
 * Se pega en Extensiones › Apps Script de tu hoja (puede ser la que ya usas
 * para tus gastos) y se implementa como Aplicación web (ejecutar como: tú;
 * acceso: cualquier usuario). La galería lo enseña ya con tu clave puesta en
 * SECRETO; la copia que vive en el repo no trae clave y así no contesta a nadie.
 *
 * Solo escribe en las pestañas que él mismo creó (las anota aparte). Si ya
 * tienes una pestaña con el nombre que usaría —«Resumen», por ejemplo—, no
 * la toca y crea «Resumen (galería)». Tus otras pestañas solo se leen cuando
 * la galería pide traer tu historial.
 *
 * La galería manda: cada sincronización lee sus pestañas, se queda con las
 * filas nuevas que escribiste ahí sin id, y luego las reescribe completas.
 * Al leer, a esas filas les pone «(leída)» en la columna id; al reescribir
 * solo quita las marcadas. Una fila que escribas mientras tanto se conserva
 * y entra en la siguiente sincronización.
 *
 *   {secreto, accion: "leer"}                     → {ok, version, filas}
 *   {secreto, accion: "reemplazar", compras,
 *    categorias, por_revisar, deuda}              → {ok, version}
 *   {secreto, accion: "valores", hoja}            → {ok, version, valores}
 *   {secreto, accion: "semanas", claves,
 *    semanas, ventas, opiniones}                 → {ok, version}
 *   {secreto, accion: "facturas", mes, filas}     → {ok, version}
 *
 * «semanas» y «facturas» reemplazan solo las filas de las semanas (o del
 * mes) que llegan; las demás se quedan como estaban.
 */

const SECRETO = '__SECRETO__';
const VERSION = 4;
const LEIDA = '(leída)';   // fila sin id que la galería ya leyó

const COLUMNAS = ['Fecha', 'Proveedor', 'Categoría', 'Concepto', 'Cantidad', 'Unidad',
                  'Monto', '$/kg', 'Factura', 'Estado', 'Abonado', 'Saldo', 'Meses',
                  'Nota', 'id'];
// lo que se lee de vuelta, por encabezado ($/kg y Saldo se calculan)
const CAMPOS = {
  'Fecha': 'fecha', 'Proveedor': 'proveedor', 'Categoría': 'categoria',
  'Concepto': 'concepto', 'Cantidad': 'cantidad', 'Unidad': 'unidad', 'Monto': 'monto',
  'Factura': 'factura', 'Estado': 'estado', 'Abonado': 'abonado', 'Meses': 'meses',
  'Nota': 'nota', 'id': 'id',
};
const COL_DINERO = ['Monto', '$/kg', 'Abonado', 'Saldo'];
const COL_TEXTO = ['Proveedor', 'Categoría', 'Concepto', 'Unidad', 'Factura', 'Estado',
                   'Nota', 'id'];
const CATEGORIAS = ['Filamento', 'Paquetería', 'Insumos', 'Equipo',
                    'Herramienta y refacciones', 'Publicidad', 'Servicios', 'Impuestos',
                    'Otro'];
const NOTA = 'Esta pestaña se llena desde la galería de Savia Raíz (pestaña Finanzas). ' +
             'Puedes agregar compras abajo dejando vacía la columna id (Estado: Pagada o ' +
             'Pendiente): entran a la galería con «Traer de la hoja». Los cambios a filas ' +
             'que ya tienen id se reemplazan.';
const POR_REVISAR = 'Por revisar';
const RESUMEN = 'Resumen';
const DEUDA = 'Deuda';
const CLAVE_MAPA = 'pestanas_galeria';

function doPost(e) {
  let pedido;
  try {
    pedido = JSON.parse(e.postData.contents);
  } catch (err) {
    return respuesta({ ok: false, error: 'json' });
  }
  // sin clave puesta (la copia del repo) no contesta a nadie
  if (!pedido || SECRETO.length < 20 || pedido.secreto !== SECRETO) {
    return respuesta({ ok: false, error: 'clave' });
  }
  const candado = LockService.getScriptLock();
  candado.waitLock(20000);
  try {
    if (pedido.accion === 'leer') {
      return respuesta({ ok: true, filas: leer() });
    }
    if (pedido.accion === 'reemplazar') {
      reemplazar(pedido.compras || [], pedido.categorias || CATEGORIAS,
                 pedido.por_revisar || [], pedido.deuda || null);
      return respuesta({ ok: true });
    }
    if (pedido.accion === 'valores') {
      const v = valores(pedido.hoja);
      if (v === null) {
        return respuesta({ ok: false, error: 'hoja',
                           pestanas: libro().getSheets().map(h => h.getName()) });
      }
      return respuesta({ ok: true, valores: v });
    }
    if (pedido.accion === 'semanas') {
      escribirSemanas(pedido.claves || [], pedido.semanas || [], pedido.ventas || [],
                      pedido.opiniones || []);
      return respuesta({ ok: true });
    }
    if (pedido.accion === 'facturas') {
      escribirFacturas(String(pedido.mes || ''), pedido.filas || []);
      return respuesta({ ok: true });
    }
    return respuesta({ ok: false, error: 'accion' });
  } finally {
    candado.releaseLock();
  }
}

/* Abrir la URL en el navegador solo dice que el puente está vivo. */
function doGet() {
  return ContentService.createTextOutput(
    'Puente de la galería Savia Raíz, versión ' + VERSION + '. Funciona.');
}

function respuesta(obj) {
  obj.version = VERSION;
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function libro() {
  return SpreadsheetApp.getActive();
}

/* ---------------- pestañas propias ---------------- */

/* Nombre lógico («Resumen», «2026»…) → id de la pestaña que creó este
   script. Por id y no por nombre: si renombras una, sigue siendo suya. */
function mapa() {
  try {
    return JSON.parse(PropertiesService.getScriptProperties().getProperty(CLAVE_MAPA) || '{}');
  } catch (err) {
    return {};
  }
}

function guardarMapa(m) {
  PropertiesService.getScriptProperties().setProperty(CLAVE_MAPA, JSON.stringify(m));
}

function propia(logico) {
  const id = mapa()[logico];
  if (id === undefined || id === null) return null;
  return libro().getSheets().find(h => h.getSheetId() === id) || null;
}

/* La pestaña propia; si no existe, la crea al final. Si el nombre ya lo usa
   una pestaña tuya, no la toca: crea «Resumen (galería)». */
function propiaOCrear(logico) {
  const h = propia(logico);
  if (h) return h;
  let nombre = logico;
  for (let n = 2; libro().getSheetByName(nombre); n++) {
    nombre = logico + (n === 2 ? ' (galería)' : ' (galería ' + n + ')');
  }
  const nueva = libro().insertSheet(nombre, libro().getSheets().length);
  const m = mapa();
  m[logico] = nueva.getSheetId();
  guardarMapa(m);
  return nueva;
}

function quitarPropia(logico) {
  const h = propia(logico);
  if (h && libro().getSheets().length > 1) libro().deleteSheet(h);
  const m = mapa();
  delete m[logico];
  guardarMapa(m);
}

function aniosPropios() {
  return Object.keys(mapa()).filter(k => /^\d{4}$/.test(k) && propia(k)).sort();
}

/* 'Nombre' listo para una fórmula, aunque tenga espacios o comillas. */
function refHoja(h) {
  return "'" + h.getName().replace(/'/g, "''") + "'!";
}

/* ---------------- leer ---------------- */

function llano(v) {
  return String(v === null || v === undefined ? '' : v)
    .normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
}

function fechaTexto(v) {
  if (v instanceof Date) {
    return Utilities.formatDate(v, libro().getSpreadsheetTimeZone(), 'yyyy-MM-dd');
  }
  return String(v === null || v === undefined ? '' : v).trim();
}

function filaVacia(v) {
  return v.every(x => x === '' || x === null);
}

/* Filas de datos (desde la 3) de las pestañas de año y de «Por revisar»
   propias. Las columnas se buscan por su encabezado (fila 2): si insertas
   una columna tuya en medio, se sigue leyendo bien. */
function leer() {
  const filas = [];
  const hojas = aniosPropios().map(propia);
  const revisar = propia(POR_REVISAR);
  if (revisar) hojas.push(revisar);
  hojas.forEach(h => {
    const ultima = h.getLastRow();
    const ancho = h.getLastColumn();
    if (ultima < 3 || ancho < 1) return;
    const encabezados = h.getRange(2, 1, 1, ancho).getValues()[0].map(llano);
    const pos = {};
    Object.keys(CAMPOS).forEach(nombre => {
      const i = encabezados.indexOf(llano(nombre));
      if (i >= 0) pos[CAMPOS[nombre]] = i;
    });
    const marcar = h !== revisar && pos.id !== undefined;
    h.getRange(3, 1, ultima - 2, ancho).getValues().forEach((v, i) => {
      if (filaVacia(v)) return;
      const f = { hoja: h.getName() };
      Object.keys(pos).forEach(campo => {
        const x = v[pos[campo]];
        f[campo] = x instanceof Date ? fechaTexto(x) : x;
      });
      f.id = String(f.id === null || f.id === undefined ? '' : f.id).trim();
      if (marcar && !f.id) h.getRange(3 + i, pos.id + 1).setValue(LEIDA);
      filas.push(f);
    });
  });
  return filas;
}

/* Filas que escribiste después de la última lectura (sin id y sin marca):
   se guardan antes de reescribir la pestaña para no perderlas. */
function filasSinLeer(h) {
  const ultima = h.getLastRow();
  const ancho = h.getLastColumn();
  if (ultima < 3 || ancho < 1) return [];
  const encabezados = h.getRange(2, 1, 1, ancho).getValues()[0].map(llano);
  const iId = encabezados.indexOf('id');
  if (iId < 0) return [];
  return h.getRange(3, 1, ultima - 2, ancho).getValues()
    .filter(v => !filaVacia(v) && String(v[iId]).trim() === '')
    .map(v => COLUMNAS.map(nombre => {
      const i = encabezados.indexOf(llano(nombre));
      return i >= 0 ? v[i] : '';
    }));
}

/* Todos los valores de una pestaña cualquiera, solo para leer (el historial).
   Fechas como yyyy-MM-dd. null si no existe. */
function valores(nombre) {
  const h = libro().getSheetByName(String(nombre || ''));
  if (!h) return null;
  return h.getDataRange().getValues().map(fila => fila.map(v => v instanceof Date ? fechaTexto(v) : v));
}

/* ---------------- reemplazar ---------------- */

/* A mediodía: así ninguna zona horaria la corre al día anterior. */
function fechaCelda(iso) {
  const p = String(iso).split('-').map(Number);
  return p.length === 3 && p.every(n => !isNaN(n)) ? new Date(p[0], p[1] - 1, p[2], 12) : iso;
}

function vacioSiNada(v) {
  return v === null || v === undefined ? '' : v;
}

function encabezar(h, columnas, nota) {
  h.getRange(1, 1).setValue(nota).setFontStyle('italic').setFontColor('#5F594F');
  h.getRange(2, 1, 1, columnas.length).setValues([columnas])
    .setFontWeight('bold').setBackground('#F1EDE2');
  h.setFrozenRows(2);
}

/* Formato de columnas por nombre, antes de escribir: el texto se queda texto
   (si no, «3/4» se volvería fecha). */
function formatear(h, columnas, n) {
  if (!n) return;
  columnas.forEach((nombre, i) => {
    const r = h.getRange(3, i + 1, n, 1);
    if (nombre === 'Fecha') r.setNumberFormat('yyyy-mm-dd');
    else if (COL_DINERO.indexOf(nombre) >= 0) r.setNumberFormat('$#,##0.00');
    else if (COL_TEXTO.indexOf(nombre) >= 0) r.setNumberFormat('@');
  });
}

function reemplazar(compras, categorias, porRevisar, deuda) {
  const porAnio = {};
  compras.forEach(c => {
    const anio = String(c.fecha).slice(0, 4);
    (porAnio[anio] = porAnio[anio] || []).push(c);
  });
  // un año que ya no tiene compras se queda con su pestaña vacía
  aniosPropios().forEach(a => { porAnio[a] = porAnio[a] || []; });

  const anios = Object.keys(porAnio).sort();
  anios.forEach(anio => {
    const h = propiaOCrear(anio);
    const nuevas = filasSinLeer(h);
    h.clear();
    encabezar(h, COLUMNAS, NOTA);
    const filas = porAnio[anio]
      .sort((a, b) => String(a.fecha).localeCompare(String(b.fecha)))
      .map(c => {
        const porKg = c.categoria === 'Filamento' && c.unidad === 'kg' && c.cantidad > 0
          ? Math.round(c.monto / c.cantidad * 100) / 100 : '';
        return [fechaCelda(c.fecha), c.proveedor, c.categoria, c.concepto,
                vacioSiNada(c.cantidad), c.unidad || '', c.monto, porKg,
                c.factura ? 'Sí' : 'No', c.estado || 'Pagada', vacioSiNada(c.abonado),
                vacioSiNada(c.saldo), vacioSiNada(c.meses), c.nota || '', c.id];
      });
    const todas = filas.concat(nuevas);
    formatear(h, COLUMNAS, todas.length);
    if (todas.length) h.getRange(3, 1, todas.length, COLUMNAS.length).setValues(todas);
    h.autoResizeColumns(1, COLUMNAS.length);
  });

  escribirPorRevisar(porRevisar);
  escribirResumen(anios, categorias);
  if (deuda) escribirDeuda(deuda);
}

/* Lo que escribiste en la hoja y la galería no pudo tomar (sin monto, fecha
   rara…) se guarda aquí con el motivo, para que no se pierda. Corrígelo en
   esta pestaña y vuelve a «Traer de la hoja». */
function escribirPorRevisar(filas) {
  if (!filas.length) {
    quitarPropia(POR_REVISAR);
    return;
  }
  const h = propiaOCrear(POR_REVISAR);
  h.clear();
  const columnas = COLUMNAS.concat(['Motivo']);
  encabezar(h, columnas, 'Filas que escribiste en la hoja y la galería no pudo tomar. ' +
                         'Corrígelas aquí y usa «Traer de la hoja» otra vez.');
  const valores = filas.map(f => [f.fecha || '', f.proveedor || '', f.categoria || '',
    f.concepto || '', vacioSiNada(f.cantidad), f.unidad || '', vacioSiNada(f.monto), '',
    f.factura || '', f.estado || '', vacioSiNada(f.abonado), '', vacioSiNada(f.meses),
    f.nota || '', '', f.motivo || '']);
  h.getRange(3, 1, valores.length, columnas.length).setValues(valores);
  h.autoResizeColumns(1, columnas.length);
}

/* Total por mes y categoría, con fórmulas sobre las pestañas de año
   (Monto en G, Categoría en C, Fecha en A). */
function escribirResumen(anios, categorias) {
  const h = propiaOCrear(RESUMEN);
  h.clear();
  const columnas = ['Mes'].concat(categorias, ['Total']);
  h.getRange(1, 1).setValue('Total de compras por mes y categoría, pagadas o no. Se calcula solo.')
    .setFontStyle('italic').setFontColor('#5F594F');
  h.getRange(2, 1, 1, columnas.length).setValues([columnas])
    .setFontWeight('bold').setBackground('#F1EDE2');
  h.setFrozenRows(2);

  const filas = [];
  anios.forEach(anio => {
    const hoja = refHoja(propia(anio));
    for (let m = 1; m <= 12; m++) {
      const fila = 3 + filas.length;
      const desde = 'DATE(' + anio + ',' + m + ',1)';
      const hasta = 'DATE(' + anio + ',' + (m + 1) + ',1)';
      const celdas = [anio + '-' + (m < 10 ? '0' : '') + m];
      categorias.forEach(cat => {
        celdas.push('=SUMIFS(' + hoja + 'G:G,' + hoja + 'C:C,"' + cat + '",' +
                    hoja + 'A:A,">="&' + desde + ',' + hoja + 'A:A,"<"&' + hasta + ')');
      });
      const ultima = columnaLetra(categorias.length + 1);
      celdas.push('=SUM(B' + fila + ':' + ultima + fila + ')');
      filas.push(celdas);
    }
  });
  if (filas.length) {
    // el mes es texto: si no, «2026-01» se volvería fecha
    h.getRange(3, 1, filas.length, 1).setNumberFormat('@');
    h.getRange(3, 1, filas.length, columnas.length).setValues(filas);
    h.getRange(3, 2, filas.length, columnas.length - 1).setNumberFormat('$#,##0.00');
  }
  h.autoResizeColumns(1, columnas.length);
}

/* La deuda la calcula la galería; aquí solo se escribe, bloque por bloque:
   {titulo, columnas, filas, dinero: [i], fechas: [i], texto: [i]}. */
function escribirDeuda(deuda) {
  const h = propiaOCrear(DEUDA);
  h.clear();
  h.getRange(1, 1).setValue(deuda.nota || 'Lo que debes, según la galería.')
    .setFontStyle('italic').setFontColor('#5F594F');
  let fila = 3;
  let ancho = 1;
  (deuda.bloques || []).forEach(b => {
    h.getRange(fila, 1).setValue(b.titulo).setFontWeight('bold').setFontSize(12);
    fila += 1;
    const columnas = b.columnas || [];
    const datos = (b.filas || []).filter(f => f && f.length);
    const n = datos.length ? datos[0].length : columnas.length;
    if (columnas.length) {
      h.getRange(fila, 1, 1, columnas.length).setValues([columnas])
        .setFontWeight('bold').setBackground('#F1EDE2');
      fila += 1;
    }
    if (!datos.length) {
      h.getRange(fila, 1).setValue(b.vacio || 'Nada por ahora.')
        .setFontStyle('italic').setFontColor('#5F594F');
      fila += 2;
      return;
    }
    ancho = Math.max(ancho, n);
    (b.texto || []).forEach(i => h.getRange(fila, i + 1, datos.length, 1).setNumberFormat('@'));
    (b.fechas || []).forEach(i => h.getRange(fila, i + 1, datos.length, 1).setNumberFormat('yyyy-mm-dd'));
    (b.dinero || []).forEach(i => h.getRange(fila, i + 1, datos.length, 1).setNumberFormat('$#,##0.00'));
    const fechas = b.fechas || [];
    const valores = datos.map(f => f.map((v, i) => fechas.indexOf(i) >= 0 && v ? fechaCelda(v) : vacioSiNada(v)));
    h.getRange(fila, 1, valores.length, n).setValues(valores);
    fila += valores.length + 1;
  });
  h.autoResizeColumns(1, ancho);
}

function columnaLetra(n) {
  let s = '';
  while (n > 0) {
    const r = (n - 1) % 26;
    s = String.fromCharCode(65 + r) + s;
    n = Math.floor((n - 1) / 26);
  }
  return s;
}

/* ---------------- la semana y las facturas (versión 4) ---------------- */

const SEMANAS = {
  logico: 'Semanas',
  columnas: ['Semana', 'Del', 'Al', 'Unidades', 'Facturado', 'Publicidad', 'ROAS',
             'Lo que quedó (estimado)', 'Opiniones nuevas', 'Estrellas', 'Estado'],
  dinero: ['Facturado', 'Publicidad', 'Lo que quedó (estimado)'],
  numeros: ['Unidades', 'ROAS', 'Opiniones nuevas', 'Estrellas'],
  nota: 'La semana de MercadoLibre (lunes a domingo), desde la galería de Savia Raíz ' +
        '(Mi negocio). Publicidad con IVA. Se reescribe sola cada domingo.',
};
const VENTAS_SEMANA = {
  logico: 'Ventas por semana',
  columnas: ['Semana', 'Producto', 'Publicación', 'Unidades', 'Facturado', 'Envío'],
  dinero: ['Facturado'],
  numeros: ['Unidades'],
  nota: 'Lo vendido cada semana por publicación, desde la galería de Savia Raíz.',
};
const OPINIONES = {
  logico: 'Opiniones',
  columnas: ['Semana', 'Fecha', 'Producto', 'Estrellas', 'Opinión'],
  dinero: [],
  numeros: ['Estrellas'],
  nota: 'Las opiniones nuevas de cada semana, desde la galería de Savia Raíz.',
};
const FACTURAS = {
  logico: 'Facturas',
  columnas: ['Mes', 'Fecha', 'Emisor', 'RFC emisor', 'Total', 'IVA', 'Folio fiscal',
             'Compra', 'Archivo', 'A tu nombre'],
  dinero: ['Total', 'IVA'],
  numeros: [],
  nota: 'Las facturas de cada mes, desde la galería de Savia Raíz (Finanzas). ' +
        'Los archivos están en la galería y en SAVIA RAIZ/Facturas.',
};

/* Reemplaza en la pestaña propia las filas cuya primera columna está en
   «claves» y deja las demás. Ordena de la más nueva a la más vieja. */
function reemplazarPorClave(def, claves, filas) {
  const h = propiaOCrear(def.logico);
  const quitar = {};
  claves.forEach(c => { quitar[String(c)] = true; });
  let viejas = [];
  const ultima = h.getLastRow();
  if (ultima >= 3) {
    viejas = h.getRange(3, 1, ultima - 2, def.columnas.length).getValues()
      .filter(v => !filaVacia(v) && !quitar[String(v[0])]);
  }
  const nuevas = filas.map(f => def.columnas.map((_, i) => vacioSiNada(f[i])));
  const todas = nuevas.concat(viejas)
    .sort((a, b) => String(b[0]).localeCompare(String(a[0])));
  h.clear();
  encabezar(h, def.columnas, def.nota);
  if (todas.length) {
    def.columnas.forEach((nombre, i) => {
      const r = h.getRange(3, i + 1, todas.length, 1);
      if (def.dinero.indexOf(nombre) >= 0) r.setNumberFormat('$#,##0.00');
      else if (def.numeros.indexOf(nombre) < 0) r.setNumberFormat('@');
    });
    h.getRange(3, 1, todas.length, def.columnas.length).setValues(todas);
  }
  h.autoResizeColumns(1, def.columnas.length);
}

function escribirSemanas(claves, semanas, ventas, opiniones) {
  reemplazarPorClave(SEMANAS, claves, semanas);
  reemplazarPorClave(VENTAS_SEMANA, claves, ventas);
  reemplazarPorClave(OPINIONES, claves, opiniones);
}

function escribirFacturas(mes, filas) {
  if (!/^\d{4}-\d{2}$/.test(mes)) return;
  reemplazarPorClave(FACTURAS, [mes], filas);
}
