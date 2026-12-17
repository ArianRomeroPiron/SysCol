# Lista de instalación

Marca cada casilla al terminarla. Si una no se puede cumplir, anótala en la [hoja de fallos](4-hoja-de-fallos.md) antes de seguir. Guía detallada: [Instalar en la computadora del colmado](../OPERACION.md#instalar-en-la-computadora-del-colmado).

Colmado: ______________________ Fecha: ____________ Instaló: ______________________

## Equipo

- [ ] PC con Windows 10 u 11, 8 GB de RAM o más, conectada al router (mejor por cable).
- [ ] Sesión de Windows del dueño **con contraseña**. Ver [Datos de los clientes](6-datos-de-clientes.md#la-pc).
- [ ] Cifrado del disco activado (BitLocker o «Cifrado de dispositivo»): **Configuración → Privacidad y seguridad → Cifrado de dispositivo**. Clave de recuperación guardada fuera de la PC.
- [ ] PC y router conectados a un UPS o inversor.
- [ ] Suspensión desactivada mientras está enchufada.
- [ ] Memoria USB o carpeta de OneDrive para la copia fuera de la PC.

## Instalar SysCol

- [ ] Docker Desktop instalado, abierto y con **Start Docker Desktop when you sign in** activado.
- [ ] SysCol descargado de `main` en una carpeta fija, por ejemplo `C:\SysCol`. Versión (commit): ____________
- [ ] `ops\windows\instalar.ps1` ejecutado **como administrador**, sin avisos en rojo.
- [ ] La red de la PC está como **Privada**.
- [ ] **Clave de las copias anotada en papel** y guardada fuera de la PC (por ejemplo con el dueño, en un sobre). Nadie más la tiene.
- [ ] `BACKUP_OFFSITE_DIR` apunta a la USB u OneDrive, con el archivo `.syscol-destino` creado, y el script se volvió a ejecutar.
- [ ] IP de la PC reservada en el router: ____________ Dirección para los teléfonos: `http://____________:8080`

## Red y teléfonos

- [ ] El WiFi del colmado tiene contraseña (WPA2 o WPA3).
- [ ] Los clientes usan la **red de invitados**, no la de la caja.
- [ ] Cada teléfono o tableta de cobro entra a SysCol y tiene el acceso directo en la pantalla principal.
- [ ] Los teléfonos de cobro tienen bloqueo de pantalla (PIN o huella).

## Cuentas

- [ ] El dueño creó su cuenta con su propio correo y una contraseña de 12 caracteres o más.
- [ ] Cada cajero tiene **su propia cuenta** (en **Mi equipo**) con rol Cajero. Nadie comparte usuario.
- [ ] Administrador solo para quien de verdad lo necesita.
- [ ] Datos fiscales del colmado completados en **Facturación**, si los tiene.

## Datos iniciales

- [ ] Categorías y productos cargados, con costo y precio final.
- [ ] Existencias iniciales registradas (por ajuste o como una compra al proveedor).
- [ ] Clientes de fiao cargados, con límite de crédito y, si aceptan, consentimiento de WhatsApp. Ver [Datos de los clientes](6-datos-de-clientes.md#consentimiento).
- [ ] Deudas anteriores de fiao: se pasan como una venta fiada de un producto «Deuda anterior» o se siguen en la libreta hasta que se paguen. Anota cuál se eligió: ______________________

## Prueba final antes de abrir

- [ ] Abrir caja con el efectivo real de la gaveta.
- [ ] Una venta en efectivo y una a fiao desde un teléfono; el recibo se ve bien.
- [ ] Un abono de fiao.
- [ ] Una salida de caja con motivo.
- [ ] Reiniciar la PC: SysCol vuelve solo y los teléfonos vuelven a entrar.
- [ ] Anular las ventas de prueba (dueño: **Historial de ventas → Ver recibo → Anular venta**, con el motivo «Prueba de instalación») y cerrar la caja contando.
- [ ] Copia hecha y simulacro correcto: [Copias y restauración](2-copias-y-restauracion.md).
- [ ] Guía del cajero impresa junto a la caja, hoja de fallos y cuaderno de respaldo a mano.

Firma del dueño: ______________________ Firma de quien instaló: ______________________
