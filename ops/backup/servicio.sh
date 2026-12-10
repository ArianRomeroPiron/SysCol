#!/bin/sh
# Ejecuta respaldar.sh a cada hora de BACKUP_HORA (hora dominicana), por ejemplo "23:00" o "13:00,18:00,23:00".
# Al arrancar hace una copia si no hay una correcta de las últimas 24 horas: así se comprueba la configuración.
set -u
. /ops/comun.sh
HORAS=$(echo "${BACKUP_HORA:-23:00}" | tr -d ' ' | tr ',' ' ')
for h in $HORAS; do
  case "$h" in [0-2][0-9]:[0-5][0-9]) ;; *) echo "BACKUP_HORA debe tener formato HH:MM o HH:MM,HH:MM" >&2; exit 1 ;; esac
done
[ -n "$HORAS" ] || { echo "BACKUP_HORA está vacío" >&2; exit 1; }
echo "Copias a las $HORAS; se conservan ${BACKUP_CONSERVAR:-14}."

last=$(cat "$DIR/.ultimo_ok" 2>/dev/null || echo 0)
[ $(($(date +%s) - last)) -gt 86400 ] && /ops/respaldar.sh

while true; do
  now=$(date +%H:%M)
  slot="$(date +%Y-%m-%d) $now"
  for h in $HORAS; do
    if [ "$now" = "$h" ] && [ "$(cat "$DIR/.ultimo_dia" 2>/dev/null)" != "$slot" ]; then
      echo "$slot" > "$DIR/.ultimo_dia"
      /ops/respaldar.sh || true # el error queda en ULTIMO_ERROR.txt y en el aviso
    fi
  done
  sleep 30
done
