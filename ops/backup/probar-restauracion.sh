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
# Cuenta las filas de cada tabla que exista, para que sirva también con esquemas anteriores.
psql -d "$target" -At -F ': ' -c "
  SELECT 'versión del esquema', version_num FROM alembic_version" 2> /dev/null || echo "versión del esquema: desconocida"
psql -d "$target" -At -F ': ' -c "
  SELECT table_name, (xpath('/row/c/text()',
    query_to_xml(format('SELECT count(*) AS c FROM %I.%I', table_schema, table_name), false, true, '')))[1]::text
  FROM information_schema.tables
  WHERE table_schema = 'public' AND table_type = 'BASE TABLE' AND table_name <> 'alembic_version'
  ORDER BY table_name"
if [ "$(psql -d "$target" -At -c "SELECT count(*) FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'clientes' AND column_name = 'saldo'")" = 1 ]; then
  psql -d "$target" -At -F ': ' -c "SELECT 'fiao pendiente (RD\$)', coalesce(sum(saldo), 0)::text FROM clientes"
fi

if [ "$keep" = si ]; then
  echo "La base «$target» quedó guardada para revisarla."
else
  dropdb "$target"
  echo "Prueba correcta; la base de prueba se eliminó."
fi
