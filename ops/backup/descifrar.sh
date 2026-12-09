#!/bin/sh
# Descifra una copia a /backups/restaurar.dump para una restauración real (ver docs/OPERACION.md).
set -eu
. /ops/comun.sh
file="${1:-$(ultima_copia)}"
[ -n "$file" ] && [ -f "$file" ] || { echo "No encontré copias en $DIR" >&2; exit 1; }
revisar_clave
umask 077
descifrar "$file" "$DIR/restaurar.dump" || { rm -f "$DIR/restaurar.dump"; echo "Clave incorrecta o archivo dañado" >&2; exit 1; }
pg_restore --list "$DIR/restaurar.dump" > /dev/null
echo "Listo: $DIR/restaurar.dump (sin cifrar; bórralo al terminar)"
