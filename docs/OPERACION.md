# Operación de SysCol

## Instalar en la computadora del colmado

Así SysCol funciona **sin internet**: el servidor y los datos están en una PC del colmado, y los teléfonos del cajero entran por el WiFi del colmado. El router solo necesita estar encendido; no hace falta internet para vender, cobrar fiao ni cerrar la caja. Sin internet no funcionan los recordatorios automáticos por WhatsApp ni la subida a OneDrive (se ponen al día cuando vuelve la conexión), y desde fuera del colmado no se puede ver el negocio.

**La PC.** Windows 10 u 11 con 8 GB de RAM o más, conectada al router (mejor por cable). Debe quedarse encendida mientras el colmado esté abierto.

### 1. Instalar (una sola vez)

1. Instala [Docker Desktop](https://www.docker.com/products/docker-desktop/) (gratis para negocios pequeños) y ábrelo.
2. Descarga SysCol: **Code → Download ZIP** en GitHub, descomprímelo, por ejemplo en `C:\SysCol`.
3. Abre PowerShell **como administrador** (clic derecho → Ejecutar como administrador) y ejecuta:

```powershell
cd C:\SysCol
powershell -ExecutionPolicy Bypass -File ops\windows\instalar.ps1
```

El script:
- crea `.env` con claves nuevas;
- programa copias a las 13:00, 18:00 y 23:00 y guarda las últimas 30;
- abre el puerto 8080 del firewall solo para redes privadas;
- enciende SysCol;
- muestra la dirección para los teléfonos, por ejemplo `http://192.168.1.20:8080`.

**Anota en papel la clave de las copias que muestra al final** y guárdala fuera de la PC. El script se puede volver a ejecutar: no cambia un `.env` que ya exista ni borra datos.

Si el script avisa que la red está como **Pública**, cámbiala a Privada: **Configuración → Red e Internet → tu WiFi o Ethernet → Perfil de red: Privado**. Si no, el firewall bloquea a los teléfonos.

### 2. Que arranque sola

- En Docker Desktop: **Settings → General → Start Docker Desktop when you sign in**. Al encender la PC e iniciar sesión, SysCol vuelve solo.
- Deja la sesión de Windows iniciada y **bloquea** la PC (Windows + L) en vez de cerrar sesión: bloqueada, SysCol sigue funcionando.
- Desactiva la suspensión mientras está enchufada: **Configuración → Sistema → Inicio/apagado → Suspender: Nunca**.

### 3. La dirección fija en el router

El router le puede cambiar la IP a la PC y los teléfonos dejarían de encontrarla. En la página del router (normalmente `http://192.168.1.1`, la clave está en la etiqueta del router) busca **DHCP → Reserva de IP** (o «IP estática», «Address reservation») y reserva la IP que mostró el script para esta PC.

### 4. En los teléfonos

Conéctalos al WiFi del colmado, abre Chrome y escribe la dirección, por ejemplo `http://192.168.1.20:8080`. Para tenerla como una app: menú **⋮ → Agregar a la pantalla principal**.

**Seguridad del WiFi.** La conexión dentro del colmado no va cifrada (HTTP). Por eso:
- el WiFi del colmado debe tener contraseña (WPA2 o WPA3);
- los clientes deben usar la **red de invitados** del router, no la misma red de la caja;
- cambia la contraseña del WiFi si un empleado deja de trabajar.

Todos los teléfonos llegan a SysCol con la misma dirección interna de Docker, así que el límite de intentos de contraseña (5 por minuto) se comparte entre ellos. Si varios fallan la contraseña a la vez, esperen un minuto.

### 5. Electricidad

Conecta la PC y el router a un **UPS o al inversor**. Si se va la luz sin UPS, la PC se apaga de golpe. PostgreSQL resiste el apagón, pero lo que no se haya guardado en ese momento se pierde y el disco sufre. Al volver la luz, enciende la PC e inicia sesión: SysCol arranca solo.

### 6. Si la PC se daña o se pierde

Los datos están en esa PC; lo que te protege es la **copia fuera del equipo**. Pon en `.env` una carpeta de OneDrive o una USB (ver [Copias de seguridad](#copias-de-seguridad-y-restauración)) y vuelve a ejecutar el script. Con OneDrive, la copia se guarda aunque no haya internet y se sube cuando vuelve. Con 3 copias al día, lo máximo que se pierde son las ventas desde la última copia.

Para volver a trabajar en otra PC:
1. Instala SysCol como en el paso 1.
2. Antes de usarlo, reemplaza `BACKUP_PASSPHRASE` en el `.env` nuevo por la clave que anotaste.
3. Sigue [Restauración real](#5-restauración-real-si-se-perdieron-o-dañaron-los-datos) con la copia más reciente.

Sin la clave anotada no hay forma de abrir las copias.

## Publicar con HTTPS

No publiques datos reales por internet usando HTTP. La configuración normal solo escucha en `127.0.0.1:8080`, y la de la red local del colmado (arriba) solo debe usarse dentro de un WiFi con contraseña.

Para un servidor propio accesible desde internet, necesitas un dominio o subdominio que controles apuntando a su dirección y puertos 80/443 accesibles. La configuración Caddy utiliza certificados automáticos sin contratar un servicio de certificados. No se ha comprado ningún dominio ni provisionado servidor.

Añade `DOMAIN=tu-dominio.example` al `.env` y ejecuta:

```sh
docker compose -f docker-compose.yml -f compose.https.yml up --build -d --wait
```

Abre la URL HTTPS del dominio desde el celular. La base de datos y la API deben seguir sin puertos públicos. Mantén el acceso externo al frontend a través de Caddy. Nginx solo confía en cabeceras de IP reenviadas desde redes privadas de los contenedores.

El proxy limita intentos de registro e inicio de sesión por IP. Ajusta ese límite si muchos empleados legítimos comparten una misma conexión. La API directa de desarrollo no incluye esa protección del proxy y no debe publicarse directamente.

## Copias de seguridad y restauración

El servicio opcional `backup` ([compose.backup.yml](../compose.backup.yml)) hace **copias cifradas** de PostgreSQL una o varias veces al día, conserva **las últimas 14**, puede dejar otra copia **fuera del equipo** y **avisa si falla**. Corre dentro de Docker, así que funciona igual en Windows y en Linux sin tareas programadas ni cron.

La información incluye nombres, teléfonos y saldos de clientes. Las copias van cifradas (AES-256), pero restringe igualmente quién accede a la carpeta. `backups/` está en `.gitignore`: no la subas a GitHub.

### 1. Configurar (una sola vez)

En `.env`:

```dotenv
BACKUP_PASSPHRASE=una frase larga que solo tú conoces, de 16 caracteres o más
BACKUP_HORA=23:00
BACKUP_CONSERVAR=14
BACKUP_OFFSITE_DIR=
BACKUP_ALERT_URL=
```

**Guarda `BACKUP_PASSPHRASE` también fuera del equipo** (en papel o en un gestor de contraseñas). Sin ella las copias no se pueden abrir, ni siquiera por ti. Usa una frase distinta de `POSTGRES_PASSWORD` y `SECRET_KEY`.

**Copia fuera del equipo (`BACKUP_OFFSITE_DIR`).** Una carpeta que no dependa de este disco: una memoria USB, una carpeta sincronizada de OneDrive o Google Drive (planes gratuitos) o un disco de red. Dentro de esa carpeta crea **una vez** un archivo vacío llamado `.syscol-destino`. Si la USB o el disco no está conectado, el archivo no aparece y la copia se marca como fallida en vez de quedarse en el mismo equipo sin avisar.

**Aviso si falla (`BACKUP_ALERT_URL`), opcional.** Una URL que recibe un mensaje corto cuando una copia falla; no incluye datos de clientes. Sin cuenta ni pago puedes usar [ntfy](https://ntfy.sh): instala la app en el celular, suscríbete a un tema difícil de adivinar (por ejemplo `syscol-colmado-7f3k9q2`) y pon `BACKUP_ALERT_URL=https://ntfy.sh/syscol-colmado-7f3k9q2`. Cualquiera que conozca el tema puede leer los avisos: no uses el nombre del colmado.

Aunque no configures el aviso, cada fallo queda en `backups/ULTIMO_ERROR.txt` y el servicio aparece como `unhealthy` en `docker compose ps`. También aparece como `unhealthy` si pasan 26 horas sin una copia correcta.

### 2. Encender

**Windows (PowerShell, con Docker Desktop abierto):**

```powershell
docker compose -f docker-compose.yml -f compose.backup.yml up -d --build --wait
docker compose -f docker-compose.yml -f compose.backup.yml ps
Get-ChildItem backups
```

- En Docker Desktop activa **Settings → General → Start Docker Desktop when you sign in**: así las copias siguen después de reiniciar.
- Ejemplo de carpeta externa: `BACKUP_OFFSITE_DIR=C:/Users/Ana/OneDrive/SysCol-copias` (con `/`, no `\`). Crea ahí el archivo vacío: `New-Item C:/Users/Ana/OneDrive/SysCol-copias/.syscol-destino`.

**Linux:**

```sh
docker compose -f docker-compose.yml -f compose.backup.yml up -d --build --wait
docker compose -f docker-compose.yml -f compose.backup.yml ps
sudo ls -l backups
```

- Ejemplo con USB: `BACKUP_OFFSITE_DIR=/media/ana/USB/syscol-copias` y `touch /media/ana/USB/syscol-copias/.syscol-destino`.
- Los archivos quedan con permisos solo para `root`; usa `sudo` para verlos o copiarlos.

Al encender, el servicio hace una copia enseguida si no hay una correcta de las últimas 24 horas: así compruebas la configuración en el momento. Después copia cada día a `BACKUP_HORA` (hora dominicana). Para varias copias al día, sepáralas con comas: `BACKUP_HORA=13:00,18:00,23:00`; sube `BACKUP_CONSERVAR` para que alcancen varios días (por ejemplo 30). Si el equipo estaba apagado a esa hora, la copia se hace al volver a encenderlo.

### 3. Revisar que funciona

```sh
docker compose -f docker-compose.yml -f compose.backup.yml ps backup
docker compose -f docker-compose.yml -f compose.backup.yml logs --tail 20 backup
```

Debe decir `healthy` y mostrar líneas `Copia lista: /backups/syscol-AAAA-MM-DD_HHMMSS.dump.enc`. Si dice `unhealthy`, lee `backups/ULTIMO_ERROR.txt`. Si el servicio está detenido, no puede avisar: revisa `ps` de vez en cuando.

**Copia manual antes de actualizar SysCol:**

```sh
docker compose -f docker-compose.yml -f compose.backup.yml exec backup /ops/respaldar.sh
```

### 4. Simulacro de restauración (una vez al mes)

Restaura la copia más reciente en una base **nueva** (`syscol_prueba_<fecha>`), muestra cuántos colmados, productos, clientes, ventas y fiao pendiente contiene, y luego borra esa base. **Nunca** toca la base en uso: se niega a restaurar sobre `syscol` y nunca escribe sobre una base que ya exista.

```sh
docker compose -f docker-compose.yml -f compose.backup.yml exec backup /ops/probar-restauracion.sh
```

Opciones: indicar un archivo (`/backups/syscol-AAAA-MM-DD_HHMMSS.dump.enc`), `--conservar` para dejar la base de prueba y revisarla, y `--base nombre` para elegir el nombre. Compara los números con lo que ves en la aplicación.

### 5. Restauración real (si se perdieron o dañaron los datos)

Hazlo con calma y con la copia elegida **por nombre** (no la "más reciente", que podría ser una copia hecha después del problema).

1. Detén la aplicación y deja solo la base: `docker compose -f docker-compose.yml -f compose.backup.yml stop backend frontend backup`.
   - En un equipo nuevo: instala SysCol, copia el `.env` (con la misma `BACKUP_PASSPHRASE`) y el archivo de la copia en `backups/`, y ejecuta `docker compose up -d --wait db`.
2. Restaura en una base nueva y revisa el resumen:

   ```sh
   docker compose -f docker-compose.yml -f compose.backup.yml run --rm --entrypoint /ops/probar-restauracion.sh backup /backups/syscol-AAAA-MM-DD_HHMMSS.dump.enc --conservar --base syscol_nueva
   ```

3. Cambia de base, conservando la anterior por si acaso:

   ```sh
   docker compose exec db psql -U syscol -d postgres -c "ALTER DATABASE syscol RENAME TO syscol_anterior;" -c "ALTER DATABASE syscol_nueva RENAME TO syscol;"
   ```

4. Enciende todo: `docker compose -f docker-compose.yml -f compose.backup.yml up -d --wait`. Revisa ventas, clientes y saldos en la aplicación. Borra `syscol_anterior` solo cuando estés seguro.

Para trabajar con el archivo sin cifrar (por ejemplo para un técnico), `ops/backup/descifrar.sh` lo deja en `backups/restaurar.dump`; bórralo al terminar.

No uses `docker compose down -v` en producción: elimina el volumen de datos.

## Recuperar el acceso

**Empleados.** El dueño entra a **Mi equipo** y pulsa **Restablecer contraseña** junto al empleado. SysCol muestra un código como `ABCD-EFGH-JK`; el dueño se lo dicta y el empleado, en la pantalla de entrada, pulsa **¿Olvidaste tu contraseña?**, escribe su correo, el código y una contraseña nueva. El dueño nunca conoce la contraseña nueva.

**Dueño.** Sin correo ni servicios externos: en el equipo donde está instalado SysCol, abre PowerShell (Windows) o una terminal (Linux, con `sudo` delante) en la carpeta del proyecto y ejecuta:

```
docker compose exec backend python -m app.recuperar dueno@correo.com
```

Muestra un código; luego se sigue el mismo paso de **¿Olvidaste tu contraseña?**.

Reglas de los códigos:

- Vencen a los **30 minutos** y sirven **una sola vez**. Generar uno nuevo anula el anterior.
- Tras **5 intentos fallidos** el código se anula; hay que pedir otro.
- Al poner la contraseña nueva se **cierran todas las sesiones** abiertas de esa persona en cualquier equipo.
- La pantalla responde siempre «Código inválido o vencido», exista o no el correo, para no revelar qué cuentas existen. Además, el proxy permite pocos intentos por minuto.
- En la base solo se guarda una huella (HMAC con `SECRET_KEY`), no el código.

Límites de la opción del dueño:

- **Hace falta acceso al equipo o servidor** donde corre SysCol. Desde el celular solo no se puede.
- **Quien controle ese equipo puede tomar cualquier cuenta.** Protege la computadora con contraseña de Windows o Linux y no compartas la sesión.
- **No llega por correo.** Enviar correos requiere configurar un servicio externo (por ejemplo, Gmail con contraseña de aplicación) y queda fuera por ahora.
- Si cambias `SECRET_KEY`, los códigos pendientes dejan de servir (y todas las sesiones se cierran).

## Caja por turnos

**Abrir.** Al empezar el día, quien cobra entra a **Caja** (o al aviso del punto de venta), escribe el efectivo que hay en la gaveta y pulsa **Abrir caja**. Sin caja abierta no se puede vender, recibir abonos de fiao ni devolver dinero; los reemplazos de productos dañados sí se registran.

**Una caja por colmado.** Hay una sola caja abierta a la vez, a nombre de quien la abrió. Si el dueño vende mientras el cajero está de turno, la venta entra en la misma caja y el reporte muestra cuánto vendió cada uno. SysCol no maneja dos gavetas separadas al mismo tiempo.

**Entradas y salidas.** Todo efectivo que entre o salga sin ser venta se anota con su motivo: el cambio que se le da al delivery, lo que el delivery trae de vuelta, el pago del hielo o un retiro del dueño. Así el efectivo esperado cuadra.

**Cerrar.** Quien abrió la caja (o el dueño o un administrador, si alguien la dejó abierta) cuenta el efectivo, lo escribe y pulsa **Cerrar caja**. El cajero no ve el efectivo esperado antes de contar (cierre ciego); al cerrar aparece la diferencia («Faltan» o «Sobran») y el reporte para imprimir y firmar. Si falta o sobra dinero, escribe la razón en la nota. Un turno cerrado no se puede modificar.

**Cómo se calcula.** Efectivo esperado = monto inicial + ventas en efectivo + abonos en efectivo + entradas − salidas − dinero devuelto a clientes. Lo cobrado con tarjeta o transferencia aparece en el reporte, pero no cuenta como efectivo. En un cambio pagado con tarjeta o transferencia, lo devuelto se descuenta de ese cobro.

## Actualizaciones y cuentas antiguas

Revisa la versión, respalda, construye las imágenes y reinicia. No ejecutes varios procesos de migración contra la misma base al mismo tiempo.

La migración conserva contraseñas y usuarios de `main`. Como antes no había una relación usuario-colmado, asigna un colmado separado a cada cuenta antigua y la convierte en dueño de ese colmado. Revisa esta asignación con el propietario antes de dar acceso. Los hashes bcrypt anteriores siguen siendo verificables; las cuentas nuevas usan Argon2.

Las migraciones nuevas rechazan el retroceso destructivo. Si una actualización debe revertirse, restaura una copia verificada junto con la versión correspondiente del código.

Los esquemas de las ramas experimentales no son una base de producción soportada: antes de migrar una base creada desde esas ramas hay que revisar su revisión Alembic y preparar una conversión específica. No se han modificado bases de datos existentes del usuario.

## WhatsApp automático, opcional

La integración está desactivada y no contacta a proveedores mientras `WHATSAPP_ENABLED=false`.

Requisitos externos:

1. Cuenta Twilio y remitente WhatsApp habilitado.
2. Plantilla aprobada con parámetros `1` nombre del cliente, `2` nombre del colmado y `3` saldo en pesos dominicanos.
3. Consentimiento explícito del cliente. Al retirar el consentimiento en Clientes, se excluye de los siguientes envíos.
4. Revisión y aceptación de tarifas antes de habilitar cualquier envío real.

Configura en `.env`, únicamente cuando quieras habilitarlo:

```dotenv
WHATSAPP_ENABLED=true
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_WHATSAPP_NUMBER=whatsapp:+...
TWILIO_CONTENT_SID=HX...
```

```sh
docker compose -f docker-compose.yml -f compose.whatsapp.yml --profile whatsapp up -d
```

El ejecutor realiza una pasada al iniciar y cada 24 horas. Se envía como máximo una solicitud por cliente y día dominicano. El registro se confirma antes de contactar al proveedor para evitar reenvíos automáticos si la conexión falla. Consulta `/api/avisos` con autorización de dueño/administrador: `aceptado` confirma aceptación del proveedor; `rechazado` un error HTTP; `desconocido` o `enviando` requieren comprobación manual. No hay confirmación automática de entrega ni recepción.

No actives el perfil en este proyecto mientras se mantenga el requisito de cero gastos. Las pruebas usan un remitente simulado.

Documentación del proveedor: https://www.twilio.com/docs/whatsapp/api

## Capacidad y seguimiento

Las listas tienen paginación; productos y clientes tienen búsqueda en el servidor. Se mantienen índices por colmado y transacciones para stock y crédito. El servidor PostgreSQL es la fuente de verdad.

Las pruebas locales comprueban corrección concurrente con 10 trabajadores, no certifican una cantidad de colmados o usuarios activos. Antes de vender una instalación concreta, mide la carga representativa en ese servidor, el tamaño de la base, la latencia y el funcionamiento de las copias. Supervisa `/api/ready`, uso de disco y fallos de operaciones; nunca registres claves o contraseñas en servicios de logs.

El plan gratuito o el hardware de una computadora no implican disponibilidad ilimitada. No se han incorporado facturación fiscal, cobros bancarios, trabajo sin conexión o suscripciones: no formaban parte de las funciones del README.
