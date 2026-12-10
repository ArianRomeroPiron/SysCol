// Una prueba automatizada por historia de usuario (HU-01 a HU-12).
// Cada bloque hace lo que haría una persona en el navegador y comprueba el resultado.
// Con VIDEO=1 va más lento, muestra rótulos y graba el video demostrativo.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const BASE_URL = process.env.BASE_URL || "http://127.0.0.1:4200";
const VIDEO = process.env.VIDEO === "1";
const OUT = path.resolve(__dirname, "../../docs/proyecto-final/evidencias");
const PASSWORD = "clave-de-prueba-123";
const stamp = Date.now();
const dueno = `dueno${stamp}@example.com`;
const cajero = `cajero${stamp}@example.com`;

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || undefined,
    slowMo: VIDEO ? 350 : 0,
  });
  const size = { width: 1280, height: 720 };
  const context = await browser.newContext({
    viewport: size,
    recordVideo: VIDEO ? { dir: OUT, size } : undefined,
  });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const results = [];

  const button = (name) => page.getByRole("button", { name, exact: true });
  const field = (name) => page.locator(`[name=${name}]`);
  const see = (text) => page.getByText(text, { exact: false }).first().waitFor();
  const go = async (section) => {
    await button(section).click();
    await page.locator("[aria-current=page]", { hasText: section }).waitFor();
    await page.waitForLoadState("networkidle");
  };

  async function hu(id, title, steps) {
    if (VIDEO) {
      await page.evaluate((text) => {
        let box = document.getElementById("rotulo");
        if (!box) {
          box = Object.assign(document.createElement("div"), { id: "rotulo" });
          box.style.cssText =
            "position:fixed;left:50%;bottom:16px;transform:translateX(-50%);z-index:9999;" +
            "background:#111;color:#fff;padding:10px 20px;border-radius:8px;font:600 18px sans-serif;pointer-events:none";
          document.body.append(box);
        }
        box.textContent = text;
      }, `${id} · ${title}`);
      await page.waitForTimeout(1500);
    }
    const start = Date.now();
    await steps().catch(async (e) => {
      await page.screenshot({ path: path.join(OUT, "fallo.png"), fullPage: true });
      throw e;
    });
    if (VIDEO) await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(OUT, `${id}.png`) });
    results.push({ id, title, ms: Date.now() - start });
    console.log(`PASS ${id} ${title}`);
  }

  async function register() {
    await button("Crear una cuenta de dueño").click();
    await field("nombre").fill("Dueño de prueba");
    await field("colmado").fill("Colmado La Esquina");
    await field("email").fill(dueno);
    await field("password").fill(PASSWORD);
    await button("Crear mi colmado").click();
    await page.getByRole("heading", { name: "Una nueva venta" }).waitFor();
  }

  async function signIn(email, password) {
    await field("email").fill(email);
    await field("password").fill(password);
    await button("Entrar a mi colmado").click();
  }

  async function addToCart(times) {
    await go("Punto de venta");
    for (let i = 0; i < times; i++) await button("Agregar").click();
  }

  const sell = () => page.getByRole("button", { name: "Registrar venta" }).click();

  await page.goto(BASE_URL);

  await hu("HU-01", "Registrar mi colmado", register);

  await hu("HU-02", "Iniciar y cerrar sesión", async () => {
    await button("Cerrar sesión").click();
    await signIn(dueno, "contraseña-incorrecta");
    await see("Credenciales inválidas");
    await signIn(dueno, PASSWORD);
    await page.getByRole("heading", { name: "Una nueva venta" }).waitFor();
  });

  await hu("HU-03", "Crear empleados con rol", async () => {
    await go("Mi equipo");
    await field("nombre").fill("Carlos Cajero");
    await field("email").fill(cajero);
    await field("password").fill(PASSWORD);
    await field("rol").selectOption("cajero");
    await button("Crear empleado").click();
    await see("Empleado creado.");
    await see("Carlos Cajero");
  });

  await hu("HU-04", "Registrar categorías y productos", async () => {
    await go("Inventario");
    await page.getByLabel("Nombre de categoría").fill("Alimentos");
    await button("Agregar categoría").click();
    await page.getByLabel("Categoría", { exact: true }).selectOption({ label: "Alimentos" });
    await field("nombre").fill("Arroz premium");
    await field("compra").fill("20.00");
    await field("precio").fill("35.00");
    await button("Guardar producto").click();
    await page.getByRole("heading", { name: "Arroz premium" }).waitFor();
  });

  await hu("HU-05", "Ajustar existencias con motivo", async () => {
    await page.getByLabel("Cantidad de ajuste").fill("10");
    await page.getByLabel("Motivo", { exact: true }).fill("Compra inicial");
    await button("Registrar ajuste").click();
    await see("10 disponibles");
  });

  await hu("HU-06", "Registrar clientes con límite de crédito", async () => {
    await go("Clientes");
    await field("nombre").fill("Ana Pérez");
    await field("telefono").fill("+18095550100");
    await field("limite").fill("100");
    await button("Guardar cliente").click();
    await page.getByRole("cell", { name: "Ana Pérez", exact: true }).waitFor();
  });

  await hu("HU-07", "Vender en efectivo y ver el recibo", async () => {
    // Sin caja abierta no se cobra.
    await go("Punto de venta");
    await page.getByLabel("Efectivo inicial").fill("500");
    await button("Abrir caja").click();
    await see("Caja abierta. Ya puedes cobrar.");
    await addToCart(1);
    await sell();
    const receipt = page.getByRole("dialog");
    await receipt.getByText("35.00").first().waitFor();
    await page.waitForTimeout(VIDEO ? 1500 : 0);
    await button("Cerrar").click();
    await see("9 disponibles");
  });

  await hu("HU-08", "Vender a fiao respetando el límite", async () => {
    await addToCart(3); // RD$105 supera el límite de RD$100
    await page.getByLabel("Cliente", { exact: true }).selectOption({ label: "Ana Pérez" });
    await page.getByLabel("Método de pago").selectOption("fiao");
    await sell();
    await see("supera el límite de crédito");
    await page.getByRole("button", { name: "Quitar Arroz premium" }).click();
    await addToCart(2); // RD$70 sí cabe
    await sell();
    await page.getByRole("dialog").waitFor();
    await button("Cerrar").click();
    await see("7 disponibles");
  });

  await hu("HU-09", "Registrar un abono parcial", async () => {
    await go("Fiao y abonos");
    await page.getByRole("spinbutton", { name: /Abono deuda/ }).fill("30");
    await button("Abonar").click();
    await see("Abono registrado.");
    await see("40.00");
  });

  await hu("HU-10", "Consultar el historial de ventas", async () => {
    await go("Historial de ventas");
    await page.getByRole("row").nth(2).waitFor(); // encabezado + 2 ventas
    assert.equal(await page.getByRole("row").count(), 3);
  });

  await hu("HU-11", "Ver el reporte del período", async () => {
    await go("Reportes");
    const summary = page.getByRole("region", { name: "Resumen del período" });
    await summary.getByText("105.00").waitFor(); // 35 efectivo + 70 fiao
    await see("Arroz premium");
  });

  await hu("HU-12", "Usar el sistema desde el celular", async () => {
    await go("Punto de venta");
    await page.setViewportSize({ width: 390, height: 720 });
    await page.getByRole("heading", { name: "Arroz premium" }).waitFor();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    assert.equal(overflow, false, "La página se desborda en horizontal");
  });

  assert.deepEqual(errors, [], "Errores de JavaScript en la página");
  const video = page.video();
  await context.close();
  if (video) {
    await video.saveAs(path.join(OUT, "demo-syscol.webm"));
    await video.delete();
  }
  await browser.close();
  fs.writeFileSync(path.join(OUT, "resultados.json"), JSON.stringify(results, null, 1));
  console.log(`${results.length}/12 historias aprobadas.`);
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
