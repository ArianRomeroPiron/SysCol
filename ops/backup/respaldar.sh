#!/bin/sh
# Hace una copia cifrada de la base, conserva las últimas N y copia una a la carpeta externa.
set -eu
. /ops/comun.sh
KEEP="${BACKUP_CONSERVAR:-14}"
stamp=$(date +%Y-%m-%d_%H%M%S)
tmp="$DIR/.syscol-$stamp.tmp"
out="$DIR/syscol-$stamp.dump.enc"
umask 077

fallo() {
  rm -f "$tmp" "$tmp.enc"
  echo "$(date '+%Y-%m-%d %H:%M:%S') $1" > "$DIR/ULTIMO_ERROR.txt"
  echo "ERROR: $1" >&2
  avisar "la copia de seguridad falló: $1"
  exit 1
}

revisar_clave || fallo "falta BACKUP_PASSPHRASE o es muy corta"
pg_dump -Fc -f "$tmp" || fallo "pg_dump no pudo leer la base"
[ -s "$tmp" ] || fallo "la copia quedó vacía"
pg_restore --list "$tmp" > /dev/null || fallo "la copia no se puede leer"
cifrar "$tmp" "$tmp.enc" || fallo "no se pudo cifrar la copia"
rm -f "$tmp"
mv "$tmp.enc" "$out"
conservar "$DIR" "$KEEP"

if [ -n "${BACKUP_OFFSITE_DIR:-}" ]; then
  # Si la USB o el disco no está conectado, Docker crea una carpeta vacía en el mismo equipo: se detecta con esta marca.
  [ -f /offsite/.syscol-destino ] ||
    fallo "la carpeta externa no está conectada (falta el archivo .syscol-destino)"
  name=$(basename "$out")
  { cp "$out" "/offsite/.$name.tmp" && mv "/offsite/.$name.tmp" "/offsite/$name"; } ||
    fallo "la copia local está bien, pero no se pudo guardar en la carpeta externa"
  conservar /offsite "$KEEP"
fi

rm -f "$DIR/ULTIMO_ERROR.txt"
date +%s > "$DIR/.ultimo_ok"
echo "Copia lista: $out ($(du -h "$out" | cut -f1))"
