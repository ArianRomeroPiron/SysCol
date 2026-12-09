# Funciones compartidas por los scripts de copias de seguridad.
DIR=/backups

cifrar() { openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:BACKUP_PASSPHRASE -in "$1" -out "$2" 2> /dev/null; }
descifrar() { openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:BACKUP_PASSPHRASE -in "$1" -out "$2" 2> /dev/null; }

avisar() {
  # Aviso opcional por webhook (por ejemplo un tema de ntfy.sh); no incluye datos de clientes.
  if [ -n "${BACKUP_ALERT_URL:-}" ]; then
    wget -q -T 20 -O /dev/null --post-data "SysCol: $1" "$BACKUP_ALERT_URL" || echo "No se pudo enviar el aviso" >&2
  fi
}

revisar_clave() {
  if [ -z "${BACKUP_PASSPHRASE:-}" ] || [ "${#BACKUP_PASSPHRASE}" -lt 16 ]; then
    echo "BACKUP_PASSPHRASE debe tener al menos 16 caracteres" >&2
    return 1
  fi
}

ultima_copia() { ls -1 "$DIR"/syscol-*.dump.enc 2>/dev/null | sort | tail -n 1; }

# Deja solo las últimas $2 copias en la carpeta $1.
conservar() { ls -1 "$1"/syscol-*.dump.enc 2>/dev/null | sort -r | tail -n +"$(($2 + 1))" | xargs -r rm -f; }
