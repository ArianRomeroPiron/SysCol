# Piloto de dos semanas en un colmado

Objetivo: comprobar con un colmado real, durante 14 días de ventas, que SysCol se puede usar todos los días sin ayuda, que no pierde datos y que las cuentas (existencias, caja y fiao) cuadran. Al final se decide con [criterios medibles](5-criterios-de-salida.md) si está listo para venderse.

| Documento | Para quién | Cuándo |
|---|---|---|
| [1. Lista de instalación](1-instalacion.md) | Quien instala | El día antes de empezar |
| [2. Copias y restauración](2-copias-y-restauracion.md) | Quien instala | Antes del día 1, día 7 y día 14 |
| [3. Guía del cajero](3-guia-cajero.md) | Cajeros (imprimir y pegar junto a la caja) | Todos los días |
| [4. Hoja de fallos](4-hoja-de-fallos.md) | Dueño y cajeros (imprimir 2 o 3 copias) | Cada vez que algo sale mal |
| [5. Criterios de salida](5-criterios-de-salida.md) | Dueño y equipo de SysCol | Día 14 |
| [6. Datos de los clientes](6-datos-de-clientes.md) | Dueño y quien instala | Antes de instalar y al terminar |

## Personas

- **Dueño del colmado:** decide, registra productos y compras, cierra la caja si el cajero no puede y firma el acuerdo del piloto.
- **Cajero(s):** venden, cobran fiao y abren y cierran su turno.
- **Soporte (equipo de SysCol):** instala, hace las pruebas de copias, visita o llama en las revisiones y corrige fallos. Anota aquí un nombre y un teléfono: ______________________

## Antes de empezar (día 0)

1. Hablar con el dueño de [los datos de los clientes](6-datos-de-clientes.md) y dejar por escrito el acuerdo del piloto: qué se prueba, quién puede ver los datos, qué pasa al terminar y que el piloto no tiene costo.
2. Instalar con la [lista de instalación](1-instalacion.md).
3. Hacer la [primera prueba de copia y simulacro](2-copias-y-restauracion.md#antes-del-día-1-con-datos-de-prueba).
4. Cargar productos y clientes de fiao reales. Contar el efectivo de la gaveta y las existencias de 10 productos que se vendan mucho (se usarán para comparar el día 7 y el 14).
5. Practicar 15 minutos con cada cajero usando la [guía del cajero](3-guia-cajero.md): una venta en efectivo, una a fiao, un abono, una salida de caja y un cierre.
6. Dejar a mano un **cuaderno de respaldo** (plan B) para anotar ventas si SysCol no funciona.

## Cada día (días 1 a 14)

- El cajero abre la caja al empezar y la cierra al terminar su turno, contando el efectivo.
- Cualquier problema, por pequeño que sea, se anota en la [hoja de fallos](4-hoja-de-fallos.md) en el momento.
- Si SysCol no responde durante más de 5 minutos: se vende en el cuaderno, se anota el fallo y se llama a soporte. Al volver, se registran en SysCol las ventas del cuaderno (y se marca en la hoja cuántas fueron).
- El dueño mira una vez al día el estado de las copias en la PC (ver [Copias](2-copias-y-restauracion.md#cada-día-30-segundos)).

## Revisiones

| Día | Qué se revisa | Duración |
|---|---|---|
| 3 | Hoja de fallos, dudas de los cajeros, que las copias se estén haciendo y que llegan a la carpeta externa. Corregir lo que bloquea. | 30 min |
| 7 | Todo lo del día 3, más: simulacro de restauración con datos reales, conteo de los 10 productos frente a SysCol, revisión de los cierres de caja de la semana. | 1 hora |
| 14 | Simulacro final y restauración completa en otra PC, conteo de productos, revisión de la hoja de fallos y de los cierres, entrevista corta con el dueño y los cajeros, y decisión con los [criterios de salida](5-criterios-de-salida.md). | 2 horas |

En cada revisión se anota en la hoja de fallos qué se corrigió y con qué versión de SysCol (por ejemplo el número del PR o del commit).

## Si algo grave pasa

- **Se apagó la PC o se fue la luz:** encenderla e iniciar sesión; SysCol arranca solo en uno o dos minutos. Si no, llamar a soporte.
- **Los teléfonos no entran pero la PC sí:** revisar que estén en el WiFi del colmado (no en el de invitados) y que la dirección sea la de la PC.
- **Se dañó o se perdió la PC:** seguir [Si la PC se daña o se pierde](../OPERACION.md#6-si-la-pc-se-daña-o-se-pierde). Mientras tanto, cuaderno.
- **Se perdió un teléfono o un empleado dejó de trabajar:** ver [Datos de los clientes](6-datos-de-clientes.md#si-se-pierde-un-equipo-o-se-va-un-empleado).
- **Alguien olvidó su contraseña:** [Recuperar el acceso](../OPERACION.md#recuperar-el-acceso).

## Al terminar

Sea cual sea la decisión, el dueño elige qué pasa con sus datos (ver [Al terminar el piloto](6-datos-de-clientes.md#al-terminar-el-piloto)). Si sigue usando SysCol, sus datos se quedan en su PC tal como están.
