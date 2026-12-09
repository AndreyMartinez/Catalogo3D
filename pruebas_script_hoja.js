/**
 * Corre finanzas_sheets.gs (el script que se pega en Google Sheets) contra una
 * hoja de mentiras, sin Google. Lo llama pruebas_galeria.py:
 *
 *     node pruebas_script_hoja.js finanzas_sheets.gs
 *
 * Imita solo lo que el script usa de SpreadsheetApp, PropertiesService,
 * LockService, ContentService y Utilities. Todas las cifras son inventadas.
 */
'use strict';

const assert = require('assert');
const fs = require('fs');
const vm = require('vm');

const CLAVE = 'clave-de-prueba-con-mas-de-veinte-letras';

/* ---------------- la hoja de mentiras ---------------- */

class Rango {
  constructor(hoja, fila, col, filas, cols) {
    Object.assign(this, { hoja, fila, col, filas, cols });
  }
  getValues() {
    const r = [];
    for (let i = 0; i < this.filas; i++) {
      const f = [];
      for (let j = 0; j < this.cols; j++) f.push(this.hoja.celda(this.fila + i, this.col + j));
      r.push(f);
    }
    return r;
  }
  setValues(v) {
    assert.strictEqual(v.length, this.filas, 'setValues: filas');
    v.forEach((f, i) => {
      assert.strictEqual(f.length, this.cols, 'setValues: columnas en la fila ' + i);
      f.forEach((x, j) => this.hoja.poner(this.fila + i, this.col + j, x));
    });
    return this;
  }
  setValue(x) { this.hoja.poner(this.fila, this.col, x); return this; }
  setNumberFormat(f) {
    for (let i = 0; i < this.filas; i++) {
      for (let j = 0; j < this.cols; j++) this.hoja.formatos[(this.fila + i) + ',' + (this.col + j)] = f;
    }
    return this;
  }
  setFontStyle() { return this; }
  setFontColor() { return this; }
  setFontWeight() { return this; }
  setFontSize() { return this; }
  setBackground() { return this; }
}

class Hoja {
  constructor(nombre, id, valores) {
    this.nombre = nombre;
    this.id = id;
    this.datos = (valores || []).map(f => f.slice());
    this.formatos = {};
  }
  getName() { return this.nombre; }
  setName(n) { this.nombre = n; return this; }
  getSheetId() { return this.id; }
  celda(f, c) {
    const fila = this.datos[f - 1];
    const v = fila ? fila[c - 1] : undefined;
    return v === undefined || v === null ? '' : v;
  }
  poner(f, c, v) {
    while (this.datos.length < f) this.datos.push([]);
    const fila = this.datos[f - 1];
    while (fila.length < c) fila.push('');
    fila[c - 1] = v;
  }
  getRange(f, c, filas, cols) {
    assert.ok(f >= 1 && c >= 1, 'getRange fuera de la hoja');
    return new Rango(this, f, c, filas || 1, cols || 1);
  }
  getLastRow() {
    for (let i = this.datos.length; i > 0; i--) {
      if (this.datos[i - 1].some(x => x !== '' && x !== null && x !== undefined)) return i;
    }
    return 0;
  }
  getLastColumn() {
    let n = 0;
    this.datos.forEach(f => f.forEach((x, j) => { if (x !== '' && x !== null && x !== undefined) n = Math.max(n, j + 1); }));
    return n;
  }
  getDataRange() { return this.getRange(1, 1, Math.max(this.getLastRow(), 1), Math.max(this.getLastColumn(), 1)); }
  clear() { this.datos = []; this.formatos = {}; return this; }
  setFrozenRows() { return this; }
  autoResizeColumns() { return this; }
  insertarColumna(c) { this.datos.forEach(f => { while (f.length < c - 1) f.push(''); f.splice(c - 1, 0, ''); }); }
}

class Libro {
  constructor() { this.hojas = []; this.siguiente = 100; }
  agregar(nombre, valores) {
    const h = new Hoja(nombre, this.siguiente++, valores);
    this.hojas.push(h);
    return h;
  }
  getSheets() { return this.hojas.slice(); }
  getSheetByName(n) { return this.hojas.find(h => h.getName() === n) || null; }
  insertSheet(n, i) {
    assert.ok(!this.getSheetByName(n), 'ya existe una pestaña «' + n + '»');
    const h = new Hoja(n, this.siguiente++);
    this.hojas.splice(i === undefined ? this.hojas.length : i, 0, h);
    return h;
  }
  deleteSheet(h) { this.hojas = this.hojas.filter(x => x !== h); }
  getSpreadsheetTimeZone() { return 'America/Mexico_City'; }
}

function dos(n) { return (n < 10 ? '0' : '') + n; }

function contexto(libro, props) {
  return vm.createContext({
    Date,   // el mismo Date: las fechas de la hoja pasan de un lado a otro
    SpreadsheetApp: { getActive: () => libro },
    PropertiesService: {
      getScriptProperties: () => ({
        getProperty: k => (k in props ? props[k] : null),
        setProperty: (k, v) => { props[k] = String(v); },
      }),
    },
    LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
    ContentService: {
      MimeType: { JSON: 'json' },
      createTextOutput: t => ({ texto: t, setMimeType() { return this; }, getContent() { return this.texto; } }),
    },
    Utilities: {
      formatDate: d => d.getFullYear() + '-' + dos(d.getMonth() + 1) + '-' + dos(d.getDate()),
    },
  });
}

/* ---------------- el escenario ---------------- */

const fuente = fs.readFileSync(process.argv[2], 'utf8').replace('__SECRETO__', CLAVE);
const libro = new Libro();
const props = {};
// pestañas del usuario, con nombres que el script querría usar
const ajenas = {
  'Costos': [['Concepto', 'Costo'], ['PLA', 300]],
  'Salvia gastos': [['', 'Junio'], ['Compra', 'Precio', 'Fecha', 'Pendiente de pago', 'Abono de dinero'],
                    ['Tarros', 450, new Date(2026, 5, 3, 12), 'Si', 100], ['', 450]],
  'Resumen': [['Mi resumen a mano'], ['=SUM(1,2)']],
  '2026': [['Mis notas del año']],
  'Deuda': [['Lo que le debo a mi hermano'], [5000]],
};
Object.keys(ajenas).forEach(n => libro.agregar(n, ajenas[n]));
const foto = () => JSON.stringify(Object.keys(ajenas).map(n => {
  const h = libro.hojas.find(x => x.id === ajenas[n].id);
  return [h.getName(), h.datos, h.formatos];
}));
Object.keys(ajenas).forEach(n => { ajenas[n].id = libro.getSheetByName(n).getSheetId(); });
const antes = foto();

const ctx = contexto(libro, props);
vm.runInContext(fuente, ctx, { filename: 'finanzas_sheets.gs' });

function pedir(cuerpo) {
  const r = ctx.doPost({ postData: { contents: JSON.stringify(Object.assign({ secreto: CLAVE }, cuerpo)) } });
  return JSON.parse(r.getContent());
}

const compras = [
  { id: 'c_0000000001', fecha: '2026-11-01', proveedor: 'MercadoLibre', categoria: 'Paquetería',
    concepto: 'Cajas 3/4', cantidad: null, unidad: null, monto: 900, factura: false, nota: '',
    meses: null, estado: 'Pendiente', abonado: 300, saldo: 600 },
  { id: 'c_0000000002', fecha: '2026-12-04', proveedor: 'MercadoLibre', categoria: 'Filamento',
    concepto: 'PLA negro', cantidad: 4, unidad: 'kg', monto: 1200, factura: true, nota: 'ok',
    meses: null, estado: 'Pagada', abonado: null, saldo: 0 },
  { id: 'c_0000000003', fecha: '2025-08-10', proveedor: 'Otro', categoria: 'Equipo',
    concepto: 'Impresora', cantidad: null, unidad: null, monto: 12000, factura: false, nota: '',
    meses: 12, estado: 'Pendiente', abonado: 1000, saldo: 11000 },
];
const deuda = {
  nota: 'Lo que debes.',
  bloques: [
    { titulo: 'Lo que debes', columnas: [], filas: [['Total', 11600], ['Le falta', 600]], dinero: [1] },
    { titulo: 'Fila de pago', columnas: ['#', 'Fecha', 'Concepto', 'Monto', 'Abonado', 'Saldo'],
      filas: [[1, '2026-11-01', 'Cajas 3/4', 900, 300, 600]], dinero: [3, 4, 5], fechas: [1], texto: [2] },
    { titulo: 'A meses', columnas: ['Fecha', 'Concepto'], filas: [], vacio: 'No hay compras a meses.' },
    { titulo: 'Cierre por mes', columnas: ['Mes', 'Saldo al cierre'], filas: [['2026-11', 600]],
      dinero: [1], texto: [0] },
  ],
};

// 1. clave mala y acción desconocida
assert.strictEqual(pedir({ secreto: 'otra', accion: 'leer' }).error, 'clave');
assert.strictEqual(pedir({ accion: 'borrar_todo' }).error, 'accion');

// 2. leer en una hoja sin pestañas propias: vacío y con versión
let r = pedir({ accion: 'leer' });
assert.deepStrictEqual([r.ok, r.version, r.filas], [true, 4, []]);

// 3. reemplazar: crea solo pestañas propias, con nombre alterno si chocan
r = pedir({ accion: 'reemplazar', compras, por_revisar: [
  { fecha: '2026-12-01', concepto: 'Lija', monto: '', estado: 'Pendiente', motivo: 'Falta el monto' }],
  deuda });
assert.ok(r.ok, JSON.stringify(r));
assert.strictEqual(foto(), antes, 'una pestaña ajena cambió');
const nombres = libro.getSheets().map(h => h.getName());
['2025', '2026 (galería)', 'Por revisar', 'Resumen (galería)', 'Deuda (galería)'].forEach(n =>
  assert.ok(nombres.includes(n), 'falta la pestaña «' + n + '»: ' + nombres.join(', ')));
assert.deepStrictEqual(nombres.slice(0, 5), Object.keys(ajenas), 'las pestañas ajenas cambiaron de lugar');

// columnas de la pestaña de año: Monto sigue en G y la deuda va después
const anio = libro.getSheetByName('2026 (galería)');
const enc = anio.getRange(2, 1, 1, 15).getValues()[0];
assert.deepStrictEqual(enc, ['Fecha', 'Proveedor', 'Categoría', 'Concepto', 'Cantidad', 'Unidad',
  'Monto', '$/kg', 'Factura', 'Estado', 'Abonado', 'Saldo', 'Meses', 'Nota', 'id']);
const cajas = anio.getRange(3, 1, 1, 15).getValues()[0];
assert.ok(cajas[0] instanceof Date);
assert.deepStrictEqual(cajas.slice(3), ['Cajas 3/4', '', '', 900, '', 'No', 'Pendiente', 300, 600, '', '', 'c_0000000001']);
assert.strictEqual(anio.formatos['3,4'], '@', 'el concepto debe quedar como texto');
assert.strictEqual(anio.getRange(4, 8).getValues()[0][0], 300, '$/kg del filamento');

// el resumen apunta a la pestaña con su nombre real
const resumen = libro.getSheetByName('Resumen (galería)');
const formula = resumen.getRange(3 + 12, 2).getValues()[0][0];   // 2026-01, Filamento
assert.ok(formula.indexOf("'2026 (galería)'!G:G") >= 0, formula);
assert.strictEqual(resumen.getRange(3, 1).getValues()[0][0], '2025-01');

// la deuda, bloque por bloque
const hd = libro.getSheetByName('Deuda (galería)');
const textoDeuda = JSON.stringify(hd.datos);
['Lo que debes', 'Fila de pago', 'No hay compras a meses.', 'Cierre por mes', '2026-11'].forEach(t =>
  assert.ok(textoDeuda.indexOf(t) >= 0, 'falta «' + t + '» en Deuda'));

// 4. leer: solo pestañas propias, columnas por encabezado
r = pedir({ accion: 'leer' });
assert.strictEqual(r.filas.length, 4);   // 3 compras + 1 por revisar
assert.ok(!r.filas.some(f => /Tarros|Mis notas/.test(JSON.stringify(f))), 'leyó una pestaña ajena');
const leida = r.filas.find(f => f.id === 'c_0000000001');
assert.deepStrictEqual([leida.fecha, leida.concepto, leida.monto, leida.estado, leida.abonado, leida.hoja],
  ['2026-11-01', 'Cajas 3/4', 900, 'Pendiente', 300, '2026 (galería)']);
const revisar = r.filas.find(f => f.hoja === 'Por revisar');
assert.deepStrictEqual([revisar.concepto, revisar.estado, revisar.id], ['Lija', 'Pendiente', '']);

// 5. el usuario mete una columna suya en medio y escribe una fila sin id
anio.insertarColumna(3);
anio.poner(2, 3, 'Mi columna');
anio.poner(5, 1, '2026-12-05');
anio.poner(5, 5, 'Tierra');
anio.poner(5, 8, 250);
anio.poner(5, 11, 'Pendiente');
anio.poner(5, 12, 50);
r = pedir({ accion: 'leer' });
const nueva = r.filas.find(f => f.concepto === 'Tierra');
assert.ok(nueva, 'no leyó la fila nueva');
assert.deepStrictEqual([nueva.fecha, nueva.monto, nueva.estado, nueva.abonado, nueva.id],
  ['2026-12-05', 250, 'Pendiente', 50, '']);
assert.strictEqual(r.filas.find(f => f.id === 'c_0000000002').monto, 1200);

// leer marca la fila sin id en su propia celda id (columna 16 tras la columna metida)
assert.strictEqual(anio.getRange(5, 16).getValues()[0][0], '(leída)');

// 5b. una fila escrita DESPUÉS de leer no se borra al reescribir; la leída sí se va
anio.poner(6, 1, '2026-12-06');
anio.poner(6, 5, 'Escrita mientras sincronizaba');
anio.poner(6, 8, 77);
anio.poner(6, 11, 'Pagada');
r = pedir({ accion: 'reemplazar', compras, por_revisar: [], deuda });
assert.ok(r.ok);
let conceptos = anio.getRange(3, 4, anio.getLastRow() - 2, 1).getValues().map(f => f[0]);
assert.ok(conceptos.includes('Escrita mientras sincronizaba'), 'se perdió la fila escrita a media sincronización');
assert.ok(!conceptos.includes('Tierra'), 'la fila ya leída debía quitarse');
const guardada = anio.getRange(anio.getLastRow(), 1, 1, 15).getValues()[0];
assert.deepStrictEqual([guardada[3], guardada[6], guardada[9], guardada[14]],
  ['Escrita mientras sincronizaba', 77, 'Pagada', '']);
// la siguiente lectura la toma (y la marca)
r = pedir({ accion: 'leer' });
assert.ok(r.filas.some(f => f.concepto === 'Escrita mientras sincronizaba' && f.id === ''));
conceptos = null;

// 6. renombrar una pestaña propia: sigue siendo suya
libro.getSheetByName('2025').setName('Compras 2025');
r = pedir({ accion: 'reemplazar', compras, por_revisar: [], deuda });
assert.ok(r.ok);
assert.ok(!libro.getSheetByName('2025'), 'creó otra «2025» en vez de usar la renombrada');
assert.strictEqual(libro.getSheetByName('Compras 2025').getRange(3, 4).getValues()[0][0], 'Impresora');
// sin filas por revisar, su pestaña (propia) se va; las ajenas siguen igual
assert.ok(!libro.getSheetByName('Por revisar'));
assert.strictEqual(foto(), antes, 'una pestaña ajena cambió');
// la columna del usuario se fue con el reemplazo: la pestaña es de la galería
assert.strictEqual(anio.getRange(2, 3).getValues()[0][0], 'Categoría');

// 7. «Por revisar» ajena: no se borra aunque no haya filas por revisar
libro.agregar('Por revisar', [['mis pendientes']]);
pedir({ accion: 'reemplazar', compras, por_revisar: [], deuda });
assert.ok(libro.getSheetByName('Por revisar'), 'borró una «Por revisar» que no era suya');
pedir({ accion: 'reemplazar', compras, por_revisar: [{ concepto: 'X', motivo: 'm' }], deuda });
assert.deepStrictEqual(libro.getSheetByName('Por revisar').datos, [['mis pendientes']]);
assert.ok(libro.getSheetByName('Por revisar (galería)'));

// 8. valores: cualquier pestaña, solo lectura, fechas como texto
const fotoValores = foto();
r = pedir({ accion: 'valores', hoja: 'Salvia gastos' });
assert.ok(r.ok);
assert.deepStrictEqual(r.valores[2], ['Tarros', 450, '2026-06-03', 'Si', 100]);
assert.strictEqual(foto(), fotoValores);
r = pedir({ accion: 'valores', hoja: 'No existe' });
assert.deepStrictEqual([r.ok, r.error], [false, 'hoja']);
assert.ok(r.pestanas.includes('Salvia gastos'));

// 9. el mapa vive en las propiedades del script
const mapa = JSON.parse(props.pestanas_galeria);
assert.deepStrictEqual(Object.keys(mapa).sort(), ['2025', '2026', 'Deuda', 'Por revisar', 'Resumen']);

// 10. abrir la URL en el navegador
assert.ok(ctx.doGet().getContent().indexOf('versión 4') >= 0);

// 11. la semana: tres pestañas propias; una «Semanas» tuya no se toca
libro.agregar('Semanas', [['Mis notas de la semana'], ['no tocar']]);
const fotoSemanas = JSON.stringify(libro.getSheetByName('Semanas').datos);
const semana = (c, n) => ({
  claves: [c],
  semanas: [[c, '2026-11-30', '2026-12-06', n, 229 * n, 116, 3.9, 50, 1, 4, 'cerrada']],
  ventas: [[c, 'Producto A', 'MLM100000001', n, 229 * n, 'Full']],
  opiniones: [[c, '2026-12-02', 'Producto A', 5, 'Muy bonito']],
});
r = pedir(Object.assign({ accion: 'semanas' }, semana('2026-W48', 1)));
assert.ok(r.ok, JSON.stringify(r));
r = pedir(Object.assign({ accion: 'semanas' }, semana('2026-W49', 2)));
r = pedir(Object.assign({ accion: 'semanas' }, semana('2026-W49', 3)));   // otra vez: reemplaza
assert.strictEqual(JSON.stringify(libro.getSheetByName('Semanas').datos), fotoSemanas,
                   'tocó la pestaña «Semanas» del usuario');
const sem = libro.getSheetByName('Semanas (galería)');
assert.ok(sem, 'falta «Semanas (galería)»');
assert.deepStrictEqual(sem.getRange(3, 1, sem.getLastRow() - 2, 4).getValues(),
                       [['2026-W49', '2026-11-30', '2026-12-06', 3], ['2026-W48', '2026-11-30', '2026-12-06', 1]]);
assert.strictEqual(sem.formatos['3,1'], '@', 'la semana debe quedar como texto');
assert.strictEqual(sem.formatos['3,5'], '$#,##0.00');
assert.strictEqual(libro.getSheetByName('Ventas por semana').getLastRow(), 4);
assert.strictEqual(libro.getSheetByName('Opiniones').getLastRow(), 4);

// 12. facturas: se reemplaza solo el mes que llega
const fac = (mes, n) => ({ accion: 'facturas', mes, filas: Array.from({ length: n }, (_, i) =>
  [mes, mes + '-0' + (i + 1), 'Proveedor inventado', 'EKU9003173C9', 116, 16, 'UUID-' + i, '', 'f.xml', 'Sí']) });
assert.ok(pedir(fac('2026-11', 2)).ok);
assert.ok(pedir(fac('2026-12', 1)).ok);
assert.ok(pedir(fac('2026-11', 1)).ok);
const hf = libro.getSheetByName('Facturas');
assert.deepStrictEqual(hf.getRange(3, 1, hf.getLastRow() - 2, 1).getValues(), [['2026-12'], ['2026-11']]);
assert.ok(pedir({ accion: 'facturas', mes: '../x', filas: [] }).ok);
assert.strictEqual(hf.getLastRow(), 4, 'un mes raro no debe tocar nada');
assert.deepStrictEqual(Object.keys(JSON.parse(props.pestanas_galeria)).sort(),
  ['2025', '2026', 'Deuda', 'Facturas', 'Opiniones', 'Por revisar', 'Resumen', 'Semanas',
   'Ventas por semana']);

console.log('todo bien');
