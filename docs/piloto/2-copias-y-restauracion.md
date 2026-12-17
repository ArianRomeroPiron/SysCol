# Copias y restauración probadas

Durante el piloto no basta con que las copias «se hagan»: hay que comprobar tres veces que **se pueden abrir y devuelven los datos correctos**. Detalle técnico: [Copias de seguridad y restauración](../OPERACION.md#copias-de-seguridad-y-restauración).

Todos los comandos se escriben en PowerShell, en la carpeta de SysCol (por ejemplo `C:\SysCol`). Empieza siempre con esta línea, que incluye la configuración de la red local; sin ella, al encender SysCol los teléfonos dejan de entrar:

```powershell
$C = "-f", "docker-compose.yml", "-f", "compose.local.yml", "-f", "compose.backup.yml"
```

## Cada día (30 segundos)

```powershell
docker compose @C ps backup
```

Debe decir `healthy`. Si dice `unhealthy`, abre `backups\ULTIMO_ERROR.txt` y anótalo en la [hoja de fallos](4-hoja-de-fallos.md). Una vez por semana mira también que en la carpeta externa (USB u OneDrive) haya copias con fecha de ayer o de hoy.

## Antes del día 1, con datos de prueba

1. Con la prueba final de la [instalación](1-instalacion.md#prueba-final-antes-de-abrir) ya hecha, fuerza una copia:

   ```powershell
   docker compose @C exec backup /ops/respaldar.sh
   ```

2. Simulacro: restaura la copia en una base nueva, muestra el resumen y la borra. Nunca toca la base en uso.

   ```powershell
   docker compose @C exec backup /ops/probar-restauracion.sh
   ```

3. Compara el resumen (colmados, productos, clientes, ventas, fiao pendiente) con lo que muestra la aplicación.
4. Comprueba que la misma copia está en la carpeta externa.
5. **Prueba la clave anotada en papel**: pide al dueño el sobre y compara la clave con `BACKUP_PASSPHRASE` en `.env`. Si no coinciden, corrige el papel ahora.

## Día 7, con datos reales

Repite los pasos 1 a 4. Esta vez el resumen debe coincidir con una semana de ventas reales.

## Día 14: restauración completa en otra PC

Es la prueba de que, si la PC del colmado se pierde, el negocio se recupera. Se hace con la copia de la **carpeta externa** (no con la de la PC del colmado) y con la **clave en papel** (no con el `.env`).

1. Pide permiso al dueño para llevar la copia a otra PC; los datos de sus clientes salen del colmado durante la prueba. Ver [Datos de los clientes](6-datos-de-clientes.md#copias-y-claves).
2. En la otra PC, instala SysCol con `ops\windows\instalar.ps1`. Antes de usarlo, cambia `BACKUP_PASSPHRASE` en el `.env` nuevo por la clave en papel.
3. Copia el archivo de la copia (`syscol-AAAA-MM-DD_HHMMSS.dump.enc`) a la carpeta `backups` y sigue [Restauración real](../OPERACION.md#5-restauración-real-si-se-perdieron-o-dañaron-los-datos), usando `$C` en cada comando.
4. Entra con la cuenta del dueño y revisa: los 10 productos contados, el saldo de 3 clientes de fiao y el último cierre de caja.
5. Mide cuánto tardó desde que se encendió la otra PC hasta poder vender.
6. **Borra todo de la otra PC**: `docker compose @C down -v` en esa carpeta (solo en la otra PC, nunca en la del colmado), borra la carpeta de SysCol y el archivo de la copia, y vacía la papelera.

## Registro de pruebas

| Fecha | Prueba | Copia usada (nombre) | ¿Abrió con la clave? | ¿Resumen coincide? | Minutos | Quién |
|---|---|---|---|---|---|---|
| | Antes del día 1 | | | | | |
| | Día 7 | | | | | |
| | Día 14, otra PC | | | | | |

Si alguna prueba falla, es un fallo **que bloquea**: no se sigue con el piloto hasta corregirlo.
