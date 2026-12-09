#!/bin/sh
# Ejecuta respaldar.sh una vez al día a BACKUP_HORA (hora dominicana).
# Al arrancar hace una copia si no hay una correcta de las últimas 24 horas: así se comprueba la configuración.
set -u
. /ops/comun.sh
HORA="${BACKUP_HORA:-23:00}"
case "$HORA" in [0-2][0-9]:[0-5][0-9]) ;; *) echo "BACKUP_HORA debe tener formato HH:MM" >&2; exit 1 ;; esac
echo "Copias diarias a las $HORA; se conservan ${BACKUP_CONSERVAR:-14}."

last=$(cat "$DIR/.ultimo_ok" 2>/dev/null || echo 0)
[ $(($(date +%s) - last)) -gt 86400 ] && /ops/respaldar.sh

while true; do
  today=$(date +%Y-%m-%d)
  if [ "$(date +%H:%M)" = "$HORA" ] && [ "$(cat "$DIR/.ultimo_dia" 2>/dev/null)" != "$today" ]; then
    echo "$today" > "$DIR/.ultimo_dia"
    /ops/respaldar.sh || true # el error queda en ULTIMO_ERROR.txt y en el aviso
  fi
  sleep 30
done
