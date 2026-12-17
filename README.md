# SysCol · Sistema para colmados

Gestión de inventario, ventas y fiao para colmados dominicanos, con interfaz adaptable a celular. Backend Python/FastAPI, frontend Angular/TypeScript y PostgreSQL. No se requieren suscripciones para ejecutar el sistema en una computadora propia.

## Funciones implementadas

- Cuentas de dueños y empleados; roles dueño, administrador y cajero. Los usuarios desactivados pierden acceso incluso con un token vigente.
- Separación de datos por colmado en consultas y operaciones.
- Categorías, productos, precios finales, códigos de barras, ajustes auditados de existencias y avisos de bajo inventario. Desactivar un producto conserva su historial.
- Punto de venta con carrito, efectivo, tarjeta, transferencia o fiao. El servidor determina precios, verifica existencias y registra todo en una transacción.
- Proveedores y registro de compras (dueño y administrador): cada compra suma existencias, guarda el costo por unidad como costo del producto (el de la última compra) y queda en el historial de compras y de existencias, con proveedor, factura y quién la registró. El precio de venta nunca cambia solo: Inventario muestra la ganancia estimada por unidad (precio final − costo) y avisa cuando queda en cero o negativa.
- Clientes, límites de crédito, historial de deudas, abonos parciales e idempotencia para reintentos de ventas y abonos.
- **Anonimizar a un cliente** que pida borrar sus datos (solo dueño y administrador, con confirmación, y no se puede deshacer): se borran su nombre, teléfono, RNC o cédula, razón social y permiso de WhatsApp. Sus ventas, fiao y abonos se conservan y siguen sumando en los reportes. Cada venta guarda una copia del RNC y la razón social del momento, así que el CSV de periodos pasados conserva los datos fiscales. No se puede anonimizar a quien debe fiao.
- Historial de ventas y recibos internos imprimibles.
- Caja por turnos: no se cobra, abona ni devuelve dinero sin abrir la caja con el efectivo inicial. Una sola caja abierta por colmado; cada venta y movimiento guarda quién lo hizo. Entradas y salidas de efectivo con motivo (cambio, pago al delivery, gastos). Cierre ciego: el cajero cuenta el efectivo sin ver el esperado y el sistema calcula la diferencia. Un turno cerrado no se modifica y tiene reporte imprimible. Ver [docs/OPERACION.md](docs/OPERACION.md#caja-por-turnos).
- Anulación de ventas y devoluciones parciales (solo dueño y administrador, con motivo obligatorio). La venta original se conserva y se registra el movimiento; en una sola transacción se devuelve el stock, se descuenta el fiao y se resta el ITBIS. Si la venta fiada ya tenía abonos, lo que exceda la deuda se indica como reembolso al cliente. No se puede anular dos veces ni devolver más de lo vendido. **Reemplazar por defecto**: si un producto salió dañado se entrega otra unidad igual sin cobrar; la venta no cambia y la unidad entregada sale del inventario como merma. Al devolver o cambiar se puede marcar «Está dañado» para que la unidad no vuelva al inventario. **Cambio de producto**: en el mismo formulario se indica lo que devuelve y lo que se lleva; se registra como devolución más una venta nueva en una sola transacción, la diferencia se paga con el método que se elija y el sistema dice cuánto cobrar o devolver. Reportes, resumen fiscal y CSV restan las devoluciones en la fecha en que se hicieron, y las ventas anuladas no cuentan como facturas.
- Guía de primeros pasos para dueños y administradores: aparece al crear la cuenta, marca sola cada paso según los datos reales (categoría, producto, unidades, cliente, primera venta, cajero y datos fiscales) y lleva al formulario de cada uno. Se puede ocultar y volver a mostrar.
- Sección **Ayuda** con instrucciones paso a paso por tema (vender, inventario, fiao y WhatsApp, equipo, facturación), búsqueda y botones que llevan a la pantalla correspondiente. Cada rol ve solo lo que puede hacer.
- Preparación para la facturación electrónica (e-CF, Ley 32-23): tasa de ITBIS por producto (18 %, 16 % o exento) con el ITBIS incluido desglosado en cada venta, recibo y reporte; RNC o cédula y razón social de clientes y del colmado; sección **Facturación** con los pasos de incorporación ante la DGII, el volumen de facturas de los últimos 30 días frente al límite del Facturador Gratuito (150 al mes) y el ITBIS del mes por tasa; exportación de ventas en CSV para el proveedor de e-CF o el contador. **SysCol aún no emite e-CF**: los recibos siguen siendo comprobantes internos.
- Reportes por período: cantidad y total de ventas, productos más vendidos y deuda pendiente actual. Los días del reporte corresponden a República Dominicana.
- Recordatorios manuales por WhatsApp; integración automática opcional con Twilio, desactivada por defecto.
- Recuperación de acceso: el dueño restablece la contraseña de sus empleados con un código de un solo uso (30 minutos), y el dueño recupera la suya con un comando en el equipo donde corre SysCol. Al cambiarla se cierran las sesiones anteriores. Ver [docs/OPERACION.md](docs/OPERACION.md#recuperar-el-acceso).
- Funciona sin internet instalado en la computadora del colmado: los teléfonos entran por el WiFi local. Un script para Windows ([ops/windows/instalar.ps1](ops/windows/instalar.ps1)) crea la configuración, abre el firewall solo para redes privadas, enciende SysCol con copias tres veces al día y muestra la dirección para los teléfonos. Ver [docs/OPERACION.md](docs/OPERACION.md#instalar-en-la-computadora-del-colmado).
- Copias de seguridad diarias cifradas de PostgreSQL (servicio opcional `backup`): conserva las últimas 14, puede guardar otra fuera del equipo (USB, OneDrive, Google Drive), avisa si falla y trae un simulacro de restauración en una base nueva. Pasos para Windows y Linux en [docs/OPERACION.md](docs/OPERACION.md#copias-de-seguridad-y-restauración).
- Migraciones Alembic, despliegue Docker Compose, configuración HTTPS opcional y GitHub Actions con pruebas PostgreSQL, compilación Angular y prueba de despliegue.

**Los recibos son comprobantes internos, no facturas fiscales.** Registrar tarjeta o transferencia no procesa el pago ni confirma que el banco lo recibió. Los precios de venta son finales: no se añade automáticamente un 18 % uniforme a todos los productos.

## Versión de prueba en línea

Para que otras personas prueben SysCol sin instalar nada existe un **modo demo**: la API y los datos viven en el navegador de cada visitante (`localStorage`), con un colmado de ejemplo ya cargado (productos, clientes, ventas y fiao). Cada persona ve solo sus propios datos y puede volver al inicio con **Reiniciar demo**. No hay servidor ni base de datos, así que no sirve para un negocio real.

- Probar en local: `cd frontend && npx ng serve --configuration demo`.
- Publicar en GitHub Pages: en el repositorio, **Settings → Pages → Source: GitHub Actions**. El flujo [`.github/workflows/pages.yml`](.github/workflows/pages.yml) publica la demo en cada push a `main` que toque `frontend/` (o manualmente desde **Actions → Demo en GitHub Pages → Run workflow**). Queda en `https://<usuario>.github.io/SysCol/`.

El build normal (`npm run build`) no incluye el modo demo.

## Pruebas por historia de usuario

[`frontend/tests/historias.cjs`](frontend/tests/historias.cjs) automatiza las 12 historias (HU-01 a HU-12). Con el sistema encendido, desde `frontend/`:

```sh
npm run test:historias
```

Variables opcionales: `BASE_URL` (por defecto `http://127.0.0.1:4200`; con Docker usa `http://localhost:8080`), `BROWSER_CHANNEL=chrome` para usar el Chrome instalado y `VIDEO=1` para grabar la demostración. Las capturas quedan en `docs/proyecto-final/evidencias/`.

## Instalación local

Requisitos: Docker Engine con Compose. Para desarrollar sin Docker: Python 3.13, Node 24 y PostgreSQL 16 o posterior.

```sh
git clone https://github.com/ArianRomeroPiron/SysCol.git
cd SysCol
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Genera **dos valores diferentes** con el comando anterior. Pon uno en `POSTGRES_PASSWORD` y otro en `SECRET_KEY` dentro de `.env`. Usa valores hexadecimales para evitar problemas al formar la URL de conexión. No publiques `.env`.

```sh
docker compose up --build -d --wait
```

Abre `http://localhost:8080`. Crea una cuenta de dueño. Añade categorías y productos, registra el stock inicial con motivo «Compra inicial», crea clientes y empieza a vender. El dueño crea los empleados desde **Mi equipo**; cada nueva cuenta pública de dueño crea otro colmado independiente.

La base de datos y el backend no publican puertos al exterior. Las migraciones se ejecutan al iniciar el backend. El endpoint `/api/ready` comprueba acceso al esquema migrado.

## Desarrollo

Desde `backend/`, crea un entorno virtual, instala `requirements-dev.txt` y copia `.env.example` a `.env` con una URL PostgreSQL válida y una clave aleatoria. Luego:

```sh
alembic upgrade head
uvicorn app.main:app --reload
```

Desde `frontend/`:

```sh
npm ci
npm start
```

Abre `http://localhost:4200`. El proxy envía `/api` al backend local. Las sesiones permanecen en memoria: al recargar o cerrar la página hay que iniciar sesión otra vez. No almacenes tokens manualmente en el navegador.

## Pruebas

```sh
cd backend
ruff check .
pytest -q
# Para incluir las pruebas de concurrencia, configura TEST_DATABASE_URL
# con una base PostgreSQL VACÍA y exclusiva para pruebas.
# Estas pruebas crean y eliminan tablas en esa base.
```

Configura también `DATABASE_URL` y `SECRET_KEY` antes de importar la aplicación. SQLite se permite exclusivamente como ayuda para pruebas rápidas; producción usa PostgreSQL.

```sh
cd frontend
npm ci
npm run build
# Con backend y frontend iniciados, opcionalmente:
npx playwright install chromium
npm run test:e2e
```

Resultados y límites de la validación: [docs/VALIDACION.md](docs/VALIDACION.md).

## Operación con usuarios reales

Consulta [docs/OPERACION.md](docs/OPERACION.md) antes de publicar el servicio. Incluye HTTPS, copias de seguridad, restauración, actualizaciones y requisitos externos de WhatsApp.

Para probarlo dos semanas en un colmado real antes de venderlo: [docs/piloto](docs/piloto/README.md) (lista de instalación, copias probadas, guía del cajero, hoja de fallos, criterios de salida y protección de los datos de los clientes).

No se ha contratado alojamiento, comprado dominio ni habilitado envíos con cargo. Los planes gratuitos de terceros no garantizan capacidad, disponibilidad o almacenamiento ilimitados. Puedes alojar la aplicación en un equipo propio, pero necesitas conexión estable, copias externas y mantenimiento.

## WhatsApp

**Opción sin contratar servicios:** el botón abre WhatsApp con el texto del recordatorio; el operador confirma el envío. Requiere el consentimiento del cliente. El navegador puede bloquear ventanas emergentes; el texto también aparece en el aviso.

**Automatización opcional:** el código incluye un ejecutor diario con plantilla Twilio y registro de resultados. Requiere cuenta, remitente habilitado, plantilla aprobada y credenciales externas. Puede generar cargos del proveedor; está desactivado por defecto y no se ha enviado ningún mensaje real. Consulta la guía operativa antes de activarlo.

Un estado «aceptado» significa que el proveedor recibió la solicitud, no que WhatsApp entregó el mensaje. Los envíos de resultado desconocido no se reintentan automáticamente el mismo día.

## Ramas y PR anteriores

Se revisaron antes de editar: [docs/REVISION.md](docs/REVISION.md). Las ramas anteriores quedan disponibles para consultar su historial. No se incorporan automáticamente cambios incompatibles ni se eliminan ramas de colaboradores.

## Licencia y comercialización

La declaración original era «uso académico / personal, licencia por definir». La licencia y los derechos sobre contribuciones de colaboradores deben aclararse antes de comercializar. Este cambio no pretende resolver esa decisión ni añadir cobros o suscripciones.

---

## English

SysCol is a Dominican corner-store management application using Python/FastAPI, Angular/TypeScript and PostgreSQL. It includes tenant-isolated accounts, owner/admin/cashier roles, inventory, audited stock movements, server-priced transactional sales, customer credit limits, partial debt payments, internal printable receipts and period reports.

Run with `docker compose up --build -d --wait` after copying `.env.example` to `.env` and setting independent random hexadecimal database and signing secrets. Open `http://localhost:8080` and create an owner account. See the Spanish operations guide for HTTPS, backups, restores and testing.

WhatsApp manual reminders work without hiring an API service. Optional automatic reminders require a configured Twilio sender, approved template and credentials, may incur provider charges, and are disabled by default. No live messages have been sent. Receipts are internal records rather than fiscal invoices; recording a card payment does not charge a bank card. Commercial licensing remains to be clarified.
