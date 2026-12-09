#!/bin/sh
# Docker marca el servicio como «unhealthy» si la última copia falló o tiene más de 26 horas.
. /ops/comun.sh
if [ -f "$DIR/ULTIMO_ERROR.txt" ]; then cat "$DIR/ULTIMO_ERROR.txt"; exit 1; fi
last=$(cat "$DIR/.ultimo_ok" 2>/dev/null || echo 0)
[ $(($(date +%s) - last)) -le 93600 ] || { echo "No hay una copia correcta en las últimas 26 horas"; exit 1; }
