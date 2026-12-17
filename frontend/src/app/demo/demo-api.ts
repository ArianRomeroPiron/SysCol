/**
 * API de demostración que vive en el navegador.
 *
 * Reproduce las reglas del backend (precios del servidor, existencias, límite de
 * fiao, abonos, reportes en hora dominicana) y guarda todo en localStorage para
 * que SysCol se pueda probar sin servidor ni base de datos.
 */
type Row = Record<string, any>;

interface Db {
  seq: number;
  colmados: Row[];
  usuarios: Row[];
  categorias: Row[];
  productos: Row[];
  clientes: Row[];
  ventas: Row[];
  deudas: Row[];
  abonos: Row[];
  turnos: Row[];
  movimientos_caja: Row[];
  proveedores: Row[];
  compras: Row[];
}

// v4: proveedores y compras; los datos guardados de versiones anteriores se reemplazan por los de ejemplo.
const KEY = "syscol-demo-v4";
const DR_OFFSET = "-04:00";
const LIMITE_FACTURADOR_GRATUITO = 150;
const PASOS_FE = ["rnc", "oficina_virtual", "solicitud", "certificado", "modalidad", "pruebas"];

/** ITBIS contenido en un monto (en centavos) que ya lo incluye. */
function includedTax(totalCents: number, rate: number) {
  return rate ? Math.round((totalCents * rate) / (100 + rate)) : 0;
}

/** RNC (9) o cédula (11); acepta guiones y espacios. */
function taxId(value: any) {
  const digits = String(value ?? "").replace(/[-\s]/g, "");
  if (!digits) return null;
  if (!/^\d+$/.test(digits) || ![9, 11].includes(digits.length))
    fail(422, "Escribe un RNC de 9 dígitos o una cédula de 11");
  return digits;
}
export const DEMO_EMAIL = "demo@syscol.app";
export const DEMO_PASSWORD = "colmado-de-prueba";

class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

const fail = (status: number, detail: string): never => {
  throw new ApiError(status, detail);
};

const cents = (n: any) => Math.round(Number(n) * 100);
const money = (c: number) => c / 100;

async function hash(text: string) {
  const data = new TextEncoder().encode("syscol-demo:" + text);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
}

function fold(text: any) {
  return String(text ?? "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .trim();
}

/** Fecha (AAAA-MM-DD) en hora de República Dominicana. */
function drDate(iso: string) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Santo_Domingo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(iso));
}

function load(): Db | null {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as Db) : null;
  } catch {
    return null;
  }
}

let memory: Db | null = null;
function save(db: Db) {
  memory = db;
  try {
    localStorage.setItem(KEY, JSON.stringify(db));
  } catch {
    // Navegación privada o almacenamiento lleno: la demo sigue en memoria.
  }
}

async function database(): Promise<Db> {
  if (memory) return memory;
  const stored = load();
  if (stored) return (memory = stored);
  const fresh = await seed();
  save(fresh);
  return fresh;
}

/** Borra los datos de la demo y vuelve a los datos de ejemplo. */
export function resetDemo() {
  memory = null;
  try {
    localStorage.removeItem(KEY);
  } catch {
    /* sin almacenamiento */
  }
}

function nextId(db: Db) {
  return ++db.seq;
}

function pageOf<T extends Row>(rows: T[], params: URLSearchParams, max = 200) {
  const offset = Math.max(0, Number(params.get("offset") || 0));
  const limit = Math.min(max, Math.max(1, Number(params.get("limit") || 100)));
  return rows.slice(offset, offset + limit);
}

function byIdDesc(a: Row, b: Row) {
  return b["id"] - a["id"];
}
function byName(a: Row, b: Row) {
  return a["nombre"].localeCompare(b["nombre"], "es") || a["id"] - b["id"];
}

function publicUser(u: Row) {
  const { hash: _, codigo: _c, token_version: _v, ...rest } = u;
  return rest;
}

// ---------- Reglas de negocio (equivalentes al backend) ----------

function owned(db: Db, list: keyof Db, id: number, user: Row): Row {
  const row = (db[list] as Row[]).find(
    (x) => x["id"] === Number(id) && x["colmado_id"] === user["colmado_id"],
  );
  return row ?? fail(404, "Registro no encontrado");
}

function manager(user: Row) {
  if (!["dueno", "admin"].includes(user["rol"]))
    fail(403, "Se requiere permiso de administrador");
}

function validProduct(data: Row) {
  const nombre = String(data["nombre"] ?? "").trim();
  if (!nombre || nombre.length > 160) fail(422, "Revisa el nombre del producto.");
  if (!(Number(data["id_categoria"]) > 0)) fail(422, "Selecciona una categoría.");
  for (const k of ["precio_compra", "precio_venta"])
    if (!(Number(data[k]) >= 0)) fail(422, "Revisa los precios del producto.");
  const minimo = Number(data["stock_minimo"] ?? 5);
  if (!Number.isInteger(minimo) || minimo < 0)
    fail(422, "La alerta de stock debe ser un número entero.");
  const codigo = data["codigo_barras"] ? String(data["codigo_barras"]).trim() : null;
  const tasa = Number(data["tasa_itbis"] ?? 18);
  if (![0, 16, 18].includes(tasa)) fail(422, "La tasa de ITBIS debe ser 18 %, 16 % o exento.");
  return {
    nombre,
    id_categoria: Number(data["id_categoria"]),
    codigo_barras: codigo || null,
    precio_compra: money(cents(data["precio_compra"])),
    precio_venta: money(cents(data["precio_venta"])),
    stock_minimo: minimo,
    activo: data["activo"] !== false,
    tasa_itbis: tasa,
  };
}

/** Datos fiscales guardados en la venta; las ventas de demos anteriores los toman del cliente. */
function fiscal(db: Db, v: Row): { rnc: string | null; razon_social: string | null } {
  if ("rnc_cliente" in v) return { rnc: v["rnc_cliente"], razon_social: v["razon_social_cliente"] };
  const c = db.clientes.find((c) => c["id"] === v["id_cliente"]);
  return { rnc: c?.["rnc"] ?? null, razon_social: c?.["razon_social"] ?? null };
}

function validCustomer(data: Row) {
  const nombre = String(data["nombre"] ?? "").trim();
  if (!nombre || nombre.length > 160) fail(422, "Revisa el nombre del cliente.");
  const telefono = String(data["telefono"] ?? "").trim();
  if (!/^\+[1-9]\d{7,14}$/.test(telefono))
    fail(422, "Escribe el teléfono con código de país, por ejemplo +18095551234.");
  const limite = Number(data["limite_credito"] ?? 0);
  if (!(limite >= 0)) fail(422, "El límite de crédito no puede ser negativo.");
  return {
    nombre,
    telefono,
    limite_credito: money(cents(limite)),
    consentimiento_whatsapp: !!data["consentimiento_whatsapp"],
    rnc: taxId(data["rnc"]),
    razon_social: String(data["razon_social"] ?? "").trim() || null,
  };
}

/** Turno abierto del colmado; sin él no se cobra ni se devuelve dinero. */
function openShift(db: Db, user: Row, required = true) {
  const shift = db.turnos.find((t) => t["colmado_id"] === user["colmado_id"] && !t["cerrado"]);
  if (!shift && required) fail(409, "Abre la caja antes de cobrar o devolver dinero");
  return shift ?? null;
}

function registerSale(db: Db, user: Row, data: Row, fecha = new Date().toISOString(), cash = true) {
  const ref = String(data["referencia"] ?? "");
  const existing = db.ventas.find(
    (v) => v["colmado_id"] === user["colmado_id"] && v["referencia"] === ref,
  );
  if (existing) return existing;
  const metodo = data["metodo_pago"];
  if (!["efectivo", "tarjeta", "transferencia", "fiao"].includes(metodo))
    fail(422, "Método de pago no válido.");
  const items: Row[] = data["detalles"] ?? [];
  if (!items.length) fail(422, "Agrega productos a la venta.");
  const ids = items.map((x) => Number(x["id_producto"]));
  if (new Set(ids).size !== ids.length)
    fail(422, "Agrupa las cantidades del mismo producto");
  const shift = cash ? openShift(db, user) : null;
  const client = data["id_cliente"]
    ? owned(db, "clientes", data["id_cliente"], user)
    : null;
  if (metodo === "fiao" && !client) fail(422, "El fiao requiere un cliente");
  if (client?.["anonimizado"]) fail(409, "El cliente fue anonimizado: vende sin cliente");

  // Validar todo antes de modificar nada (como una transacción).
  let total = 0;
  let tax = 0;
  const detalles = items.map((item) => {
    const p = owned(db, "productos", item["id_producto"], user);
    const cantidad = Number(item["cantidad"]);
    if (!Number.isInteger(cantidad) || cantidad < 1) fail(422, "Cantidad no válida.");
    if (!p["activo"]) fail(409, "Producto inactivo");
    if (p["stock"] < cantidad) fail(409, "Stock insuficiente: " + p["nombre"]);
    const subtotal = cents(p["precio_venta"]) * cantidad;
    const tasa = Number(p["tasa_itbis"] ?? 18);
    const itbis = includedTax(subtotal, tasa);
    total += subtotal;
    tax += itbis;
    return { p, cantidad, subtotal, tasa, itbis };
  });
  if (metodo === "fiao" && cents(client!["saldo"]) + total > cents(client!["limite_credito"]))
    fail(409, "La venta supera el límite de crédito");

  for (const d of detalles) d.p["stock"] -= d.cantidad;
  const venta = {
    id: nextId(db),
    colmado_id: user["colmado_id"],
    usuario_id: user["id"],
    id_cliente: client ? client["id"] : null,
    // Copia fiscal: se conserva aunque el cliente se anonimice.
    rnc_cliente: client?.["rnc"] ?? null,
    razon_social_cliente: client?.["razon_social"] ?? null,
    referencia: ref,
    fecha,
    metodo_pago: metodo,
    subtotal: money(total - tax),
    impuesto: money(tax),
    total: money(total),
    detalles: detalles.map((d) => ({
      id: nextId(db),
      id_producto: d.p["id"],
      nombre: d.p["nombre"],
      cantidad: d.cantidad,
      precio_venta: d.p["precio_venta"],
      subtotal: money(d.subtotal),
      tasa_itbis: d.tasa,
      itbis: money(d.itbis),
    })),
  };
  (venta as Row)["turno_id"] = shift?.["id"] ?? null;
  db.ventas.push(venta);
  if (metodo === "fiao") {
    client!["saldo"] = money(cents(client!["saldo"]) + total);
    db.deudas.push({
      id: nextId(db),
      colmado_id: user["colmado_id"],
      id_cliente: client!["id"],
      id_venta: venta.id,
      monto_total: money(total),
      saldo_pendiente: money(total),
      fecha,
    });
  }
  return venta;
}

/** Anulación o devolución parcial, igual que en el servidor: la venta queda y se anota el movimiento. */
function registerRefund(db: Db, user: Row, id: number, data: Row, tipo: string) {
  manager(user);
  const ref = String(data["referencia"] ?? "");
  const venta = owned(db, "ventas", id, user);
  const existing = db.ventas
    .filter((v) => v["colmado_id"] === user["colmado_id"])
    .flatMap((v) => v["devoluciones"] ?? [])
    .find((r: Row) => r["referencia"] === ref);
  if (existing) {
    if (existing["id_venta"] !== venta["id"] || existing["tipo"] !== tipo)
      fail(409, "Referencia utilizada para otra devolución");
    return existing;
  }
  const motivo = String(data["motivo"] ?? "").trim();
  if (motivo.length < 3 || motivo.length > 200) fail(422, "Escribe el motivo (mínimo 3 letras).");
  if (venta["anulada"]) fail(409, "La venta ya está anulada");
  // Un reemplazo no mueve dinero: se registra aunque la caja esté cerrada.
  const shift = openShift(db, user, tipo !== "reemplazo");
  // Un reemplazo entrega otra unidad igual sin cobrar; lo dañado no vuelve al inventario.
  const damaged = tipo === "reemplazo" || !!data["danado"];
  const previous: Row[] = (venta["devoluciones"] ?? [])
    .filter((r: Row) => r["tipo"] !== "reemplazo")
    .flatMap((r: Row) => r["detalles"]);
  const mineOf = (d: Row) => previous.filter((x) => x["id_detalle"] === d["id"]);
  const left = (d: Row) => d["cantidad"] - mineOf(d).reduce((s, x) => s + x["cantidad"], 0);
  let items: [Row, number][];
  if (tipo === "anulacion") items = venta["detalles"].map((d: Row) => [d, left(d)]);
  else {
    const wanted: Row[] = data["detalles"] ?? [];
    if (!wanted.length) fail(422, "Indica cuántas unidades se devuelven.");
    items = wanted.map((w) => {
      const d = venta["detalles"].find((d: Row) => d["id_producto"] === Number(w["id_producto"]));
      if (!d) fail(422, "El producto no está en esta venta");
      const cantidad = Number(w["cantidad"]);
      if (!Number.isInteger(cantidad) || cantidad < 1) fail(422, "Cantidad no válida.");
      if (cantidad > left(d)) fail(409, `No puedes devolver más de lo vendido: ${d.nombre} (quedan ${left(d)})`);
      return [d, cantidad] as [Row, number];
    });
  }
  let total = 0;
  let tax = 0;
  const detalles = items
    .filter(([, n]) => n > 0)
    .map(([d, cantidad]) => {
      const subtotal = tipo === "reemplazo" ? 0 : cents(d["precio_venta"]) * cantidad;
      // Al devolver todo lo que queda se usa el ITBIS restante exacto.
      const itbis =
        tipo === "reemplazo"
          ? 0
          : cantidad === left(d)
          ? cents(d["itbis"] ?? 0) - mineOf(d).reduce((s, x) => s + cents(x["itbis"]), 0)
          : includedTax(subtotal, Number(d["tasa_itbis"] ?? 0));
      total += subtotal;
      tax += itbis;
      return {
        id: nextId(db),
        id_detalle: d["id"],
        id_producto: d["id_producto"],
        nombre: d["nombre"],
        cantidad,
        subtotal: money(subtotal),
        tasa_itbis: d["tasa_itbis"] ?? null,
        itbis: money(itbis),
      };
    });
  for (const d of detalles) {
    const p = db.productos.find((p) => p["id"] === d.id_producto);
    if (!p) continue;
    if (tipo === "reemplazo") {
      if (p["stock"] < d.cantidad) fail(409, "Stock insuficiente: " + p["nombre"]);
      p["stock"] -= d.cantidad;
    } else if (!damaged) p["stock"] += d.cantidad;
  }
  let reembolso = total;
  const debt = db.deudas.find((x) => x["id_venta"] === venta["id"]);
  if (debt) {
    const applied = Math.min(total, cents(debt["saldo_pendiente"]));
    const client = owned(db, "clientes", debt["id_cliente"], user);
    debt["saldo_pendiente"] = money(cents(debt["saldo_pendiente"]) - applied);
    client["saldo"] = money(cents(client["saldo"]) - applied);
    reembolso = total - applied;
  }
  const record = {
    id: nextId(db),
    colmado_id: user["colmado_id"],
    id_venta: venta["id"],
    usuario_id: user["id"],
    referencia: ref,
    tipo,
    motivo,
    fecha: new Date().toISOString(),
    total: money(total),
    impuesto: money(tax),
    reembolso: money(reembolso),
    danado: damaged,
    detalles,
    turno_id: shift?.["id"] ?? null,
  };
  venta["devoluciones"] = [...(venta["devoluciones"] ?? []), record];
  if (tipo === "anulacion") venta["anulada"] = true;
  return record;
}

function registerPayment(db: Db, user: Row, id: number, data: Row, fecha = new Date().toISOString(), cash = true) {
  const ref = String(data["referencia"] ?? "");
  const existing = db.abonos.find(
    (a) => a["colmado_id"] === user["colmado_id"] && a["referencia"] === ref,
  );
  if (existing) return existing;
  const monto = cents(data["monto"]);
  if (!(monto > 0)) fail(422, "Escribe un monto mayor que cero.");
  const metodo = data["metodo_pago"] ?? "efectivo";
  if (!["efectivo", "tarjeta", "transferencia"].includes(metodo)) fail(422, "Método de pago no válido.");
  const shift = cash ? openShift(db, user) : null;
  const debt = owned(db, "deudas", id, user);
  if (cents(debt["saldo_pendiente"]) < monto)
    fail(409, "El abono supera el saldo pendiente");
  const client = owned(db, "clientes", debt["id_cliente"], user);
  debt["saldo_pendiente"] = money(cents(debt["saldo_pendiente"]) - monto);
  client["saldo"] = money(cents(client["saldo"]) - monto);
  const abono = {
    id: nextId(db),
    colmado_id: user["colmado_id"],
    id_deuda: Number(id),
    monto: money(monto),
    referencia: ref,
    usuario_id: user["id"],
    fecha,
    metodo_pago: metodo,
    turno_id: shift?.["id"] ?? null,
  };
  db.abonos.push(abono);
  return abono;
}

/** Igual que el servidor: totales del turno a partir de lo registrado en él. */
function shiftSummary(db: Db, shift: Row) {
  const names = new Map(db.usuarios.map((u) => [u["id"], u["nombre"]]));
  const sales = db.ventas.filter((v) => v["turno_id"] === shift["id"]);
  const ventas: Row = { efectivo: 0, tarjeta: 0, transferencia: 0, fiao: 0 };
  const people = new Map<number, Row>();
  for (const v of sales) {
    ventas[v["metodo_pago"]] += cents(v["total"]);
    const p = people.get(v["usuario_id"]) ?? { nombre: names.get(v["usuario_id"]) ?? "?", ventas: 0, total: 0 };
    p["ventas"] += 1;
    p["total"] += cents(v["total"]);
    people.set(v["usuario_id"], p);
  }
  const abonos: Row = { efectivo: 0, tarjeta: 0, transferencia: 0 };
  for (const a of db.abonos.filter((x) => x["turno_id"] === shift["id"])) abonos[a["metodo_pago"] ?? "efectivo"] += cents(a["monto"]);
  const refunds = db.ventas
    .flatMap((v) => v["devoluciones"] ?? [])
    .filter((r: Row) => r["turno_id"] === shift["id"] && r["tipo"] !== "reemplazo");
  let back = 0;
  for (const r of refunds) {
    let amount = cents(r["reembolso"]);
    const nueva = sales.find((v) => v["id"] === r["id_venta_nueva"]);
    // En un cambio pagado con tarjeta o transferencia lo devuelto se descuenta de ese cobro.
    if (r["tipo"] === "cambio" && nueva && ["tarjeta", "transferencia"].includes(nueva["metodo_pago"])) {
      const offset = Math.min(amount, cents(nueva["total"]));
      ventas[nueva["metodo_pago"]] -= offset;
      amount -= offset;
    }
    back += amount;
  }
  const moves = db.movimientos_caja
    .filter((m) => m["turno_id"] === shift["id"])
    .map((m): Row => ({ ...m, usuario: names.get(m["usuario_id"]) ?? "?" }));
  const sum = (tipo: string) => moves.filter((m) => m["tipo"] === tipo).reduce((t, m) => t + cents(m["monto"]), 0);
  const expected = cents(shift["monto_inicial"]) + ventas["efectivo"] + abonos["efectivo"] + sum("entrada") - sum("salida") - back;
  const toMoney = (o: Row) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, money(v as number)]));
  return {
    ventas: toMoney(ventas),
    cantidad_ventas: sales.length,
    abonos: toMoney(abonos),
    devoluciones: money(back),
    cantidad_devoluciones: refunds.length,
    entradas: money(sum("entrada")),
    salidas: money(sum("salida")),
    efectivo_esperado: money(expected),
    por_persona: [...people.values()].map((p) => ({ ...p, total: money(p["total"]) })),
    movimientos: moves,
  };
}

function shiftOut(db: Db, shift: Row, user: Row) {
  const name = (id: number) => db.usuarios.find((u) => u["id"] === id)?.["nombre"] ?? "?";
  const out = {
    ...shift,
    responsable: name(shift["usuario_id"]),
    cerrado_por: shift["cerrado_por"] ? name(shift["cerrado_por"]) : null,
  };
  const data = shiftSummary(db, shift);
  // Cierre ciego: el cajero no ve el efectivo esperado hasta cerrar.
  if (!shift["cerrado"] && !["dueno", "admin"].includes(user["rol"])) return { ...out, movimientos: data.movimientos };
  return { ...out, ...data, ...(shift["cerrado"] ? { efectivo_esperado: shift["efectivo_esperado"] } : {}) };
}

function validSupplier(data: Row) {
  const nombre = String(data["nombre"] ?? "").trim();
  if (!nombre || nombre.length > 160) fail(422, "Escribe el nombre del proveedor.");
  return {
    nombre,
    telefono: String(data["telefono"] ?? "").trim() || null,
    rnc: taxId(data["rnc"]),
    activo: data["activo"] ?? true,
  };
}

/** Igual que el servidor: suma existencias y deja el costo de esta compra; el precio de venta no cambia. */
function registerPurchase(db: Db, user: Row, data: Row, fecha = new Date().toISOString()) {
  manager(user);
  const ref = String(data["referencia"] ?? "");
  const existing = db.compras.find((c) => c["colmado_id"] === user["colmado_id"] && c["referencia"] === ref);
  if (existing) {
    if (existing["id_proveedor"] !== data["id_proveedor"]) fail(409, "Referencia utilizada para otra compra");
    return existing;
  }
  const items: Row[] = data["detalles"] ?? [];
  if (!items.length) fail(422, "Agrega productos a la compra.");
  const ids = items.map((x) => Number(x["id_producto"]));
  if (new Set(ids).size !== ids.length) fail(422, "Agrupa las cantidades del mismo producto");
  const supplier = owned(db, "proveedores", data["id_proveedor"], user);
  if (!supplier["activo"]) fail(409, "El proveedor está desactivado");
  const lines = items.map((x) => {
    const p = owned(db, "productos", x["id_producto"], user);
    const cantidad = Number(x["cantidad"]);
    const costo = cents(x["costo_unitario"]);
    if (!Number.isInteger(cantidad) || cantidad < 1) fail(422, "Escribe una cantidad entera mayor que cero.");
    if (!(costo >= 0)) fail(422, "Escribe el costo por unidad.");
    if (!p["activo"]) fail(409, p["nombre"] + " está desactivado");
    return { p, cantidad, costo };
  });
  const compra = {
    id: nextId(db),
    colmado_id: user["colmado_id"],
    id_proveedor: supplier["id"],
    proveedor: supplier["nombre"],
    usuario: user["nombre"],
    referencia: ref,
    factura: String(data["factura"] ?? "").trim() || null,
    nota: String(data["nota"] ?? "").trim() || null,
    fecha,
    total: money(lines.reduce((t, l) => t + l.costo * l.cantidad, 0)),
    detalles: lines.map((l) => ({
      id: nextId(db),
      id_producto: l.p["id"],
      nombre: l.p["nombre"],
      cantidad: l.cantidad,
      costo_unitario: money(l.costo),
      subtotal: money(l.costo * l.cantidad),
    })),
  };
  for (const l of lines) {
    l.p["stock"] += l.cantidad;
    l.p["precio_compra"] = money(l.costo);
  }
  db.compras.push(compra);
  return compra;
}

// ---------- Rutas ----------

function demoToken(u: Row) {
  return "demo." + u["id"] + "." + (u["token_version"] ?? 0);
}

function cleanCode(code: unknown) {
  return String(code ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "");
}

async function route(
  db: Db,
  method: string,
  path: string,
  params: URLSearchParams,
  body: any,
  token: string | null,
): Promise<[number, any]> {
  // Autenticación
  if (method === "POST" && path === "/auth/register") {
    const email = String(body?.email ?? "").trim().toLowerCase();
    const nombre = String(body?.nombre ?? "").trim();
    const colmado = String(body?.colmado ?? "").trim();
    if (!nombre || !colmado) fail(422, "Escribe tu nombre y el del colmado.");
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) fail(422, "Revisa el correo electrónico.");
    if (String(body?.password ?? "").length < 12)
      fail(422, "La contraseña debe tener al menos 12 caracteres.");
    if (db.usuarios.some((u) => u["email"] === email)) fail(409, "Correo ya registrado");
    const store = { id: nextId(db), nombre: colmado };
    db.colmados.push(store);
    const user = {
      id: nextId(db),
      nombre,
      email,
      rol: "dueno",
      esta_activo: true,
      colmado_id: store.id,
      hash: await hash(body.password),
    };
    db.usuarios.push(user);
    return [201, publicUser(user)];
  }
  if (method === "POST" && path === "/auth/login") {
    const email = String(body?.username ?? "").trim().toLowerCase();
    const user = db.usuarios.find((u) => u["email"] === email);
    if (!user || user["hash"] !== (await hash(String(body?.password ?? ""))) || !user["esta_activo"])
      fail(401, "Credenciales inválidas");
    return [200, { access_token: demoToken(user!), token_type: "bearer" }];
  }
  if (method === "POST" && path === "/auth/restablecer") {
    // Misma respuesta si el correo no existe, el código es incorrecto o venció.
    const email = String(body?.email ?? "").trim().toLowerCase();
    if (String(body?.password ?? "").length < 12)
      fail(422, "La contraseña debe tener al menos 12 caracteres.");
    const target = db.usuarios.find((u) => u["email"] === email && u["esta_activo"]);
    const code = target?.["codigo"];
    if (!code || Date.parse(code.expira) <= Date.now()) fail(400, "Código inválido o vencido");
    if (code.hash !== (await hash(cleanCode(body?.codigo)))) {
      if (++code.intentos >= 5) delete target!["codigo"];
      fail(400, "Código inválido o vencido");
    }
    delete target!["codigo"];
    target!["hash"] = await hash(body.password);
    target!["token_version"] = (target!["token_version"] ?? 0) + 1;
    return [200, { detail: "Contraseña actualizada. Entra con la nueva." }];
  }

  const user = db.usuarios.find((u) => demoToken(u) === token);
  if (!user || !user["esta_activo"]) fail(401, "Tu sesión terminó. Vuelve a entrar.");
  const mine = <T extends Row>(rows: T[]) =>
    rows.filter((x) => x["colmado_id"] === user!["colmado_id"]);
  const seg = path.split("/").filter(Boolean);

  if (method === "GET" && path === "/auth/me") return [200, publicUser(user!)];
  if (path === "/auth/usuarios" || path.startsWith("/auth/usuarios/")) {
    if (user!["rol"] !== "dueno") fail(403, "Solo el dueño administra empleados");
    if (method === "GET")
      return [200, mine(db.usuarios).sort((a, b) => a["id"] - b["id"]).map(publicUser)];
    if (method === "POST" && path === "/auth/usuarios") {
      const email = String(body?.email ?? "").trim().toLowerCase();
      if (!String(body?.nombre ?? "").trim()) fail(422, "Escribe el nombre del empleado.");
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) fail(422, "Revisa el correo del empleado.");
      if (String(body?.password ?? "").length < 12)
        fail(422, "La contraseña inicial debe tener al menos 12 caracteres.");
      if (!["admin", "cajero"].includes(body?.rol)) fail(422, "Rol no válido.");
      if (db.usuarios.some((u) => u["email"] === email)) fail(409, "Correo ya registrado");
      const emp = {
        id: nextId(db),
        nombre: String(body.nombre).trim(),
        email,
        rol: body.rol,
        esta_activo: true,
        colmado_id: user!["colmado_id"],
        hash: await hash(body.password),
      };
      db.usuarios.push(emp);
      return [201, publicUser(emp)];
    }
    if (method === "POST" && seg[3] === "codigo") {
      const emp = owned(db, "usuarios", Number(seg[2]), user!);
      if (emp["rol"] === "dueno")
        fail(409, "El dueño recupera su acceso desde el equipo donde corre SysCol");
      if (!emp["esta_activo"]) fail(409, "Activa la cuenta antes de restablecer la contraseña");
      const abc = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
      const raw = Array.from(crypto.getRandomValues(new Uint32Array(10)), (n) => abc[n % abc.length]).join("");
      const codigo = `${raw.slice(0, 4)}-${raw.slice(4, 8)}-${raw.slice(8)}`;
      const expira = new Date(Date.now() + 30 * 60_000).toISOString();
      emp["codigo"] = { hash: await hash(cleanCode(codigo)), expira, intentos: 0 };
      return [200, { codigo, expira }];
    }
    if (method === "PATCH" && seg[3] === "estado") {
      const emp = owned(db, "usuarios", Number(seg[2]), user!);
      if (emp["rol"] === "dueno") fail(409, "No puedes desactivar al dueño");
      emp["esta_activo"] = params.get("activo") === "true";
      return [200, publicUser(emp)];
    }
  }

  // Inventario
  if (path === "/categorias") {
    if (method === "GET") return [200, pageOf(mine(db.categorias).sort(byIdDesc), params)];
    if (method === "POST") {
      manager(user!);
      const nombre = String(body?.nombre ?? "").trim();
      if (!nombre || nombre.length > 120) fail(422, "Escribe el nombre de la categoría.");
      const cat = { id: nextId(db), colmado_id: user!["colmado_id"], nombre };
      db.categorias.push(cat);
      return [201, cat];
    }
  }
  if (path === "/productos") {
    if (method === "GET") {
      const q = fold(params.get("q"));
      let rows = mine(db.productos);
      if (q)
        rows = rows.filter(
          (p) => fold(p["nombre"]).includes(q) || fold(p["codigo_barras"]).includes(q),
        );
      if (params.get("bajo_stock") === "true")
        rows = rows.filter((p) => p["stock"] <= p["stock_minimo"] && p["activo"]);
      return [200, pageOf(rows.sort(byName), params)];
    }
    if (method === "POST") {
      manager(user!);
      const data = validProduct(body ?? {});
      owned(db, "categorias", data.id_categoria, user!);
      const p = { id: nextId(db), colmado_id: user!["colmado_id"], stock: 0, ...data };
      db.productos.push(p);
      return [201, p];
    }
  }
  if (seg[0] === "productos" && seg[1]) {
    const p = owned(db, "productos", Number(seg[1]), user!);
    if (method === "PUT" && !seg[2]) {
      manager(user!);
      const data = validProduct(body ?? {});
      owned(db, "categorias", data.id_categoria, user!);
      Object.assign(p, data);
      return [200, p];
    }
    if (method === "POST" && seg[2] === "stock") {
      manager(user!);
      const cantidad = Number(body?.cantidad);
      if (!Number.isInteger(cantidad)) fail(422, "Escribe una cantidad entera de unidades.");
      if (String(body?.motivo ?? "").trim().length < 3)
        fail(422, "Escribe el motivo del ajuste (mínimo 3 letras).");
      if (p["stock"] + cantidad < 0) fail(409, "El ajuste deja stock negativo");
      p["stock"] += cantidad;
      return [200, p];
    }
  }

  // Proveedores y compras
  if (path === "/proveedores") {
    manager(user!);
    if (method === "GET") return [200, mine(db.proveedores).sort(byName)];
    if (method === "POST") {
      const s = { id: nextId(db), colmado_id: user!["colmado_id"], ...validSupplier(body ?? {}) };
      db.proveedores.push(s);
      return [201, s];
    }
  }
  if (seg[0] === "proveedores" && seg[1] && method === "PUT") {
    manager(user!);
    const s = owned(db, "proveedores", Number(seg[1]), user!);
    Object.assign(s, validSupplier(body ?? {}));
    return [200, s];
  }
  if (path === "/compras") {
    if (method === "GET") {
      manager(user!);
      const id = Number(params.get("id_proveedor"));
      return [200, pageOf(mine(db.compras).filter((c) => !id || c["id_proveedor"] === id).sort(byIdDesc), params)];
    }
    if (method === "POST") return [201, registerPurchase(db, user!, body ?? {})];
  }
  if (seg[0] === "compras" && seg[1] && method === "GET") {
    manager(user!);
    return [200, owned(db, "compras", Number(seg[1]), user!)];
  }

  // Clientes
  if (path === "/clientes") {
    if (method === "GET") {
      const q = fold(params.get("q"));
      let rows = mine(db.clientes);
      if (q)
        rows = rows.filter((c) => fold(c["nombre"]).includes(q) || c["telefono"].includes(q));
      return [200, pageOf(rows.sort(byName), params)];
    }
    if (method === "POST") {
      const c = {
        id: nextId(db),
        colmado_id: user!["colmado_id"],
        saldo: 0,
        anonimizado: null,
        ...validCustomer(body ?? {}),
      };
      db.clientes.push(c);
      return [201, c];
    }
  }
  if (seg[0] === "clientes" && seg[1] && method === "PUT") {
    manager(user!);
    const c = owned(db, "clientes", Number(seg[1]), user!);
    if (c["anonimizado"]) fail(409, "El cliente fue anonimizado y no se puede editar");
    const data = validCustomer(body ?? {});
    if (cents(data.limite_credito) < cents(c["saldo"]))
      fail(409, "El límite no puede ser menor que la deuda actual");
    Object.assign(c, data);
    return [200, c];
  }
  if (seg[0] === "clientes" && seg[1] && seg[2] === "anonimizar" && method === "POST") {
    // Borra los datos personales; ventas, deudas y abonos siguen apuntando al mismo id.
    manager(user!);
    const c = owned(db, "clientes", Number(seg[1]), user!);
    if (c["anonimizado"]) return [200, c];
    if (cents(c["saldo"]) > 0)
      fail(409, "El cliente debe fiao: cobra o salda la deuda antes de anonimizarlo");
    Object.assign(c, {
      nombre: "Cliente anonimizado #" + c["id"],
      telefono: "",
      rnc: null,
      razon_social: null,
      consentimiento_whatsapp: false,
      limite_credito: money(0),
      anonimizado: new Date().toISOString(),
    });
    return [200, c];
  }

  // Ventas, fiao y abonos
  if (path === "/ventas") {
    if (method === "GET") return [200, pageOf(mine(db.ventas).sort(byIdDesc), params)];
    if (method === "POST") return [201, registerSale(db, user!, body ?? {})];
  }
  if (seg[0] === "ventas" && seg[1] && seg[2] === "cambio" && method === "POST") {
    // La demo guarda solo si toda la petición termina bien, así que el cambio es todo o nada.
    const data = body ?? {};
    const original = owned(db, "ventas", Number(seg[1]), user!);
    const buyer = db.clientes.find((c) => c["id"] === original["id_cliente"]);
    const back = registerRefund(db, user!, Number(seg[1]), { ...data, detalles: data.devolver }, "cambio");
    const venta =
      db.ventas.find((v) => v["id"] === back["id_venta_nueva"]) ??
      registerSale(db, user!, {
        referencia: "cambio-" + data.referencia,
        id_cliente: buyer && !buyer["anonimizado"] ? buyer["id"] : null,
        metodo_pago: data.metodo_pago,
        detalles: data.llevar,
      });
    back["id_venta_nueva"] = venta["id"];
    const net = (venta["metodo_pago"] === "fiao" ? 0 : cents(venta["total"])) - cents(back["reembolso"]);
    return [201, { devolucion: back, venta, cobrar: money(Math.max(net, 0)), devolver: money(Math.max(-net, 0)) }];
  }
  if (seg[0] === "ventas" && seg[1] && method === "POST" && ["anular", "devoluciones", "reemplazo"].includes(seg[2]))
    return [
      201,
      registerRefund(
        db,
        user!,
        Number(seg[1]),
        body ?? {},
        ({ anular: "anulacion", devoluciones: "devolucion", reemplazo: "reemplazo" } as Row)[seg[2]],
      ),
    ];
  if (seg[0] === "ventas" && seg[1] && seg[1] !== "exportar" && method === "GET")
    return [200, owned(db, "ventas", Number(seg[1]), user!)];
  if (path === "/deudas" && method === "GET")
    return [200, pageOf(mine(db.deudas).sort(byIdDesc), params)];
  if (seg[0] === "deudas" && seg[2] === "abonos" && method === "POST")
    return [201, registerPayment(db, user!, Number(seg[1]), body ?? {})];
  // Caja por turnos
  if (seg[0] === "caja") {
    const isManager = ["dueno", "admin"].includes(user!["rol"]);
    if (path === "/caja/actual" && method === "GET") {
      const shift = openShift(db, user!, false);
      return [200, shift ? shiftOut(db, shift, user!) : null];
    }
    if (path === "/caja/abrir" && method === "POST") {
      const open = openShift(db, user!, false);
      if (open) fail(409, "La caja ya está abierta por " + db.usuarios.find((u) => u["id"] === open["usuario_id"])?.["nombre"]);
      const inicial = cents(body?.monto_inicial ?? 0);
      if (!(inicial >= 0)) fail(422, "Escribe el efectivo inicial.");
      const shift = {
        id: nextId(db),
        colmado_id: user!["colmado_id"],
        usuario_id: user!["id"],
        abierto: new Date().toISOString(),
        monto_inicial: money(inicial),
        cerrado: null,
        cerrado_por: null,
        efectivo_esperado: null,
        efectivo_contado: null,
        diferencia: null,
        nota: null,
      };
      db.turnos.push(shift);
      return [201, shiftOut(db, shift, user!)];
    }
    if (path === "/caja/movimientos" && method === "POST") {
      const ref = String(body?.referencia ?? "");
      const existing = mine(db.movimientos_caja).find((m) => m["referencia"] === ref);
      if (existing) return [201, existing];
      const monto = cents(body?.monto);
      const motivo = String(body?.motivo ?? "").trim();
      if (!["entrada", "salida"].includes(body?.tipo)) fail(422, "Tipo no válido.");
      if (!(monto > 0)) fail(422, "Escribe un monto mayor que cero.");
      if (motivo.length < 3 || motivo.length > 200) fail(422, "Escribe el motivo (mínimo 3 letras).");
      const shift = openShift(db, user!);
      const move = {
        id: nextId(db),
        colmado_id: user!["colmado_id"],
        turno_id: shift!["id"],
        usuario_id: user!["id"],
        referencia: ref,
        tipo: body.tipo,
        monto: money(monto),
        motivo,
        fecha: new Date().toISOString(),
      };
      db.movimientos_caja.push(move);
      return [201, move];
    }
    if (path === "/caja/turnos" && method === "GET")
      return [
        200,
        pageOf(
          mine(db.turnos)
            .filter((t) => t["cerrado"] && (isManager || t["usuario_id"] === user!["id"]))
            .sort(byIdDesc)
            .map((t) => shiftOut(db, t, user!)),
          params,
        ),
      ];
    if (seg[1] === "turnos" && seg[2]) {
      const shift = owned(db, "turnos", Number(seg[2]), user!);
      if (shift["usuario_id"] !== user!["id"] && !isManager) fail(404, "Registro no encontrado");
      if (method === "GET" && !seg[3]) return [200, shiftOut(db, shift, user!)];
      if (method === "POST" && seg[3] === "cerrar") {
        if (shift["cerrado"]) fail(409, "Este turno ya está cerrado y no se puede modificar");
        if (shift["usuario_id"] !== user!["id"] && !isManager)
          fail(403, "Solo quien abrió la caja o un administrador puede cerrarla");
        const counted = cents(body?.efectivo_contado);
        if (!(counted >= 0)) fail(422, "Escribe el efectivo contado.");
        const expected = cents(shiftSummary(db, shift).efectivo_esperado);
        Object.assign(shift, {
          efectivo_esperado: money(expected),
          efectivo_contado: money(counted),
          diferencia: money(counted - expected),
          nota: String(body?.nota ?? "").trim().slice(0, 300) || null,
          cerrado: new Date().toISOString(),
          cerrado_por: user!["id"],
        });
        return [200, shiftOut(db, shift, user!)];
      }
    }
  }
  if (path === "/abonos" && method === "GET")
    return [200, pageOf(mine(db.abonos).sort(byIdDesc), params)];

  // Reportes
  if (path === "/reportes" && method === "GET") {
    manager(user!);
    const desde = params.get("desde") || "";
    const hasta = params.get("hasta") || "";
    if (!desde || !hasta || hasta < desde) fail(422, "Selecciona un período válido");
    const days = (Date.parse(hasta) - Date.parse(desde)) / 86400000;
    if (days > 366) fail(422, "Selecciona un período de hasta 366 días");
    const ventas = mine(db.ventas).filter((v) => {
      const d = drDate(v["fecha"]);
      return d >= desde && d <= hasta;
    });
    // Las devoluciones cuentan en el día en que se hicieron.
    const devs: Row[] = mine(db.ventas)
      .flatMap((v) => v["devoluciones"] ?? [])
      .filter((r: Row) => drDate(r["fecha"]) >= desde && drDate(r["fecha"]) <= hasta);
    const top = new Map<number, { nombre: string; cantidad: number; total: number }>();
    const add = (lines: Row[], sign: number) => {
      for (const d of lines) {
        const row = top.get(d["id_producto"]) ?? { nombre: d["nombre"], cantidad: 0, total: 0 };
        row.cantidad += sign * d["cantidad"];
        row.total += sign * cents(d["subtotal"]);
        top.set(d["id_producto"], row);
      }
    };
    add(ventas.flatMap((v) => v["detalles"]), 1);
    add(devs.filter((r) => r["tipo"] !== "reemplazo").flatMap((r) => r["detalles"]), -1);
    const back = devs.reduce((s, r) => s + cents(r["total"]), 0);
    return [
      200,
      {
        ventas: ventas.filter((v) => !v["anulada"]).length,
        total: money(ventas.reduce((s, v) => s + cents(v["total"]), 0) - back),
        itbis: money(
          ventas.reduce((s, v) => s + cents(v["impuesto"] || 0), 0) -
            devs.reduce((s, r) => s + cents(r["impuesto"]), 0),
        ),
        devoluciones: money(back),
        deuda_pendiente: money(mine(db.clientes).reduce((s, c) => s + cents(c["saldo"]), 0)),
        productos: [...top.values()]
          .filter((r) => r.cantidad > 0)
          .sort((a, b) => b.cantidad - a.cantidad)
          .slice(0, 20)
          .map((r) => ({ ...r, total: money(r.total) })),
      },
    ];
  }

  // Facturación electrónica
  if (path === "/colmado") {
    const store = db.colmados.find((c) => c["id"] === user!["colmado_id"])!;
    if (method === "PUT") {
      manager(user!);
      const pasos: string[] = Array.isArray(body?.pasos_fe) ? body.pasos_fe : [];
      if (pasos.some((x) => !PASOS_FE.includes(x))) fail(422, "Paso no válido.");
      store["rnc"] = taxId(body?.rnc);
      store["razon_social"] = String(body?.razon_social ?? "").trim() || null;
      store["direccion"] = String(body?.direccion ?? "").trim() || null;
      store["pasos_fe"] = PASOS_FE.filter((x) => pasos.includes(x));
    }
    if (method === "GET" || method === "PUT")
      return [
        200,
        {
          id: store["id"],
          nombre: store["nombre"],
          rnc: store["rnc"] ?? null,
          razon_social: store["razon_social"] ?? null,
          direccion: store["direccion"] ?? null,
          pasos_fe: store["pasos_fe"] ?? [],
        },
      ];
  }
  if (path === "/fiscal/resumen" && method === "GET") {
    manager(user!);
    const today = drDate(new Date().toISOString());
    const since = drDate(new Date(Date.parse(today + "T12:00:00" + DR_OFFSET) - 29 * 86400000).toISOString());
    const month = today.slice(0, 8) + "01";
    const ventas = mine(db.ventas);
    const last30 = ventas.filter((v) => !v["anulada"] && drDate(v["fecha"]) >= since);
    const byRate = new Map<number, { total: number; itbis: number }>();
    for (const v of ventas.filter((v) => drDate(v["fecha"]) >= month))
      for (const d of v["detalles"]) {
        const rate = d.tasa_itbis ?? 18;
        const row = byRate.get(rate) ?? { total: 0, itbis: 0 };
        row.total += cents(d.subtotal);
        row.itbis += cents(d.itbis ?? 0);
        byRate.set(rate, row);
      }
    for (const r of ventas.flatMap((v) => v["devoluciones"] ?? []))
      if (drDate(r["fecha"]) >= month)
        for (const d of r["detalles"]) {
          const rate = d.tasa_itbis ?? 18;
          const row = byRate.get(rate) ?? { total: 0, itbis: 0 };
          row.total -= cents(d.subtotal);
          row.itbis -= cents(d.itbis);
          byRate.set(rate, row);
        }
    const rows = [...byRate.entries()].filter(([, r]) => r.total || r.itbis).sort((a, b) => b[0] - a[0]);
    const withRnc = last30.filter((v) => !!fiscal(db, v).rnc).length;
    return [
      200,
      {
        ventas_30_dias: last30.length,
        limite_facturador_gratuito: LIMITE_FACTURADOR_GRATUITO,
        recomendacion: last30.length <= LIMITE_FACTURADOR_GRATUITO ? "facturador_gratuito" : "proveedor",
        ventas_con_rnc_30_dias: withRnc,
        mes: {
          desde: month,
          por_tasa: rows.map(([tasa, r]) => ({
            tasa,
            total: money(r.total),
            base: money(r.total - r.itbis),
            itbis: money(r.itbis),
          })),
          itbis: money(rows.reduce((s, [, r]) => s + r.itbis, 0)),
        },
      },
    ];
  }
  if (path === "/ventas/exportar" && method === "GET") {
    manager(user!);
    const desde = params.get("desde") || "";
    const hasta = params.get("hasta") || "";
    if (!desde || !hasta || hasta < desde) fail(422, "Selecciona un período válido");
    const cell = (v: any) => {
      const t = String(v ?? "");
      return /[",\r\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
    };
    // shortcut: la demo no exporta filas de devoluciones (el servidor sí); añadirlas si la demo se usa para contabilidad.
    const lines = [
      "venta,fecha,hora,metodo_pago,cliente,rnc_cedula_cliente,razon_social_cliente,producto,cantidad,precio_unitario,tasa_itbis,base_imponible,itbis,total_linea",
    ];
    const ventas = mine(db.ventas)
      .filter((v) => {
        const d = drDate(v["fecha"]);
        return d >= desde && d <= hasta;
      })
      .sort((a, b) => a["fecha"].localeCompare(b["fecha"]) || a["id"] - b["id"]);
    for (const v of ventas) {
      const c = db.clientes.find((c) => c["id"] === v["id_cliente"]);
      const hora = new Intl.DateTimeFormat("en-GB", {
        timeZone: "America/Santo_Domingo",
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(v["fecha"]));
      for (const d of v["detalles"]) {
        const itbis = cents(d.itbis ?? 0);
        lines.push(
          [
            v["id"], drDate(v["fecha"]), hora, v["metodo_pago"], c?.["nombre"] ?? "",
            fiscal(db, v).rnc ?? "", fiscal(db, v).razon_social ?? "", d.nombre, d.cantidad,
            Number(d.precio_venta).toFixed(2), d.tasa_itbis ?? "",
            money(cents(d.subtotal) - itbis).toFixed(2), money(itbis).toFixed(2),
            Number(d.subtotal).toFixed(2),
          ].map(cell).join(","),
        );
      }
    }
    return [200, { __csv: "\ufeff" + lines.join("\r\n") + "\r\n" }];
  }

  // Recordatorio por WhatsApp
  if (seg[0] === "whatsapp" && seg[1] && method === "GET") {
    const c = owned(db, "clientes", Number(seg[1]), user!);
    if (!c["consentimiento_whatsapp"]) fail(409, "El cliente no ha autorizado recordatorios");
    if (cents(c["saldo"]) <= 0) fail(409, "El cliente no tiene saldo pendiente");
    const mensaje = `Hola ${c["nombre"]}, te recordamos tu saldo pendiente de RD$ ${Number(c["saldo"]).toFixed(2)}. Gracias.`;
    return [
      200,
      {
        modo: "manual",
        mensaje,
        url: "https://wa.me/" + c["telefono"].replace(/^\+/, "") + "?text=" + encodeURIComponent(mensaje),
      },
    ];
  }

  return fail(404, "Ruta no encontrada en la demo");
}

/** Sustituto de `fetch` para las llamadas a `/api` en modo demo. */
export async function demoFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const url = new URL(input, location.origin);
  const path = url.pathname.replace(/^\/api/, "") || "/";
  const method = (init.method || "GET").toUpperCase();
  let body: any;
  if (init.body instanceof URLSearchParams) body = Object.fromEntries(init.body);
  else if (typeof init.body === "string") body = JSON.parse(init.body);
  const headers = new Headers(init.headers);
  const token = (headers.get("Authorization") || "").replace(/^Bearer /, "") || null;

  const db = await database();
  // Trabajamos sobre una copia: si una regla falla, nada queda a medias.
  const draft: Db = structuredClone(db);
  try {
    const [status, data] = await route(draft, method, path, url.searchParams, body, token);
    if (method !== "GET") save(draft);
    await new Promise((r) => setTimeout(r, 120)); // un poco de latencia realista
    if (data && typeof data === "object" && "__csv" in data)
      return new Response(data.__csv, {
        status,
        headers: { "Content-Type": "text/csv; charset=utf-8" },
      });
    return json(status, structuredClone(data));
  } catch (e) {
    if (e instanceof ApiError) return json(e.status, { detail: e.message });
    return json(500, { detail: "Algo salió mal en la demo. Intenta otra vez." });
  }
}

function json(status: number, data: unknown) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

// ---------- Datos de ejemplo ----------

async function seed(): Promise<Db> {
  const db: Db = {
    seq: 0,
    colmados: [],
    usuarios: [],
    categorias: [],
    productos: [],
    clientes: [],
    ventas: [],
    deudas: [],
    abonos: [],
    turnos: [],
    movimientos_caja: [],
    proveedores: [],
    compras: [],
  };
  const store: Row = {
    id: nextId(db),
    nombre: "Colmado La Esquina",
    rnc: null,
    razon_social: null,
    direccion: "Calle Duarte #12, Villa Mella",
    pasos_fe: ["rnc", "oficina_virtual"],
  };
  db.colmados.push(store);
  const owner = {
    id: nextId(db),
    nombre: "Ramón",
    email: DEMO_EMAIL,
    rol: "dueno",
    esta_activo: true,
    colmado_id: store.id,
    hash: await hash(DEMO_PASSWORD),
  };
  db.usuarios.push(owner, {
    id: nextId(db),
    nombre: "Yeison Mateo",
    email: "cajero@syscol.app",
    rol: "cajero",
    esta_activo: true,
    colmado_id: store.id,
    hash: await hash("cajero-de-prueba"),
  });

  const cats: Record<string, number> = {};
  for (const nombre of ["Víveres", "Bebidas", "Lácteos y embutidos", "Limpieza", "Higiene"]) {
    const id = nextId(db);
    cats[nombre] = id;
    db.categorias.push({ id, colmado_id: store.id, nombre });
  }

  // Víveres básicos exentos de ITBIS en la demo; el resto con la tasa general.
  const exentos = new Set([
    "Arroz selecto 5 lb", "Habichuelas rojas 1 lb", "Azúcar crema 2 lb", "Café molido 1 lb",
    "Espaguetis 1 lb", "Leche evaporada", "Huevos (unidad)", "Queso de freír 1 lb",
  ]);
  const productos: [string, string, string | null, number, number, number, number][] = [
    ["Arroz selecto 5 lb", "Víveres", "7460101000011", 230, 285, 60, 10],
    ["Habichuelas rojas 1 lb", "Víveres", "7460101000028", 70, 95, 30, 8],
    ["Aceite vegetal 32 oz", "Víveres", "7460101000035", 255, 310, 22, 6],
    ["Azúcar crema 2 lb", "Víveres", null, 70, 90, 25, 8],
    ["Café molido 1 lb", "Víveres", "7460101000042", 195, 240, 8, 4],
    ["Espaguetis 1 lb", "Víveres", null, 38, 50, 40, 10],
    ["Salsa de tomate 8 oz", "Víveres", null, 22, 30, 36, 10],
    ["Refresco cola 2 L", "Bebidas", "7460202000017", 95, 120, 40, 10],
    ["Agua 1 galón", "Bebidas", null, 45, 60, 14, 10],
    ["Jugo de naranja 1 L", "Bebidas", null, 85, 110, 12, 5],
    ["Cerveza 12 oz", "Bebidas", null, 95, 125, 48, 24],
    ["Leche evaporada", "Lácteos y embutidos", null, 58, 72, 30, 12],
    ["Salami 1 lb", "Lácteos y embutidos", "7460303000019", 160, 195, 14, 5],
    ["Queso de freír 1 lb", "Lácteos y embutidos", null, 210, 260, 9, 4],
    ["Huevos (unidad)", "Lácteos y embutidos", null, 8, 11, 90, 30],
    ["Detergente en polvo 1 kg", "Limpieza", null, 140, 175, 15, 5],
    ["Cloro 1 galón", "Limpieza", null, 95, 125, 11, 4],
    ["Jabón de cuaba", "Limpieza", null, 30, 45, 4, 6],
    ["Pasta dental", "Higiene", null, 75, 95, 16, 5],
    ["Papel higiénico 4 rollos", "Higiene", null, 110, 140, 18, 6],
  ];
  for (const [nombre, cat, codigo, compra, venta, stock, minimo] of productos)
    db.productos.push({
      id: nextId(db),
      colmado_id: store.id,
      nombre,
      id_categoria: cats[cat],
      codigo_barras: codigo,
      precio_compra: compra,
      precio_venta: venta,
      stock,
      stock_minimo: minimo,
      activo: true,
      tasa_itbis: exentos.has(nombre) ? 0 : 18,
    });

  const clientes: [string, string, number, boolean][] = [
    ["Doña Marta Rodríguez", "+18095551234", 3000, true],
    ["Juan Pérez", "+18295550198", 1500, true],
    ["Carmen Báez", "+18495557711", 2000, false],
    ["Ferretería El Progreso", "+18095558800", 5000, false],
    ["José Núñez", "+18095553390", 1000, true],
    ["Luisa Almonte", "+18295554420", 2500, true],
  ];
  for (const [nombre, telefono, limite, wa] of clientes)
    db.clientes.push({
      rnc: nombre.startsWith("Ferretería") ? "131000017" : null,
      razon_social: nombre.startsWith("Ferretería") ? "Ferretería El Progreso SRL" : null,
      id: nextId(db),
      colmado_id: store.id,
      nombre,
      telefono,
      limite_credito: limite,
      saldo: 0,
      consentimiento_whatsapp: wa,
    });

  // Ventas de los últimos días, generadas con las mismas reglas de la caja.
  const pid = (name: string) => db.productos.find((p) => p["nombre"] === name)!["id"];
  const cid = (name: string) => db.clientes.find((c) => c["nombre"] === name)!["id"];
  const plan: [number, number, string, string | null, [string, number][]][] = [
    [6, 9, "efectivo", null, [["Arroz selecto 5 lb", 1], ["Aceite vegetal 32 oz", 1]]],
    [6, 13, "fiao", "Doña Marta Rodríguez", [["Arroz selecto 5 lb", 2], ["Salami 1 lb", 2], ["Leche evaporada", 3]]],
    [5, 10, "efectivo", null, [["Refresco cola 2 L", 2], ["Huevos (unidad)", 12]]],
    [5, 18, "transferencia", null, [["Cerveza 12 oz", 12]]],
    [4, 8, "fiao", "Juan Pérez", [["Café molido 1 lb", 1], ["Azúcar crema 2 lb", 2]]],
    [4, 16, "tarjeta", null, [["Detergente en polvo 1 kg", 1], ["Cloro 1 galón", 1], ["Papel higiénico 4 rollos", 1]]],
    [3, 11, "efectivo", null, [["Espaguetis 1 lb", 3], ["Salsa de tomate 8 oz", 3], ["Queso de freír 1 lb", 1]]],
    [3, 19, "fiao", "José Núñez", [["Arroz selecto 5 lb", 1], ["Habichuelas rojas 1 lb", 2], ["Aceite vegetal 32 oz", 1]]],
    [2, 9, "efectivo", null, [["Huevos (unidad)", 30], ["Leche evaporada", 2]]],
    [2, 17, "fiao", "Doña Marta Rodríguez", [["Refresco cola 2 L", 2], ["Salami 1 lb", 1], ["Jugo de naranja 1 L", 2]]],
    [1, 10, "efectivo", null, [["Agua 1 galón", 4], ["Pasta dental", 1]]],
    [1, 15, "fiao", "Luisa Almonte", [["Arroz selecto 5 lb", 2], ["Aceite vegetal 32 oz", 1], ["Habichuelas rojas 1 lb", 3]]],
    [0, 8, "efectivo", null, [["Café molido 1 lb", 1], ["Leche evaporada", 2], ["Huevos (unidad)", 6]]],
    [0, 9, "tarjeta", null, [["Cerveza 12 oz", 6], ["Refresco cola 2 L", 1]]],
    [0, 7, "transferencia", "Ferretería El Progreso", [["Agua 1 galón", 6], ["Cloro 1 galón", 2]]],
  ];
  const now = Date.now();
  const at = (daysAgo: number, hour: number) => {
    const day = drDate(new Date(now - daysAgo * 86400000).toISOString());
    // La hora local dominicana es UTC-4.
    const iso = new Date(day + "T" + String(hour).padStart(2, "0") + ":15:00-04:00");
    return new Date(Math.min(iso.getTime(), now - 60000)).toISOString();
  };
  for (const [daysAgo, hour, metodo, cliente, items] of plan)
    registerSale(
      db,
      owner,
      {
        referencia: crypto.randomUUID(),
        metodo_pago: metodo,
        id_cliente: cliente ? cid(cliente) : null,
        detalles: items.map(([name, cantidad]) => ({ id_producto: pid(name), cantidad })),
      },
      at(daysAgo, hour),
      false,
    );

  // Algunos abonos: uno salda la deuda de José, otro abona parte de Marta.
  const debtOf = (name: string) => db.deudas.filter((d) => d["id_cliente"] === cid(name));
  registerPayment(db, owner, debtOf("José Núñez")[0]["id"], { referencia: crypto.randomUUID(), monto: debtOf("José Núñez")[0]["monto_total"] }, at(1, 12), false);
  registerPayment(db, owner, debtOf("Doña Marta Rodríguez")[0]["id"], { referencia: crypto.randomUUID(), monto: 500 }, at(0, 10), false);
  // Dos proveedores y una compra de la semana pasada.
  const supplierOf = (nombre: string, telefono: string) => {
    const s = { id: nextId(db), colmado_id: store["id"], nombre, telefono, rnc: null, activo: true };
    db.proveedores.push(s);
    return s;
  };
  const duarte = supplierOf("Distribuidora Duarte", "809-555-0141");
  supplierOf("Embotelladora del Cibao", "809-555-0177");
  registerPurchase(
    db,
    owner,
    {
      referencia: crypto.randomUUID(),
      id_proveedor: duarte["id"],
      factura: "B0100000457",
      detalles: [
        { id_producto: pid("Café molido 1 lb"), cantidad: 12, costo_unitario: db.productos.find((p) => p["id"] === pid("Café molido 1 lb"))!["precio_compra"] },
        { id_producto: pid("Leche evaporada"), cantidad: 24, costo_unitario: db.productos.find((p) => p["id"] === pid("Leche evaporada"))!["precio_compra"] },
      ],
    },
    at(6, 9),
  );
  // La demo empieza con la caja abierta para poder vender enseguida.
  db.turnos.push({
    id: nextId(db),
    colmado_id: store["id"],
    usuario_id: owner["id"],
    abierto: at(0, 7),
    monto_inicial: 2000,
    cerrado: null,
    cerrado_por: null,
    efectivo_esperado: null,
    efectivo_contado: null,
    diferencia: null,
    nota: null,
  });
  return db;
}
