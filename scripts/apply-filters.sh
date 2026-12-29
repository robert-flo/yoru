#!/usr/bin/env bash
# Genera las listas derivadas definidas en scripts/lists.json.
#
# IMPORTANTE: las listas base (curated.m3u8, curated_epg.xml.gz,
# curated_no_epg.m3u8, curated_no_epg_epg.xml.gz) son de solo lectura.
# Se reciben como vienen de los workflows y este script no las modifica:
# solo las lee y escribe ficheros nuevos (my_*.m3u8 / my_*_epg.xml.gz).
#
# Para anadir o cambiar listas, edita scripts/lists.json (no hace falta tocar codigo).
set -euo pipefail

if [ ! -f scripts/lists.json ]; then
  echo "No scripts/lists.json found; nothing to build."
  exit 0
fi

python3 scripts/build_lists.py --out-dir .

