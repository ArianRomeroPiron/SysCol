import { Component, OnDestroy, signal, computed } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FormsModule } from "@angular/forms";
import {
  DEMO,
  DEMO_EMAIL,
  DEMO_PASSWORD,
  resetDemo,
  send,
} from "./transport";

type Row = Record<string, any>;
@Component({
  selector: "app-root",
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: "./app.html",
})
export class App implements OnDestroy {
  user = signal<Row | null>(null);
  tab = signal("ventas");
  busy = signal(false);
  error = signal("");
  notice = signal("");
  registering = false;
  shift = signal<Row | null>(null);
  shifts = signal<Row[]>([]);
  shiftReport = signal<Row | null>(null);
  openAmount: any = "";
  cashMove = { tipo: "salida", monto: "" as any, motivo: "" };
  cashMoveRef = "";
  closeForm = { efectivo_contado: "" as any, nota: "" };
  paymentMethods: Record<number, string> = {};
  recovering = false;
  recovery = { email: "", codigo: "", password: "" };
  issuedCode = signal<{ nombre: string; codigo: string; expira: string } | null>(
    null,
  );
  /** Versión de prueba: la API y los datos viven en este navegador. */
  readonly demo = DEMO;
  credentials = { nombre: "", colmado: "", email: "", password: "" };
  products = signal<Row[]>([]);
  suppliers = signal<Row[]>([]);
  purchases = signal<Row[]>([]);
  buyResults = signal<Row[]>([]);
  buyLines = signal<Row[]>([]);
  buySearch = "";
  buySupplier: number | null = null;
  buyInvoice = "";
  buyNote = "";
  buyRef = "";
  supplier: Row = { nombre: "", telefono: "", rnc: "" };
  categories = signal<Row[]>([]);
  customers = signal<Row[]>([]);
  debts = signal<Row[]>([]);
  payments = signal<Row[]>([]);
  employees = signal<Row[]>([]);
  sales = signal<Row[]>([]);
  report = signal<Row | null>(null);
  cart = signal<
    { id_producto: number; nombre: string; cantidad: number; precio: number }[]
  >([]);
  total = computed(
    () =>
      this.cart().reduce(
        (sum, x) => sum + Math.round(x.precio * 100) * x.cantidad,
        0,
      ) / 100,
  );
  isManager = computed(() => ["dueno", "admin"].includes(this.user()?.["rol"]));
  product: Row = this.newProduct();
  customer: Row = this.newCustomer();
  employee = { nombre: "", email: "", password: "", rol: "cajero" };
  category = "";
  search = "";
  customerSearch = "";
  /** Clientes encontrados por la última búsqueda en el punto de venta. */
  customerMatches = signal<number | null>(null);
  async findCustomers() {
    await this.run(async () => {
      const found: Row[] = await this.api(
        "/clientes?limit=200&q=" + encodeURIComponent(this.customerSearch),
      );
      this.customers.set(found);
      const q = this.customerSearch.trim();
      this.customerMatches.set(q ? found.length : null);
      if (q && found.length === 1) this.customerId = found[0]["id"];
      else if (!found.some((c) => c["id"] === this.customerId))
        this.customerId = null;
    });
  }
  offset = 0;
  paymentsOffset = 0;
  pageSize = 50;
  /** Último término buscado, para explicar resultados vacíos. */
  searched = signal("");
  customerId: number | null = null;
  method = "efectivo";
  reference = this.uuid();
  paymentRefs: Record<number, string> = {};
  paymentValues: Record<number, number> = {};
  stockValues: Record<number, number> = {};
  stockReasons: Record<number, string> = {};
  from = this.today();
  to = this.today();
  receipt = signal<Row | null>(null);
  private token = "";

  /** Trazos de iconos (24×24, estilo línea) dibujados en el propio SVG. */
  readonly icons: Record<string, string> = {
    store:
      "M2 7l4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4M2 7h20M22 7v3a2 2 0 0 1-2 2 2.7 2.7 0 0 1-2-.9 2.7 2.7 0 0 1-2 .9 2.7 2.7 0 0 1-2-.9 2.7 2.7 0 0 1-2 .9 2.7 2.7 0 0 1-2-.9 2.7 2.7 0 0 1-2 .9 2.7 2.7 0 0 1-2-.9A2.7 2.7 0 0 1 4 12a2 2 0 0 1-2-2V7",
    ventas:
      "M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1ZM16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8M12 17.5v-11",
    inventario:
      "M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73zM12 22V12M3.29 7 12 12l8.71-5M7.5 4.27l9 5.15",
    clientes:
      "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M5 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75",
    fiao: "M13.4 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7.4M2 6h4M2 10h4M2 14h4M2 18h4M21.38 5.63a1 1 0 1 0-3-3l-5.02 5a2 2 0 0 0-.5.86l-.84 2.87a.5.5 0 0 0 .62.62l2.87-.84a2 2 0 0 0 .86-.5z",
    historial: "M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8M3 3v5h5M12 7v5l4 2",
    reportes: "M3 3v16a2 2 0 0 0 2 2h16M18 17V9M13 17V5M8 17v-3",
    compras:
      "M3 7h11v9H3zM14 10h4l3 3v3h-7M7.5 19a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3M17.5 19a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3",
    caja: "M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4",
    equipo:
      "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M5 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0M19 8v6M22 11h-6",
    search: "M3 11a8 8 0 1 0 16 0 8 8 0 1 0-16 0M21 21l-4.3-4.3",
    plus: "M5 12h14M12 5v14",
    x: "M18 6 6 18M6 6l12 12",
    logout: "M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9",
    chat: "M7.9 20A9 9 0 1 0 4 16.1L2 22Z",
    print:
      "M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2M6 9V3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v6M6 14h12v8H6z",
    arrow: "M5 12h14M12 5l7 7-7 7",
    left: "m15 18-6-6 6-6",
    right: "m9 18 6-6-6-6",
    edit: "M21.17 6.81a1 1 0 0 0-3.99-3.99L3.84 16.17a2 2 0 0 0-.5.83l-1.32 4.35a.5.5 0 0 0 .62.62l4.35-1.32a2 2 0 0 0 .83-.5z",
    alert:
      "M12 9v4M12 17h.01M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z",
    check: "M20 6 9 17l-5-5",
    fiscal:
      "M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7ZM14 2v4a2 2 0 0 0 2 2h4M9 15l2 2 4-4",
    download: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3",
    external: "M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6",
    help: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3M12 17h.01",
    flag: "M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1zM4 22v-7",
    tag: "M12.59 2.59A2 2 0 0 0 11.17 2H4a2 2 0 0 0-2 2v7.17a2 2 0 0 0 .59 1.42l8.7 8.7a2.43 2.43 0 0 0 3.42 0l6.58-6.58a2.43 2.43 0 0 0 0-3.42zM7 7.5a.5.5 0 1 0 1 0 .5.5 0 1 0-1 0",
  };

  readonly sections: Record<string, { title: string; desc: string }> = {
    ventas: {
      title: "Una nueva venta",
      desc: "Busca el producto, agrégalo a la cuenta y cobra.",
    },
    compras: {
      title: "Compras a proveedores",
      desc: "Lo que compras suma existencias y actualiza el costo. El precio de venta lo cambias tú.",
    },
    caja: {
      title: "Caja del turno",
      desc: "Abre la caja con el efectivo inicial, anota entradas y salidas, y ciérrala contando el efectivo.",
    },
    inventario: {
      title: "Tu inventario",
      desc: "Lo que hay en el colmado, a qué precio y cuándo reponer.",
    },
    clientes: {
      title: "Tus clientes",
      desc: "La gente del barrio, su límite de fiao y lo que deben.",
    },
    fiao: {
      title: "Fiao y abonos",
      desc: "Registra abonos parciales o salda una deuda. Los recordatorios se envían manualmente desde Clientes.",
    },
    historial: {
      title: "Historial de ventas",
      desc: "Cada venta registrada, con su recibo listo para imprimir.",
    },
    reportes: {
      title: "Así va tu negocio",
      desc: "Ventas, total vendido y fiao pendiente del período que elijas.",
    },
    fiscal: {
      title: "Facturación electrónica",
      desc: "Prepara tu colmado para emitir comprobantes fiscales electrónicos (e-CF) ante la DGII.",
    },
    equipo: {
      title: "Tu equipo",
      desc: "Quién trabaja contigo y qué puede hacer en SysCol.",
    },
    ayuda: {
      title: "Ayuda",
      desc: "Cómo hacer cada cosa en SysCol, paso a paso.",
    },
  };

  nav = computed(() => {
    const items = [
      { id: "ventas", label: "Punto de venta", short: "Vender" },
      { id: "caja", label: "Caja", short: "Caja" },
      { id: "inventario", label: "Inventario", short: "Inventario" },
      { id: "clientes", label: "Clientes", short: "Clientes" },
      { id: "fiao", label: "Fiao y abonos", short: "Fiao" },
      { id: "historial", label: "Historial de ventas", short: "Historial" },
    ];
    if (this.isManager())
      items.push(
        { id: "compras", label: "Compras", short: "Compras" },
        { id: "reportes", label: "Reportes", short: "Reportes" },
        { id: "fiscal", label: "Facturación", short: "e-CF" },
      );
    if (this.user()?.["rol"] === "dueno")
      items.push({ id: "equipo", label: "Mi equipo", short: "Equipo" });
    return items;
  });

  cartUnits = computed(() =>
    this.cart().reduce((sum, x) => sum + x.cantidad, 0),
  );

  readonly methods: Record<string, string> = {
    efectivo: "Efectivo",
    tarjeta: "Tarjeta",
    transferencia: "Transferencia",
    fiao: "Fiao",
  };
  readonly roles: Record<string, string> = {
    dueno: "Dueño",
    admin: "Administrador",
    cajero: "Cajero",
  };

  categoryName(id: number) {
    return this.categories().find((c) => c["id"] === id)?.["nombre"] || "";
  }
  initial(text: string) {
    return (text || "?").trim().charAt(0).toUpperCase();
  }
  /** Tono estable por categoría para reconocer los productos de un vistazo. */
  tint(id: number) {
    return "tint-" + (Math.abs(Number(id) || 0) % 6);
  }
  percent(part: any, whole: any) {
    const w = Number(whole) || 0;
    if (w <= 0) return 0;
    return Math.min(100, Math.max(0, Math.round((Number(part) / w) * 100)));
  }
  qtyInCart(id: number) {
    return this.cart().find((x) => x.id_producto === id)?.cantidad || 0;
  }

  newProduct(): Row {
    return {
      nombre: "",
      id_categoria: null,
      codigo_barras: null,
      precio_compra: 0,
      precio_venta: 0,
      stock_minimo: 5,
      activo: true,
      tasa_itbis: 18,
    };
  }
  newCustomer(): Row {
    return {
      nombre: "",
      telefono: "+1809",
      limite_credito: 0,
      consentimiento_whatsapp: false,
      rnc: "",
      razon_social: "",
    };
  }
  today() {
    return new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Santo_Domingo",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date());
  }
  uuid(): string {
    // randomUUID solo existe en HTTPS o localhost; en el WiFi del colmado (HTTP) se arma con getRandomValues.
    if (crypto.randomUUID) return crypto.randomUUID();
    const b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 0x0f) | 0x40;
    b[8] = (b[8] & 0x3f) | 0x80;
    const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
    return h.slice(0, 8) + "-" + h.slice(8, 12) + "-" + h.slice(12, 16) + "-" + h.slice(16, 20) + "-" + h.slice(20);
  }
  money(value: any) {
    return new Intl.NumberFormat("es-DO", {
      style: "currency",
      currency: "DOP",
    }).format(Number(value || 0));
  }
  async api(path: string, method = "GET", data?: unknown): Promise<any> {
    const headers: Record<string, string> = {};
    if (this.token) headers["Authorization"] = "Bearer " + this.token;
    if (data !== undefined) headers["Content-Type"] = "application/json";
    const response = await send("/api" + path, {
      method,
      headers,
      body: data === undefined ? undefined : JSON.stringify(data),
    });
    if (response.status === 401 && this.user()) this.logout();
    const body = await response.json();
    if (!response.ok)
      throw new Error(
        typeof body.detail === "string"
          ? body.detail
          : "Revisa los datos del formulario.",
      );
    return body;
  }
  async run(action: () => Promise<void>) {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set("");
    this.notice.set("");
    try {
      await action();
      if (this.guideActive() && !this.guideComplete()) void this.loadGuide();
    } catch (e) {
      this.error.set(
        e instanceof Error
          ? e.message
          : "No se pudo conectar. Intenta otra vez.",
      );
    } finally {
      this.busy.set(false);
    }
  }
  async login() {
    await this.run(async () => {
      if (this.registering)
        await this.api("/auth/register", "POST", this.credentials);
      const body = new URLSearchParams({
        username: this.credentials.email,
        password: this.credentials.password,
      });
      const response = await send("/api/auth/login", { method: "POST", body });
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.detail || "No se pudo iniciar sesión");
      this.token = result.access_token;
      this.user.set(await this.api("/auth/me"));
      this.credentials.password = "";
      this.justRegistered = this.registering;
      this.registering = false;
      await this.load();
      void this.loadStore();
      void this.loadGuide();
      this.startAutoRefresh();
    });
  }
  async resetPassword() {
    await this.run(async () => {
      const result = await this.api("/auth/restablecer", "POST", this.recovery);
      this.credentials.email = this.recovery.email;
      this.recovery = { email: "", codigo: "", password: "" };
      this.recovering = false;
      this.notice.set(result.detail);
    });
  }
  async useDemoAccount() {
    this.registering = false;
    this.credentials.email = DEMO_EMAIL;
    this.credentials.password = DEMO_PASSWORD;
    await this.login();
  }
  restartDemo() {
    if (
      !confirm(
        "¿Borrar todo lo que registraste y volver a los datos de ejemplo?",
      )
    )
      return;
    resetDemo();
    this.logout();
    this.notice.set("La demo volvió a los datos de ejemplo.");
  }
  logout() {
    this.stopAutoRefresh();
    clearTimeout(this.searchTimer);
    this.token = "";
    this.user.set(null);
    this.cart.set([]);
    this.receipt.set(null);
    this.products.set([]);
    this.customers.set([]);
    this.debts.set([]);
    this.sales.set([]);
    this.payments.set([]);
    this.report.set(null);
    this.employees.set([]);
    this.categories.set([]);
    this.product = this.newProduct();
    this.customer = this.newCustomer();
    this.employee = { nombre: "", email: "", password: "", rol: "cajero" };
    this.issuedCode.set(null);
    this.shift.set(null);
    this.shifts.set([]);
    this.shiftReport.set(null);
    this.openAmount = "";
    this.closeForm = { efectivo_contado: "", nota: "" };
    this.customerId = null;
    this.paymentValues = {};
    this.paymentRefs = {};
    this.stockValues = {};
    this.stockReasons = {};
    this.reference = this.uuid();
    this.store.set(null);
    this.fiscal.set(null);
    this.guide.set(null);
    this.justRegistered = false;
    this.helpQuery = "";
    this.fiscalForm = this.fiscalFrom(null);
    this.fiscalDirty = false;
    this.offset = 0;
    this.paymentsOffset = 0;
    this.search = "";
    this.customerSearch = "";
    this.searched.set("");
    this.customerMatches.set(null);
    this.tab.set("ventas");
  }
  async navigate(tab: string) {
    if (this.busy()) return;
    clearTimeout(this.searchTimer);
    this.tab.set(tab);
    this.offset = 0;
    this.paymentsOffset = 0;
    this.search = "";
    this.customerSearch = "";
    this.searched.set("");
    this.customerMatches.set(null);
    this.helpQuery = "";
    await this.run(() => this.load());
  }
  async load() {
    const query = "?offset=" + this.offset + "&limit=" + this.pageSize;
    this.shift.set(await this.api("/caja/actual"));
    switch (this.tab()) {
      case "caja":
        this.shifts.set(await this.api("/caja/turnos?limit=30"));
        break;
      case "compras":
        this.suppliers.set(await this.api("/proveedores"));
        this.purchases.set(await this.api("/compras?limit=30"));
        break;
      case "ventas":
      case "inventario":
        this.products.set(
          await this.api(
            "/productos" + query + "&q=" + encodeURIComponent(this.search),
          ),
        );
        this.searched.set(this.search.trim());
        this.categories.set(await this.api("/categorias?limit=200"));
        if (this.tab() === "ventas")
          this.customers.set(
            await this.api(
              "/clientes?limit=200&q=" +
                encodeURIComponent(this.customerSearch),
            ),
          );
        break;
      case "clientes":
        this.customers.set(
          await this.api(
            "/clientes" +
              query +
              "&q=" +
              encodeURIComponent(this.customerSearch),
          ),
        );
        this.searched.set(this.customerSearch.trim());
        break;
      case "fiao":
        this.debts.set(await this.api("/deudas" + query));
        this.payments.set(
          await this.api(
            "/abonos?offset=" +
              this.paymentsOffset +
              "&limit=" +
              this.pageSize,
          ),
        );
        this.customers.set(await this.api("/clientes?limit=200"));
        break;
      case "historial":
        this.sales.set(await this.api("/ventas" + query));
        break;
      case "reportes":
        this.report.set(
          await this.api("/reportes?desde=" + this.from + "&hasta=" + this.to),
        );
        break;
      case "equipo":
        this.employees.set(await this.api("/auth/usuarios"));
        break;
      case "fiscal": {
        const store = await this.api("/colmado");
        this.store.set(store);
        if (!this.fiscalDirty) this.fiscalForm = this.fiscalFrom(store);
        this.fiscal.set(await this.api("/fiscal/resumen"));
        break;
      }
    }
  }
  async next(delta: number) {
    this.offset = Math.max(0, this.offset + delta * this.pageSize);
    await this.run(() => this.load());
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  async nextPayments(delta: number) {
    this.paymentsOffset = Math.max(
      0,
      this.paymentsOffset + delta * this.pageSize,
    );
    await this.run(() => this.load());
  }
  /** Una página llena indica que puede haber más registros después. */
  hasMore(rows: Row[]) {
    return rows.length >= this.pageSize;
  }

  // Búsqueda mientras se escribe
  private searchTimer?: ReturnType<typeof setTimeout>;
  searchSoon(action: "lista" | "clientesVenta" = "lista") {
    clearTimeout(this.searchTimer);
    this.searchTimer = setTimeout(() => {
      if (this.busy()) return this.searchSoon(action);
      if (action === "clientesVenta") void this.findCustomers();
      else void this.searchNow();
    }, 300);
  }
  async searchNow() {
    clearTimeout(this.searchTimer);
    this.offset = 0;
    await this.run(() => this.load());
  }
  clearSearch(field: "search" | "customerSearch") {
    this[field] = "";
    if (field === "customerSearch" && this.tab() === "ventas")
      void this.findCustomers();
    else void this.searchNow();
  }

  // Actualización automática: otros dispositivos (cajero, dueño) ven lo mismo.
  private refreshTimer?: ReturnType<typeof setInterval>;
  private refreshing = false;
  private onVisible = () => {
    if (document.visibilityState === "visible") void this.refresh();
  };
  startAutoRefresh() {
    this.stopAutoRefresh();
    this.refreshTimer = setInterval(() => void this.refresh(), 20000);
    document.addEventListener("visibilitychange", this.onVisible);
    window.addEventListener("focus", this.onVisible);
  }
  stopAutoRefresh() {
    clearInterval(this.refreshTimer);
    document.removeEventListener("visibilitychange", this.onVisible);
    window.removeEventListener("focus", this.onVisible);
  }
  /** Recarga en silencio la sección actual, sin interrumpir lo que se hace. */
  async refresh() {
    if (
      !this.user() ||
      this.busy() ||
      this.refreshing ||
      this.receipt() ||
      document.visibilityState !== "visible"
    )
      return;
    this.refreshing = true;
    try {
      await this.load();
    } catch {
      // Silencioso: el próximo intento o la próxima acción mostrará el error.
    } finally {
      this.refreshing = false;
    }
  }
  ngOnDestroy() {
    this.stopAutoRefresh();
    clearTimeout(this.searchTimer);
  }
  /** Lleva el formulario a la vista para editar. */
  editProduct(p: Row) {
    this.product = { ...p };
    this.focusForm("product-form");
  }
  editCustomer(c: Row) {
    this.customer = { ...c };
    this.focusForm("customer-form");
  }
  private focusForm(id: string) {
    this.focusTarget("#" + id);
  }
  /** Lleva a un formulario o campo y pone el cursor en su primer campo. */
  private focusTarget(selector: string, attempt = 0) {
    setTimeout(() => {
      const el = document.querySelector<HTMLElement>(selector);
      if (!el && attempt < 10) return this.focusTarget(selector, attempt + 1);
      el?.scrollIntoView({ behavior: "smooth", block: "start" });
      const field =
        el instanceof HTMLInputElement
          ? el
          : el?.querySelector<HTMLInputElement>("input, select");
      field?.focus({ preventScroll: true });
      el?.classList.add("spotlight");
      setTimeout(() => el?.classList.remove("spotlight"), 1800);
    }, 120);
  }
  add(p: Row) {
    if (!p["activo"] || p["stock"] < 1) return;
    const existing = this.cart().find((x) => x.id_producto === p["id"]);
    if (existing && existing.cantidad >= p["stock"]) {
      this.error.set("No hay más existencias disponibles.");
      return;
    }
    this.cart.update((rows) =>
      existing
        ? rows.map((x) =>
            x.id_producto === p["id"] ? { ...x, cantidad: x.cantidad + 1 } : x,
          )
        : [
            ...rows,
            {
              id_producto: p["id"],
              nombre: p["nombre"],
              cantidad: 1,
              precio: Number(p["precio_venta"]),
            },
          ],
    );
  }
  remove(id: number) {
    this.cart.update((rows) => rows.filter((x) => x.id_producto !== id));
  }
  async checkout() {
    await this.run(async () => {
      if (!this.cart().length) throw new Error("Agrega productos a la venta.");
      if (this.method === "fiao" && !this.customerId)
        throw new Error("Selecciona el cliente del fiao.");
      const sale = await this.api("/ventas", "POST", {
        referencia: this.reference,
        id_cliente: this.customerId,
        metodo_pago: this.method,
        detalles: this.cart().map((x) => ({
          id_producto: x.id_producto,
          cantidad: x.cantidad,
        })),
      });
      this.receipt.set(sale);
      this.cart.set([]);
      this.reference = this.uuid();
      this.notice.set("Venta registrada correctamente.");
      await this.load();
    });
  }
  async saveProduct() {
    await this.run(async () => {
      const { id, stock, colmado_id, ...data } = this.product;
      await this.api(
        "/productos" + (id ? "/" + id : ""),
        id ? "PUT" : "POST",
        data,
      );
      this.product = this.newProduct();
      await this.load();
      this.notice.set("Producto guardado.");
    });
  }
  async saveCategory() {
    await this.run(async () => {
      const nombre = this.category.trim();
      await this.api("/categorias", "POST", { nombre });
      this.category = "";
      await this.load();
      this.notice.set("Categoría «" + nombre + "» agregada.");
    });
  }
  async adjust(p: Row) {
    await this.run(async () => {
      await this.api("/productos/" + p["id"] + "/stock", "POST", {
        cantidad: Number(this.stockValues[p["id"]]),
        motivo: this.stockReasons[p["id"]] || "",
      });
      delete this.stockValues[p["id"]];
      delete this.stockReasons[p["id"]];
      await this.load();
      this.notice.set("Ajuste registrado.");
    });
  }
  /** Ganancia estimada por unidad: precio final de venta menos el costo de la última compra. */
  gain(p: Row) {
    return (Math.round(+p["precio_venta"] * 100) - Math.round(+p["precio_compra"] * 100)) / 100;
  }
  gainPct(p: Row) {
    return +p["precio_venta"] > 0 ? Math.round((this.gain(p) / +p["precio_venta"]) * 100) : 0;
  }
  async findBuy() {
    await this.run(async () =>
      this.buyResults.set(
        await this.api("/productos?limit=20&q=" + encodeURIComponent(this.buySearch)),
      ),
    );
  }
  addBuy(p: Row) {
    if (this.buyLines().some((x) => x["id_producto"] === p["id"])) return;
    this.buyLines.update((lines) => [
      ...lines,
      {
        id_producto: p["id"],
        nombre: p["nombre"],
        precio_venta: p["precio_venta"],
        precio_compra: p["precio_compra"],
        cantidad: 1,
        costo_unitario: p["precio_compra"],
      },
    ]);
  }
  removeBuy(i: number) {
    this.buyLines.update((lines) => lines.filter((_, j) => j !== i));
  }
  buyTotal() {
    return (
      this.buyLines().reduce(
        (t, x) => t + Math.round(+x["costo_unitario"] * 100) * (+x["cantidad"] || 0),
        0,
      ) / 100
    );
  }
  /** Ganancia que quedaría con el costo nuevo, sin cambiar el precio de venta. */
  lineGain(x: Row) {
    return this.gain({ precio_venta: x["precio_venta"], precio_compra: x["costo_unitario"] || 0 });
  }
  async savePurchase() {
    await this.run(async () => {
      this.buyRef ||= this.uuid();
      const compra = await this.api("/compras", "POST", {
        referencia: this.buyRef,
        id_proveedor: this.buySupplier,
        factura: this.buyInvoice.trim() || null,
        nota: this.buyNote.trim() || null,
        detalles: this.buyLines().map((x) => ({
          id_producto: x["id_producto"],
          cantidad: Number(x["cantidad"]),
          costo_unitario: x["costo_unitario"],
        })),
      });
      this.buyRef = "";
      this.buyLines.set([]);
      this.buyResults.set([]);
      this.buySearch = this.buyInvoice = this.buyNote = "";
      await this.load();
      this.notice.set("Compra #" + compra["id"] + " registrada: " + this.money(compra["total"]) + ".");
    });
  }
  async saveSupplier() {
    await this.run(async () => {
      const { id, ...data } = this.supplier;
      await this.api("/proveedores" + (id ? "/" + id : ""), id ? "PUT" : "POST", {
        nombre: data["nombre"],
        telefono: data["telefono"] || null,
        rnc: data["rnc"] || null,
        activo: data["activo"] ?? true,
      });
      this.supplier = { nombre: "", telefono: "", rnc: "" };
      await this.load();
      this.notice.set("Proveedor guardado.");
    });
  }
  editSupplier(s: Row) {
    this.supplier = { ...s, telefono: s["telefono"] ?? "", rnc: s["rnc"] ?? "" };
  }
  async toggleSupplier(s: Row) {
    await this.run(async () => {
      await this.api("/proveedores/" + s["id"], "PUT", {
        nombre: s["nombre"],
        telefono: s["telefono"],
        rnc: s["rnc"],
        activo: !s["activo"],
      });
      await this.load();
    });
  }
  async saveCustomer() {
    await this.run(async () => {
      const { id, saldo, colmado_id, anonimizado, ...data } = this.customer;
      await this.api(
        "/clientes" + (id ? "/" + id : ""),
        id ? "PUT" : "POST",
        data,
      );
      this.customer = this.newCustomer();
      await this.load();
      this.notice.set("Cliente guardado.");
    });
  }
  /** Borra los datos personales del cliente; sus ventas y abonos se quedan. */
  async anonymizeCustomer(c: Row) {
    if (
      !confirm(
        "¿Anonimizar a " +
          c["nombre"] +
          "? Se borran su nombre, teléfono, RNC o cédula y el permiso de WhatsApp. Sus ventas y abonos se quedan. No se puede deshacer.",
      )
    )
      return;
    await this.run(async () => {
      await this.api("/clientes/" + c["id"] + "/anonimizar", "POST");
      if (this.customer["id"] === c["id"]) this.customer = this.newCustomer();
      await this.load();
      this.notice.set("Cliente anonimizado.");
    });
  }
  customerName(id: number) {
    return (
      this.customers().find((x) => x["id"] === id)?.["nombre"] ||
      "Cliente #" + id
    );
  }
  refundQty: Record<number, number> = {};
  refundReason = "";
  refundDamaged = false;
  refundRef = this.uuid();
  returned(r: Row, d: Row): number {
    return (r["devoluciones"] || [])
      .filter((x: Row) => x["tipo"] !== "reemplazo") // el cliente conserva esas unidades
      .flatMap((x: Row) => x["detalles"])
      .filter((x: Row) => x["id_detalle"] === d["id"])
      .reduce((sum: number, x: Row) => sum + x["cantidad"], 0);
  }
  netTotal(r: Row) {
    return (r["devoluciones"] || []).reduce(
      (sum: number, x: Row) => sum - Number(x["total"]),
      Number(r["total"]),
    );
  }
  returnItems(r: Row): Row[] {
    return r["detalles"]
      .map((d: Row) => ({
        id_producto: d["id_producto"],
        cantidad: Number(this.refundQty[d["id_producto"]]) || 0,
        precio: Number(d["precio_venta"]),
      }))
      .filter((x: Row) => x["cantidad"] > 0);
  }
  // Cambio de producto: lo devuelto se anota arriba (refundQty) y aquí lo que se lleva.
  swapOpen = signal(false);
  swapProducts = signal<Row[]>([]);
  swapItems: Row[] = [];
  swapPick: number | null = null;
  swapQty = 1;
  swapMethod = "efectivo";
  readonly refundLabels: Record<string, string> = {
    anulacion: "Anulación",
    devolucion: "Devolución",
    cambio: "Cambio",
    reemplazo: "Reemplazo por defecto",
  };
  get methodKeys() {
    return Object.keys(this.methods);
  }
  async openSwap() {
    await this.run(async () => {
      const all: Row[] = await this.api("/productos?limit=200");
      this.swapProducts.set(all.filter((p) => p["activo"] && p["stock"] > 0));
      this.swapOpen.set(true);
    });
  }
  closeSwap() {
    this.swapOpen.set(false);
    this.swapItems = [];
    this.swapPick = null;
    this.swapQty = 1;
  }
  addSwap() {
    const p = this.swapProducts().find((x) => x["id"] === this.swapPick);
    const cantidad = Math.floor(Number(this.swapQty));
    if (!p || !(cantidad > 0)) return;
    const found = this.swapItems.find((x) => x["id_producto"] === p["id"]);
    if (found) found["cantidad"] += cantidad;
    else
      this.swapItems.push({
        id_producto: p["id"],
        nombre: p["nombre"],
        cantidad,
        precio: Number(p["precio_venta"]),
      });
    this.swapPick = null;
    this.swapQty = 1;
  }
  swapHint(r: Row) {
    const back = this.returnItems(r).reduce((s, x) => s + x["precio"] * x["cantidad"], 0);
    const take = this.swapItems.reduce((s, x) => s + x["precio"] * x["cantidad"], 0);
    if (!back || !take) return "Indica arriba lo que devuelve y aquí lo que se lleva.";
    if (this.swapMethod === "fiao") return "La venta nueva va a la cuenta del cliente.";
    const diff = take - back;
    if (diff > 0) return "El cliente paga " + this.money(diff) + ".";
    if (diff < 0) return "Devuélvele " + this.money(-diff) + ".";
    return "Sin diferencia de precio.";
  }
  async exchange(r: Row) {
    const devolver = this.returnItems(r);
    if (this.refundReason.trim().length < 3) {
      this.error.set("Escribe el motivo (mínimo 3 letras).");
      return;
    }
    if (!devolver.length) {
      this.error.set("Indica arriba cuántas unidades devuelve el cliente.");
      return;
    }
    if (!this.swapItems.length) {
      this.error.set("Agrega lo que el cliente se lleva.");
      return;
    }
    await this.run(async () => {
      const result = await this.api("/ventas/" + r["id"] + "/cambio", "POST", {
        referencia: this.refundRef,
        motivo: this.refundReason,
        devolver: devolver.map((x) => ({ id_producto: x["id_producto"], cantidad: x["cantidad"] })),
        llevar: this.swapItems.map((x) => ({ id_producto: x["id_producto"], cantidad: x["cantidad"] })),
        metodo_pago: this.swapMethod,
        danado: this.refundDamaged,
      });
      this.refundRef = this.uuid();
      this.refundQty = {};
      this.refundReason = "";
      this.refundDamaged = false;
      this.closeSwap();
      this.receipt.set(result.venta);
      await this.load();
      this.notice.set(
        "Cambio registrado: venta #" +
          result.venta.id +
          "." +
          (Number(result.cobrar) > 0
            ? " Cobra " + this.money(result.cobrar) + "."
            : Number(result.devolver) > 0
              ? " Devuelve " + this.money(result.devolver) + "."
              : ""),
      );
    });
  }
  async refund(r: Row, mode: "devolucion" | "reemplazo" | "anular") {
    const anular = mode === "anular";
    const detalles = this.returnItems(r).map((x) => ({
      id_producto: x["id_producto"],
      cantidad: x["cantidad"],
    }));
    if (this.refundReason.trim().length < 3) {
      this.error.set("Escribe el motivo (mínimo 3 letras).");
      return;
    }
    if (!anular && !detalles.length) {
      this.error.set(
        mode === "reemplazo"
          ? "Indica cuántas unidades dañadas reemplazas."
          : "Indica cuántas unidades se devuelven.",
      );
      return;
    }
    if (
      anular &&
      !confirm("¿Anular la venta #" + r["id"] + "? Todo lo pendiente vuelve al inventario.")
    )
      return;
    await this.run(async () => {
      const path = { anular: "/anular", reemplazo: "/reemplazo", devolucion: "/devoluciones" }[mode];
      const result = await this.api(
        "/ventas/" + r["id"] + path,
        "POST",
        anular
          ? { referencia: this.refundRef, motivo: this.refundReason }
          : mode === "reemplazo"
            ? { referencia: this.refundRef, motivo: this.refundReason, detalles }
            : { referencia: this.refundRef, motivo: this.refundReason, detalles, danado: this.refundDamaged },
      );
      this.refundRef = this.uuid();
      this.refundQty = {};
      this.refundReason = "";
      this.refundDamaged = false;
      this.receipt.set(await this.api("/ventas/" + r["id"]));
      await this.load();
      this.notice.set(
        {
          anular: "Venta anulada.",
          reemplazo: "Reemplazo registrado: entrega la unidad nueva. La venta no cambia.",
          devolucion: "Devolución registrada.",
        }[mode] +
          (Number(result.reembolso) > 0
            ? " Entrega al cliente " + this.money(result.reembolso) + "."
            : ""),
      );
    });
  }
  async pay(d: Row) {
    await this.run(async () => {
      const id = d["id"];
      this.paymentRefs[id] ||= this.uuid();
      await this.api("/deudas/" + id + "/abonos", "POST", {
        referencia: this.paymentRefs[id],
        monto: this.paymentValues[id],
        metodo_pago: this.paymentMethods[id] || "efectivo",
      });
      delete this.paymentRefs[id];
      delete this.paymentMethods[id];
      delete this.paymentValues[id];
      await this.load();
      this.notice.set("Abono registrado.");
    });
  }
  async whatsapp(c: Row) {
    await this.run(async () => {
      const result = await this.api("/whatsapp/" + c["id"]);
      this.notice.set(result.mensaje);
      window.open(result.url, "_blank", "noopener,noreferrer");
    });
  }
  async saveEmployee() {
    await this.run(async () => {
      await this.api("/auth/usuarios", "POST", this.employee);
      this.employee = { nombre: "", email: "", password: "", rol: "cajero" };
      await this.load();
      this.notice.set("Empleado creado.");
    });
  }
  async openCash() {
    await this.run(async () => {
      this.shift.set(
        await this.api("/caja/abrir", "POST", {
          monto_inicial: this.openAmount || 0,
        }),
      );
      this.openAmount = "";
      this.notice.set("Caja abierta. Ya puedes cobrar.");
    });
  }
  async saveCashMove() {
    await this.run(async () => {
      this.cashMoveRef ||= this.uuid();
      await this.api("/caja/movimientos", "POST", {
        ...this.cashMove,
        referencia: this.cashMoveRef,
      });
      this.cashMoveRef = "";
      this.cashMove = { tipo: "salida", monto: "", motivo: "" };
      await this.load();
      this.notice.set("Movimiento registrado.");
    });
  }
  canClose(s: Row) {
    return s["usuario_id"] === this.user()?.["id"] || this.isManager();
  }
  async closeCash() {
    const s = this.shift();
    if (!s || !confirm("¿Cerrar la caja? Un turno cerrado no se puede modificar."))
      return;
    await this.run(async () => {
      const report = await this.api(
        "/caja/turnos/" + s["id"] + "/cerrar",
        "POST",
        {
          efectivo_contado: this.closeForm.efectivo_contado,
          nota: this.closeForm.nota.trim() || null,
        },
      );
      this.closeForm = { efectivo_contado: "", nota: "" };
      await this.load();
      this.shiftReport.set(report);
    });
  }
  async showShift(id: number) {
    await this.run(async () =>
      this.shiftReport.set(await this.api("/caja/turnos/" + id)),
    );
  }
  diffLabel(value: any) {
    const v = Math.round(Number(value || 0) * 100) / 100;
    if (v < 0) return "Faltan " + this.money(-v);
    if (v > 0) return "Sobran " + this.money(v);
    return "Cuadra exacto";
  }
  async resetCode(e: Row) {
    await this.run(async () => {
      const r = await this.api("/auth/usuarios/" + e["id"] + "/codigo", "POST");
      const expira = new Intl.DateTimeFormat("es-DO", {
        timeZone: "America/Santo_Domingo",
        hour: "numeric",
        minute: "2-digit",
      }).format(new Date(r.expira));
      this.issuedCode.set({ nombre: e["nombre"], codigo: r.codigo, expira });
    });
  }
  async toggle(e: Row) {
    await this.run(async () => {
      await this.api(
        "/auth/usuarios/" + e["id"] + "/estado?activo=" + !e["esta_activo"],
        "PATCH",
      );
      await this.load();
      this.notice.set(
        e["nombre"] + (e["esta_activo"] ? " fue desactivado." : " fue activado."),
      );
    });
  }
  print() {
    window.print();
  }

  // ---------- Guía de primeros pasos ----------
  guide = signal<GuideStep[] | null>(null);
  /** Acaba de crear su cuenta: la guía da la bienvenida. */
  justRegistered = false;
  private guideKey() {
    return "syscol-guia-oculta:" + (this.user()?.["email"] || "");
  }
  guideHidden = signal(false);
  guideActive() {
    return this.isManager() && !this.guideHidden();
  }
  guideDone = computed(() => (this.guide() || []).filter((s) => s.done).length);
  guideComplete = computed(() => {
    const steps = this.guide();
    return !!steps && steps.every((s) => s.done);
  });
  nextStep = computed(() => (this.guide() || []).find((s) => !s.done) || null);
  async loadGuide() {
    if (!this.isManager()) return;
    try {
      this.guideHidden.set(localStorage.getItem(this.guideKey()) === "1");
    } catch {
      this.guideHidden.set(false);
    }
    if (this.guideHidden()) return;
    try {
      const owner = this.user()?.["rol"] === "dueno";
      const [store, cats, prods, clients, sales, team] = await Promise.all([
        this.api("/colmado"),
        this.api("/categorias?limit=1"),
        this.api("/productos?limit=200"),
        this.api("/clientes?limit=1"),
        this.api("/ventas?limit=1"),
        owner ? this.api("/auth/usuarios") : Promise.resolve([]),
      ]);
      const steps: GuideStep[] = [
        {
          id: "categoria",
          title: "Crea tus categorías",
          desc: "Agrupa lo que vendes: víveres, bebidas, limpieza…",
          done: cats.length > 0,
          tab: "inventario",
          target: "#category-form",
          action: "Crear categoría",
        },
        {
          id: "producto",
          title: "Agrega tus productos",
          desc: "Nombre, precio final, código de barras y su ITBIS.",
          done: prods.length > 0,
          tab: "inventario",
          target: "#product-form",
          action: "Agregar producto",
        },
        {
          id: "stock",
          title: "Registra cuántas unidades tienes",
          desc: "Usa «Ajuste de unidades» con el motivo «Compra inicial».",
          done: prods.some((p: Row) => p["stock"] > 0),
          tab: "inventario",
          target: ".adjust input",
          action: "Registrar unidades",
        },
        {
          id: "cliente",
          title: "Anota a tus clientes de fiao",
          desc: "Con su teléfono y el límite de crédito que les das.",
          done: clients.length > 0,
          tab: "clientes",
          target: "#customer-form",
          action: "Agregar cliente",
        },
        {
          id: "venta",
          title: "Haz tu primera venta",
          desc: "Busca un producto, agrégalo a la cuenta y cobra.",
          done: sales.length > 0,
          tab: "ventas",
          target: "[name=search]",
          action: "Vender",
        },
      ];
      if (owner)
        steps.push({
          id: "equipo",
          title: "Agrega a tu cajero",
          desc: "Cada persona entra con su propia cuenta. Es opcional.",
          done: team.length > 1,
          tab: "equipo",
          target: "#employee-form",
          action: "Agregar empleado",
        });
      steps.push({
        id: "fiscal",
        title: "Completa los datos fiscales",
        desc: "RNC y razón social para tus recibos y la facturación electrónica.",
        done: !!(store["rnc"] || store["razon_social"]),
        tab: "fiscal",
        target: "#fiscal-form",
        action: "Completar datos",
      });
      this.guide.set(steps);
    } catch {
      // La guía es una ayuda: si falla, la app sigue igual.
    }
  }
  async goToStep(step: { tab: string; target: string }) {
    if (this.tab() !== step.tab) await this.navigate(step.tab);
    this.focusTarget(step.target);
  }
  hideGuide() {
    try {
      localStorage.setItem(this.guideKey(), "1");
    } catch {
      /* sin almacenamiento */
    }
    this.guideHidden.set(true);
    this.justRegistered = false;
    this.notice.set("Guía oculta. Puedes volver a verla desde Ayuda.");
  }
  async showGuide() {
    try {
      localStorage.removeItem(this.guideKey());
    } catch {
      /* sin almacenamiento */
    }
    this.guideHidden.set(false);
    await this.navigate("ventas");
    await this.loadGuide();
    this.focusTarget("#guide");
  }

  // ---------- Ayuda ----------
  helpQuery = "";
  readonly helpTopics: HelpTopic[] = HELP;
  helpVisible() {
    const q = fold(this.helpQuery);
    const manager = this.isManager();
    const owner = this.user()?.["rol"] === "dueno";
    return this.helpTopics
      .map((t) => ({
        ...t,
        items: t.items.filter(
          (i) =>
            (!i.role ||
              (i.role === "manager" && manager) ||
              (i.role === "owner" && owner)) &&
            (!q || fold(t.title + " " + i.q + " " + i.steps.join(" ")).includes(q)),
        ),
      }))
      .filter((t) => t.items.length);
  }
  helpCount() {
    return this.helpVisible().reduce((n, t) => n + t.items.length, 0);
  }

  // ---------- Facturación electrónica ----------
  /** Datos del colmado (nombre y datos fiscales) para recibos y e-CF. */
  store = signal<Row | null>(null);
  fiscal = signal<Row | null>(null);
  fiscalForm: Row = this.fiscalFrom(null);
  /** Evita que la recarga automática pise lo que se está escribiendo. */
  fiscalDirty = false;
  exportFrom = this.monthStart();
  exportTo = this.today();
  readonly tasas = [
    { value: 18, label: "18 % (tasa general)" },
    { value: 16, label: "16 % (tasa reducida)" },
    { value: 0, label: "Exento" },
  ];
  readonly pasosFe = [
    {
      id: "rnc",
      title: "Inscribe el colmado en el RNC",
      desc: "Necesitas estar en el Registro Nacional de Contribuyentes, como persona física o empresa.",
    },
    {
      id: "oficina_virtual",
      title: "Activa la Oficina Virtual (OFV)",
      desc: "Con la clave de la OFV haces las solicitudes a la DGII desde dgii.gov.do.",
    },
    {
      id: "modalidad",
      title: "Elige cómo vas a emitir",
      desc: "Facturador Gratuito de la DGII si emites hasta 150 facturas al mes; si emites más, un proveedor autorizado.",
    },
    {
      id: "solicitud",
      title: "Solicita ser emisor electrónico",
      desc: "Haz la solicitud en la OFV o en una administración local de la DGII.",
    },
    {
      id: "certificado",
      title: "Obtén el certificado digital",
      desc: "Lo exige la DGII para firmar los e-CF; tu proveedor te indica cómo usarlo.",
    },
    {
      id: "pruebas",
      title: "Completa la certificación y empieza a emitir",
      desc: "Pasa las pruebas que pide la DGII y entrega e-CF en cada venta.",
    },
  ];
  fiscalFrom(store: Row | null): Row {
    return {
      rnc: store?.["rnc"] || "",
      razon_social: store?.["razon_social"] || "",
      direccion: store?.["direccion"] || "",
      pasos_fe: [...(store?.["pasos_fe"] || [])],
    };
  }
  monthStart() {
    return this.today().slice(0, 8) + "01";
  }
  stepDone(id: string) {
    return (this.fiscalForm["pasos_fe"] as string[]).includes(id);
  }
  toggleStep(id: string, done: boolean) {
    const steps = (this.fiscalForm["pasos_fe"] as string[]).filter(
      (x) => x !== id,
    );
    this.fiscalForm["pasos_fe"] = done ? [...steps, id] : steps;
    void this.saveFiscal(true);
  }
  stepsDone() {
    return this.pasosFe.filter((p) => this.stepDone(p.id)).length;
  }
  async saveFiscal(quiet = false) {
    await this.run(async () => {
      const store = await this.api("/colmado", "PUT", this.fiscalForm);
      this.store.set(store);
      this.fiscalForm = this.fiscalFrom(store);
      this.fiscalDirty = false;
      if (!quiet) this.notice.set("Datos fiscales guardados.");
    });
  }
  async loadStore() {
    try {
      this.store.set(await this.api("/colmado"));
    } catch {
      // El recibo funciona sin datos fiscales.
    }
  }
  /** Línea del recibo: base e ITBIS incluidos en el total. */
  receiptTax(r: Row) {
    const itbis = Number(r["impuesto"] || 0);
    return { itbis, base: Number(r["total"] || 0) - itbis };
  }
  taxLabel(rate: any) {
    return rate === null || rate === undefined
      ? "Sin registrar"
      : Number(rate) === 0
        ? "Exento"
        : rate + " %";
  }
  async exportSales() {
    await this.run(async () => {
      const response = await send(
        "/api/ventas/exportar?desde=" + this.exportFrom + "&hasta=" + this.exportTo,
        { headers: { Authorization: "Bearer " + this.token } },
      );
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(
          typeof body.detail === "string"
            ? body.detail
            : "No se pudo exportar. Revisa las fechas.",
        );
      }
      const blob = await response.blob();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download =
        "syscol-ventas-" + this.exportFrom + "-" + this.exportTo + ".csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      this.notice.set("Ventas exportadas en CSV.");
    });
  }
}

interface GuideStep {
  id: string;
  title: string;
  desc: string;
  done: boolean;
  tab: string;
  target: string;
  action: string;
}

interface HelpItem {
  q: string;
  steps: string[];
  note?: string;
  /** Quién puede hacerlo: todos, administradores o solo el dueño. */
  role?: "manager" | "owner";
  go?: { label: string; tab: string; target: string };
}
interface HelpTopic {
  id: string;
  title: string;
  icon: string;
  items: HelpItem[];
}

function fold(text: string) {
  return (text || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();
}

const HELP: HelpTopic[] = [
  {
    id: "vender",
    title: "Vender",
    icon: "ventas",
    items: [
      {
        q: "¿Cómo hago una venta?",
        steps: [
          "En Punto de venta, busca el producto por nombre o código de barras.",
          "Toca «Agregar» una vez por cada unidad. La cuenta se arma a la derecha (abajo en el celular).",
          "Elige el método de pago: efectivo, tarjeta, transferencia o fiao.",
          "Toca «Registrar venta». Se abre el recibo para imprimirlo si el cliente lo pide.",
        ],
        go: { label: "Ir a vender", tab: "ventas", target: "[name=search]" },
      },
      {
        q: "¿Cómo vendo fiado?",
        steps: [
          "Agrega los productos a la cuenta.",
          "En «Buscar cliente» escribe su nombre o teléfono; si hay uno solo, queda seleccionado.",
          "Elige «Fiao» como método de pago y registra la venta.",
        ],
        note: "Si la venta pasa el límite de crédito del cliente, SysCol no la deja registrar.",
        go: { label: "Ir a vender", tab: "ventas", target: "[name=search]" },
      },
      {
        q: "No puedo agregar un producto a la cuenta",
        steps: [
          "Si dice «0 disponibles», registra unidades en Inventario con «Ajuste de unidades».",
          "Si dice «Inactivo», edítalo en Inventario y marca «Producto activo».",
        ],
        role: "manager",
        go: { label: "Ir a Inventario", tab: "inventario", target: "[name=search]" },
      },
      {
        q: "¿Dónde veo una venta anterior o reimprimo un recibo?",
        steps: ["En Historial de ventas, toca «Ver recibo» y luego «Imprimir»."],
        note: "El recibo de SysCol es un comprobante interno, no una factura fiscal.",
        go: { label: "Ir al historial", tab: "historial", target: "table" },
      },
    ],
  },
  {
    id: "inventario",
    title: "Inventario",
    icon: "inventario",
    items: [
      {
        q: "¿Cómo agrego un producto?",
        steps: [
          "Si no tienes categorías, crea una en «Nueva categoría».",
          "En «Agregar producto» escribe nombre, categoría, costo y precio final de venta.",
          "Elige el ITBIS incluido en el precio: 18 %, 16 % o exento.",
          "Guarda. El producto empieza con 0 unidades: regístralas con un ajuste.",
        ],
        role: "manager",
        go: { label: "Agregar producto", tab: "inventario", target: "#product-form" },
      },
      {
        q: "¿Cómo registro una compra a un proveedor?",
        steps: [
          "Ve a «Compras». Si es la primera vez, agrega el proveedor abajo.",
          "Elige el proveedor, busca cada producto y toca «Agregar a la compra».",
          "Escribe la cantidad y el costo por unidad de la factura. Verás la ganancia que te queda con el precio actual.",
          "Toca «Registrar compra». Se suman las unidades y ese costo queda como el del producto.",
          "El precio de venta no cambia solo: si la ganancia quedó baja, edítalo en Inventario.",
        ],
        role: "manager",
        go: { label: "Ir a Compras", tab: "compras", target: "[name=buyproveedor]" },
      },
      {
        q: "¿Cómo registro una merma o corrijo las unidades?",
        steps: [
          "Busca el producto en Inventario.",
          "En «Ajuste de unidades» escribe cuántas entran (por ejemplo 2) o salen con signo menos (por ejemplo -2).",
          "Escribe el motivo, como «Se dañó» o «Conteo», y toca «Registrar ajuste».",
        ],
        role: "manager",
        go: { label: "Ir a Inventario", tab: "inventario", target: ".adjust input" },
      },
      {
        q: "¿Cómo activo el aviso de poco inventario?",
        steps: [
          "Edita el producto y pon en «Alerta de stock» el mínimo que quieres tener.",
          "Cuando quede esa cantidad o menos, el producto se marca en ámbar con un aviso.",
        ],
        role: "manager",
        go: { label: "Ir a Inventario", tab: "inventario", target: "#product-form" },
      },
      {
        q: "¿Cómo dejo de vender un producto sin borrarlo?",
        steps: [
          "Edita el producto y desmarca «Producto activo».",
          "Su historial de ventas se conserva y ya no se puede agregar a la cuenta.",
        ],
        role: "manager",
        go: { label: "Ir a Inventario", tab: "inventario", target: "#product-form" },
      },
    ],
  },
  {
    id: "fiao",
    title: "Clientes y fiao",
    icon: "fiao",
    items: [
      {
        q: "¿Cómo agrego un cliente para fiarle?",
        steps: [
          "En Clientes, escribe su nombre y su teléfono con código de país (+1809…).",
          "Pon el límite de crédito: lo máximo que le fiarías.",
          "Guarda. Ya puedes elegirlo al vender con «Fiao».",
        ],
        go: { label: "Agregar cliente", tab: "clientes", target: "#customer-form" },
      },
      {
        q: "¿Cómo registro un abono?",
        steps: [
          "En Fiao y abonos, busca la deuda del cliente.",
          "Escribe el monto que te pagó y toca «Abonar». Puede ser parcial.",
          "Cuando paga todo, la deuda aparece como «Saldada».",
        ],
        go: { label: "Ir a Fiao", tab: "fiao", target: "table" },
      },
      {
        q: "¿Cómo activo los recordatorios por WhatsApp?",
        steps: [
          "Pídele permiso al cliente para escribirle.",
          "Edita el cliente y marca «Autoriza recordatorios por WhatsApp».",
          "En Clientes, el botón «WhatsApp» se activa cuando el cliente debe. Abre WhatsApp con el mensaje listo para enviar.",
        ],
        note: "Sin la autorización del cliente, el botón queda desactivado.",
        go: { label: "Ir a Clientes", tab: "clientes", target: "table" },
      },
      {
        q: "¿Cómo cambio el límite de crédito?",
        steps: [
          "En Clientes toca «Editar», cambia el límite y guarda.",
          "No puede quedar por debajo de lo que el cliente ya debe.",
        ],
        role: "manager",
        go: { label: "Ir a Clientes", tab: "clientes", target: "table" },
      },
    ],
  },
  {
    id: "equipo",
    title: "Tu equipo",
    icon: "equipo",
    items: [
      {
        q: "¿Cómo le creo una cuenta a mi cajero?",
        steps: [
          "En Mi equipo, escribe su nombre, su correo y una contraseña inicial de 12 caracteres o más.",
          "Elige el rol y toca «Crear empleado».",
          "Entrégale su correo y contraseña: entra desde la misma pantalla de inicio.",
        ],
        role: "owner",
        go: { label: "Agregar empleado", tab: "equipo", target: "#employee-form" },
      },
      {
        q: "¿Qué puede hacer cada rol?",
        steps: [
          "Cajero: vende, fía, registra abonos y agrega clientes.",
          "Administrador: además maneja inventario, reportes y facturación.",
          "Dueño: todo lo anterior y además administra el equipo.",
        ],
      },
      {
        q: "¿Cómo le quito el acceso a alguien?",
        steps: [
          "En Mi equipo toca «Desactivar» junto a su nombre.",
          "Pierde el acceso de inmediato y puedes volver a activarlo luego.",
        ],
        role: "owner",
        go: { label: "Ir a Mi equipo", tab: "equipo", target: ".ledger" },
      },
    ],
  },
  {
    id: "facturacion",
    title: "Facturación electrónica",
    icon: "fiscal",
    items: [
      {
        q: "¿Cómo preparo mi colmado para la facturación electrónica?",
        steps: [
          "En Facturación, completa el RNC, la razón social y la dirección del colmado.",
          "Sigue los pasos de incorporación y márcalos a medida que los completas.",
          "Mira si te alcanza el Facturador Gratuito de la DGII (hasta 150 facturas al mes) o si necesitas un proveedor.",
        ],
        note: "SysCol todavía no emite e-CF; te ayuda a organizar tus datos y tus ventas.",
        role: "manager",
        go: { label: "Ir a Facturación", tab: "fiscal", target: "#fiscal-form" },
      },
      {
        q: "¿Cómo marco un producto exento de ITBIS?",
        steps: [
          "En Inventario toca «Editar producto».",
          "En «ITBIS incluido en el precio» elige «Exento» y guarda.",
        ],
        note: "Los productos nuevos empiezan con 18 %. Muchos alimentos básicos están exentos.",
        role: "manager",
        go: { label: "Ir a Inventario", tab: "inventario", target: "#product-form" },
      },
      {
        q: "Un cliente me pide factura con su RNC",
        steps: [
          "Edita el cliente y escribe su RNC o cédula y su razón social.",
          "Véndele seleccionándolo en la cuenta; su RNC sale en la exportación de ventas.",
        ],
        go: { label: "Ir a Clientes", tab: "clientes", target: "#customer-form" },
      },
      {
        q: "¿Cómo le paso mis ventas al contador o al proveedor?",
        steps: [
          "En Facturación (o en Reportes), elige las fechas.",
          "Toca «Descargar CSV». El archivo abre en Excel o Google Sheets.",
        ],
        role: "manager",
        go: { label: "Ir a Facturación", tab: "fiscal", target: "#fiscal-form" },
      },
    ],
  },
  {
    id: "cuenta",
    title: "Tu cuenta",
    icon: "clientes",
    items: [
      {
        q: "¿Por qué tengo que entrar otra vez al recargar la página?",
        steps: [
          "Por seguridad, la sesión no se guarda en el navegador.",
          "Al recargar o cerrar la pestaña, vuelve a entrar con tu correo y contraseña.",
        ],
      },
      {
        q: "¿Mis datos los ven otros colmados?",
        steps: ["No. Cada colmado tiene sus datos separados y solo los ven las personas de tu equipo."],
      },
    ],
  },
];
