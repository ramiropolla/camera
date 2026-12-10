#!/bin/sh
# Make drive_test.kicad_pcb from scratch: placement (make_pcb.py) and the
# critical copper (route.py). This overwrites the board, routing included.
set -e
GEN=$(dirname "$(readlink -f "$0")")
PRJ=$(dirname "$GEN")
NET=$(mktemp --suffix=.net)
trap 'rm -f "$NET"' EXIT

kicad-cli sch export netlist --format kicadsexpr -o "$NET" "$PRJ/drive_test.kicad_sch"
kicad-python "$GEN/make_pcb.py" "$NET" "$PRJ/drive_test.kicad_pcb"
kicad-python "$GEN/route.py" "$PRJ/drive_test.kicad_pcb" "$PRJ/drive_test.kicad_pcb"
