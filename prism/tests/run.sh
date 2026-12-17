#!/bin/sh
# Host-side checks for the Prism mode-change patch (no ZPU/ISE needed).
set -e
cd "$(dirname "$0")"
FW=../../Firmware
B=$(mktemp -d)
cp $FW/*.h "$B"/
sed 's/VIDEOIF->osd_bg/sim_osd_bg/g; s/VIDEOIF->settings/sim_settings/g; s/VIDEOIF->/TESTIF./g' \
  $FW/reblanker.c > "$B"/reblanker.c
sed -i '1i #include "portdefs.h"\nextern VideoInterface_TypeDef TESTIF; extern uint32_t sim_osd_bg, sim_settings;' "$B"/reblanker.c
echo "== compile check (main firmware sources touched by the patch)"
for f in reblanker.c settings-main.c menu.c screen_advanced.c; do
  gcc -fsyntax-only -std=gnu99 -Wall -Werror=implicit-function-declaration -Wno-unused-parameter \
      -DMODULE_main -include stddef.h -I$FW $FW/$f
done
echo "ok"
echo "== mode-change simulation"
gcc -std=gnu99 -w -DMODULE_main -include stddef.h -I"$B" -o "$B"/sim sim_modechange.c "$B"/reblanker.c
"$B"/sim
