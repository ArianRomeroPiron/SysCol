#!/bin/sh
# Prueba del programador de copias (servicio.sh) con un reloj simulado; corre en el equipo, sin Docker.
# sh ops/backup/probar-programador.sh
set -u
T=$(mktemp -d); mkdir -p $T/ops $T/backups
sed -e "s#/ops/#$T/ops/#g" -e "s#sleep 30#exit 0#" "$(dirname "$0")/servicio.sh" > $T/ops/servicio.sh
echo "DIR=$T/backups" > $T/ops/comun.sh
printf '#!/bin/sh\necho copia >> %s/hechas\n' $T > $T/ops/respaldar.sh; chmod +x $T/ops/*.sh
date +%s > $T/backups/.ultimo_ok
run() { mkdir -p $T/bin; printf '#!/bin/sh\ncase "$1" in +%%H:%%M) echo %s;; +%%Y-%%m-%%d) echo 2026-12-10;; *) /usr/bin/date "$@";; esac\n' "$1" > $T/bin/date; chmod +x $T/bin/date; PATH=$T/bin:$PATH BACKUP_HORA="$2" sh $T/ops/servicio.sh; }
run 13:00 "13:00, 18:00,23:00" >/dev/null; run 13:00 "13:00,18:00,23:00" >/dev/null; run 18:00 "13:00,18:00,23:00" >/dev/null; run 15:00 "13:00,18:00" >/dev/null
n=$(wc -l < $T/hechas)
[ "$n" = 2 ] || { echo "FALLO: se esperaban 2 copias y hubo $n"; exit 1; }
for mala in "25:99" "13:00;18:00" "1pm"; do
  if run 13:00 "$mala" 2>/dev/null; then echo "FALLO: aceptó BACKUP_HORA=$mala"; exit 1; fi
done
rm -rf "$T"
echo "Programador OK: una copia por hora indicada y rechaza horas mal escritas."
