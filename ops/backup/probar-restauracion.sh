#!/bin/sh
# Restaura una copia en una base NUEVA y muestra un resumen. Nunca toca la base en uso.
# Uso: probar-restauracion.sh [archivo.dump.enc] [--conservar] [--base nombre]
set -eu
. /ops/comun.sh
file=""
keep=no
target="syscol_prueba_$(date +%Y%m%d_%H%M%S)"
while [ $# -gt 0 ]; do
  case "$1" in
    --conservar) keep=si ;;
    --base) target="$2"; shift ;;
    *) file="$1" ;;
  esac
  shift
done
live="${PGDATABASE:-syscol}"
if [ "$target" = "$live" ] || [ "$target" = syscol ] || [ "$target" = postgres ]; then
  echo "Me niego a restaurar sobre «$target»: usa una base nueva." >&2
  exit 2
fi
case "$target" in *[!a-z0-9_]*) echo "Nombre de base no válido: $target" >&2; exit 2 ;; esac
[ -n "$file" ] || file=$(ultima_copia)
[ -n "$file" ] && [ -f "$file" ] || { echo "No encontré copias en $DIR" >&2; exit 1; }
revisar_clave

tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
echo "Copia: $file"
descifrar "$file" "$tmp" || { echo "No se pudo descifrar: clave incorrecta o archivo dañado" >&2; exit 1; }
pg_restore --list "$tmp" > /dev/null
# createdb falla si la base ya existe: nunca se escribe sobre una base existente.
createdb "$target"
pg_restore --no-owner --exit-on-error -d "$target" "$tmp"

echo "Restaurada en la base nueva «$target»:"
psql -d "$target" -At -F ': ' -c "
  SELECT 'versión del esquema', version_num FROM alembic_version
  UNION ALL SELECT 'colmados', count(*)::text FROM colmados
  UNION ALL SELECT 'productos', count(*)::text FROM productos
  UNION ALL SELECT 'clientes', count(*)::text FROM clientes
  UNION ALL SELECT 'ventas', count(*)::text FROM ventas
  UNION ALL SELECT 'fiao pendiente (RD\$)', coalesce(sum(saldo), 0)::text FROM clientes"

if [ "$keep" = si ]; then
  echo "La base «$target» quedó guardada para revisarla."
else
  dropdb "$target"
  echo "Prueba correcta; la base de prueba se eliminó."
fi
