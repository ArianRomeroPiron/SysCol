const { chromium } = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL || undefined,
  });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1000 },
  });
  require("node:fs").mkdirSync("outputs", { recursive: true });
  page.on('response', async response => {
    if(response.status() >= 400) console.error('HTTP failure', response.url(), response.request().postData(), await response.text());
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(process.env.BASE_URL || "http://127.0.0.1:4200");
  await page.screenshot({ path: "outputs/syscol-login.png", fullPage: true });
  // La hoja de estilos debe cargar (la política de seguridad bloquea scripts dentro del HTML).
  assert.match(
    await page.evaluate(() => getComputedStyle(document.body).fontFamily),
    /Figtree/,
    "Styles did not load",
  );
  await page.getByRole("button", { name: "Crear una cuenta de dueño" }).click();
  await page.locator("[name=nombre]").fill("Dueño de prueba");
  await page.locator("[name=colmado]").fill("Colmado La Esquina");
  await page.locator("[name=email]").fill("qa" + Date.now() + "@example.com");
  await page.locator("[name=password]").fill("correct-horse-123");
  await page.getByRole("button", { name: "Crear mi colmado" }).click();
  await page.getByRole("heading", { name: "Una nueva venta" }).waitFor();
  await page
    .getByRole("button", { name: "Inventario", exact: true })
    .click();
  await page.getByLabel("Nombre de categoría").fill("Alimentos");
  await page
    .getByRole("button", { name: "Agregar categoría", exact: true })
    .click();
  await page
    .getByLabel("Categoría", { exact: true })
    .selectOption({ label: "Alimentos" });
  await page.locator("[name=nombre]").fill("Arroz premium");
  await page.locator("[name=compra]").fill("20.10");
  await page.locator("[name=precio]").fill("35.50");
  await page
    .getByRole("button", { name: "Guardar producto", exact: true })
    .click();
  await page
    .getByRole("heading", { name: "Arroz premium", exact: true })
    .waitFor();
  await page.getByLabel("Cantidad de ajuste").fill("10");
  await page.getByLabel("Motivo", { exact: true }).fill("Compra inicial");
  await page
    .getByRole("button", { name: "Registrar ajuste", exact: true })
    .click();
  await page.getByText("10 disponibles", { exact: false }).waitFor();
  // Compra a un proveedor: suma 5 unidades, el costo pasa a 22.00 y el precio sigue en 35.50.
  await page.getByRole("button", { name: "Compras", exact: true }).click();
  await page.locator("[name=provnombre]").fill("Distribuidora Duarte");
  await page.getByRole("button", { name: "Agregar proveedor", exact: true }).click();
  await page.getByText("Proveedor guardado.").waitFor();
  await page.locator("[name=buyproveedor]").selectOption({ label: "Distribuidora Duarte" });
  await page.locator("[name=buybuscar]").fill("Arroz");
  await page.getByRole("button", { name: "Buscar", exact: true }).click();
  await page.getByRole("button", { name: "Agregar a la compra", exact: true }).click();
  await page.getByLabel("Cantidad de Arroz premium").fill("5");
  await page.getByLabel("Costo de Arroz premium").fill("22");
  await page.getByRole("button", { name: /Registrar compra · RD\$110\.00/ }).click();
  await page.getByText(/Compra #\d+ registrada: RD\$110\.00/).waitFor();
  await page.getByText("Distribuidora Duarte · RD$110.00", { exact: false }).waitFor();
  await page.getByRole("button", { name: "Inventario", exact: true }).click();
  await page.getByText("15 disponibles", { exact: false }).waitFor();
  await page.getByText("Ganas RD$13.50 por unidad (38 %)", { exact: false }).waitFor();
  await page.getByRole("button", { name: "Clientes", exact: true }).click();
  await page.getByRole("heading", { name: "Tus clientes", exact: true }).waitFor();
  await page.locator("[name=nombre]").fill("Ana Pérez");
  await page.locator("[name=telefono]").fill("+18095551234");
  await page.locator("[name=limite]").fill("200");
  await page.locator("[name=consentimiento]").check();
  await page
    .getByRole("button", { name: "Guardar cliente", exact: true })
    .click();
  await page.getByRole("cell", { name: "Ana Pérez", exact: true }).waitFor();
  // Un cliente que pide borrar sus datos: se anonimiza tras confirmar y ya no se ve su nombre.
  await page.locator("[name=nombre]").fill("Luis Gómez");
  await page.locator("[name=telefono]").fill("+18095559876");
  await page
    .getByRole("button", { name: "Guardar cliente", exact: true })
    .click();
  const luis = page.getByRole("row", { name: /Luis Gómez/ });
  await luis.waitFor();
  page.once("dialog", (d) => d.accept());
  await luis.getByRole("button", { name: "Anonimizar", exact: true }).click();
  await page.getByText("Cliente anonimizado.", { exact: true }).waitFor();
  await page.getByRole("cell", { name: /Cliente anonimizado #\d+/ }).waitFor();
  await page.getByRole("row", { name: /Cliente anonimizado #\d+/ }).getByText("Datos borrados").waitFor();
  assert.equal(await page.getByText("Luis Gómez").count(), 0);
  assert.equal(await page.getByText("+18095559876").count(), 0);
  await page
    .getByRole("button", { name: "Punto de venta", exact: true })
    .click();
  // Sin caja abierta no se cobra: se abre con el efectivo inicial.
  await page.getByLabel("Efectivo inicial").fill("1000");
  await page.getByRole("button", { name: "Abrir caja", exact: true }).click();
  await page.getByText("Caja abierta. Ya puedes cobrar.").waitFor();
  await page.getByRole("button", { name: "Agregar", exact: true }).click();
  await page.getByRole("button", { name: "Agregar", exact: true }).click();
  await page
    .getByLabel("Cliente", { exact: true })
    .selectOption({ label: "Ana Pérez" });
  await page.getByLabel("Método de pago").selectOption("fiao");
  await page.screenshot({ path: "outputs/syscol-pos.png", fullPage: true });
  await page
    .getByRole("button", { name: "Registrar venta", exact: false })
    .click();
  await page.getByRole("dialog").waitFor();
  await page.getByRole("button", { name: "Cerrar", exact: true }).click();
  await page
    .getByRole("button", { name: "Fiao y abonos", exact: true })
    .click();
  await page.getByRole("spinbutton", { name: /Abono deuda/ }).fill("21");
  await page.getByRole("button", { name: "Abonar", exact: true }).click();
  await page.getByText("Abono registrado.", { exact: false }).waitFor();
  await page.screenshot({ path: "outputs/syscol-fiao.png", fullPage: true });
  // Caja: salida de efectivo, cierre ciego y reporte. Esperado 1000 + 21 − 50 = 971.
  await page.getByRole("button", { name: "Caja", exact: true }).click();
  await page.getByRole("heading", { name: "Caja abierta" }).waitFor();
  await page.locator("[name=mmonto]").fill("50");
  await page.locator("[name=mmotivo]").fill("Pago del hielo");
  await page.getByRole("button", { name: "Registrar", exact: true }).click();
  await page.getByText("Movimiento registrado.").waitFor();
  await page.locator("[name=contado]").fill("970");
  await page.locator("[name=nota]").fill("Faltó RD$1 del cambio");
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Cerrar caja", exact: true }).click();
  const report = page.getByRole("dialog", { name: "Reporte de cierre de caja" });
  await report.getByText("Faltan RD$1.00").waitFor();
  await report.getByText("RD$971.00").waitFor();
  await page.screenshot({ path: "outputs/syscol-caja.png", fullPage: true });
  await report.getByRole("button", { name: "Cerrar", exact: true }).click();
  await page.getByRole("heading", { name: "Abrir caja" }).waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: "outputs/syscol-mobile.png", fullPage: true });
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
    "Horizontal page overflow",
  );
  assert.deepEqual(errors, []);
  console.log(
    "Browser checks passed: registration, category, product, stock, supplier purchase and estimated profit, cash drawer open, customer, credit sale, payment, cash close report, mobile layout.",
  );
  await browser.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
