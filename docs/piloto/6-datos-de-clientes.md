# Cómo proteger los datos de los clientes

El colmado es el **dueño y responsable** de los datos de sus clientes; SysCol es la herramienta y el equipo de soporte solo los ve para ayudar. Esta guía resume buenas prácticas alineadas con la Ley 172-13 de protección de datos personales de República Dominicana. **No es asesoría legal**: antes de vender SysCol, conviene revisarlo con un abogado.

## Qué datos guarda SysCol y para qué

| Datos | De quién | Para qué |
|---|---|---|
| Nombre y teléfono | Clientes | Identificar al cliente del fiao y, si acepta, recordarle por WhatsApp |
| Límite de crédito, saldo, ventas fiadas y abonos | Clientes | Llevar la cuenta del fiao |
| RNC o cédula y razón social (opcional) | Clientes que piden comprobante | Datos fiscales de la venta |
| Consentimiento de WhatsApp | Clientes | Saber a quién se le puede escribir |
| Nombre, correo y contraseña (guardada cifrada, nadie la puede leer) | Dueño y empleados | Entrar y saber quién hizo cada venta, abono o cierre |
| Nombre, teléfono y RNC | Proveedores | Registrar compras |

**Pide solo lo necesario.** Para el fiao bastan nombre, teléfono y límite. No anotes en SysCol cédulas, direcciones ni notas sobre la persona si no hacen falta.

## Consentimiento

- Antes de registrar a un cliente de fiao, dile qué se guarda y para qué: «Anoto tu nombre y teléfono para llevar tu cuenta del fiao».
- Marca **WhatsApp** solo si el cliente dice que sí a que le escriban. Si luego dice que no, quítale la marca en **Clientes**: no recibe más recordatorios.
- Si un cliente pregunta qué datos tienes de él, muéstrale su ficha y su historial. Si algo está mal, corrígelo en **Clientes**.

## Si un cliente pide borrar sus datos

1. Si debe fiao, cóbrale o salda la deuda primero: SysCol no deja anonimizar a quien debe.
2. En **Clientes**, el dueño o el administrador pulsa **Anonimizar** en su fila y confirma. El cajero no ve ese botón.
3. Se borran su nombre, teléfono, RNC o cédula, razón social y el permiso de WhatsApp. En la lista queda como «Cliente anonimizado #N», con «Datos borrados». **No se puede deshacer.**

Lo que se queda: sus ventas, su fiao ya pagado y sus abonos, porque son parte de las cuentas del colmado y siguen sumando en los reportes. Las ventas que ya se hicieron conservan el RNC o la cédula con que se facturaron, por motivos fiscales, y salen así en **Exportar ventas**. A un cliente anonimizado ya no se le puede vender ni escribir: si vuelve, se registra como cliente nuevo.

## Quién puede ver qué

- **Dueño y administrador:** todo.
- **Cajero:** vende, cobra y ve los clientes (nombre, teléfono y lo que deben), porque los necesita para el fiao. No ve compras, costos, ganancias, reportes ni el equipo.
- **Soporte:** solo con el dueño presente o con su permiso, y sin llevarse datos (ver [Copias y claves](#copias-y-claves)).
- **Cada persona con su propia cuenta.** Nunca compartir usuario: así se sabe quién hizo cada cosa y se puede quitar el acceso a uno sin cambiar el de todos.
- Contraseñas de 12 caracteres o más. Si alguien la sabe, se cambia.

## La PC

- Sesión de Windows con contraseña. Cuando nadie la usa, se **bloquea** (Windows + L).
- **Disco cifrado** (BitLocker o «Cifrado de dispositivo»): si roban la PC, no se pueden leer los datos sacando el disco. Guarda la clave de recuperación fuera de la PC.
- Windows actualizado; no instalar programas que no hacen falta.
- Solo la usa el dueño o quien él diga.

## La red y los teléfonos

- WiFi del colmado con contraseña; **los clientes, en la red de invitados**. La conexión entre teléfono y PC no va cifrada dentro del colmado. Ver [En los teléfonos](../OPERACION.md#4-en-los-teléfonos).
- Teléfonos de cobro con bloqueo de pantalla.
- No entrar a SysCol desde teléfonos personales de clientes ni dejar la sesión abierta en teléfonos que no son del colmado.

## Copias y claves

- Las copias van **cifradas**. La clave (`BACKUP_PASSPHRASE`) se anota **en papel** y la guarda el dueño, fuera de la PC. Nadie la manda por WhatsApp, correo ni foto.
- La copia externa (USB u OneDrive) es del colmado. Si es OneDrive, que sea la cuenta del dueño, con contraseña y verificación en dos pasos.
- Durante el piloto, los datos reales **solo salen del colmado** para la prueba del día 14, con permiso del dueño, y se borran de la otra PC ese mismo día.
- El CSV de **Exportar ventas** lleva nombres y RNC de clientes: entrégalo solo al contador o al proveedor de facturación y bórralo de la PC o del teléfono después.
- Fotos de pantalla para reportar fallos: que no se vean nombres, teléfonos ni saldos de clientes.

## Si se pierde un equipo o se va un empleado

- **Se va un empleado:** en **Mi equipo**, desactiva su cuenta ese mismo día. Pierde el acceso aunque tenga la sesión abierta. Cambia la contraseña del WiFi.
- **Se perdió o robaron un teléfono de cobro:** desactiva o cambia la contraseña de la cuenta que estaba abierta en él (al cambiarla se cierran todas sus sesiones). Ver [Recuperar el acceso](../OPERACION.md#recuperar-el-acceso).
- **Se perdió o robaron la PC:** si el disco estaba cifrado, los datos no se pueden leer. Recupera el negocio en otra PC con la copia externa y la clave en papel ([Si la PC se daña o se pierde](../OPERACION.md#6-si-la-pc-se-daña-o-se-pierde)). Anota qué pasó, cuándo y qué datos había, y avisa a soporte.
- **Alguien vio o se llevó datos sin permiso:** anótalo con fecha, qué datos y de cuántos clientes, cambia las contraseñas y consulta qué avisar a los clientes afectados.

## Lo que SysCol todavía no hace

- **Registro de quién consultó cada cliente.** SysCol registra quién vendió, cobró, compró o cerró la caja, pero no quién miró una ficha.

## Al terminar el piloto

El dueño elige y se deja por escrito:

- ☐ **Sigue usando SysCol:** todo queda en su PC como está.
- ☐ **No sigue:** se le entrega una copia cifrada (con su clave en papel) por si la quiere, y en la PC se borra SysCol con sus datos y copias (`docker compose down -v` en la carpeta de SysCol, borrar la carpeta y la copia externa). Soporte confirma que no quedó ninguna copia en sus equipos.

## Lista para el día 14

- [ ] Cada persona usó su propia cuenta; las cuentas de quien se fue están desactivadas.
- [ ] PC con contraseña y disco cifrado.
- [ ] Clave de las copias solo en papel, con el dueño.
- [ ] Clientes con WhatsApp marcado dieron su consentimiento.
- [ ] Ningún dato salió del colmado sin permiso; la otra PC del día 14 quedó borrada.
- [ ] La hoja de fallos y las fotos no tienen datos de clientes.
