#!/bin/sh
# Regenerate the drive_test library, footprints, schematic and PCB.
# Runs under the KiCad 10 AppImage (kicad-python, kicad-cli), which sets
# KICAD10_SYMBOL_DIR and KICAD10_FOOTPRINT_DIR to its stock libraries.
set -e
GEN=$(dirname "$(readlink -f "$0")")
PRJ=$(dirname "$GEN")
NET=$(mktemp --suffix=.net)
trap 'rm -f "$NET"' EXIT

kicad-python "$GEN/make_lib.py" "$PRJ/drive_test.kicad_sym"
kicad-python "$GEN/make_fp.py" "$PRJ/drive_test.pretty"
kicad-python "$GEN/design.py"
kicad-cli sch export netlist --format kicadsexpr -o "$NET" "$PRJ/drive_test.kicad_sch"
kicad-python "$GEN/make_pcb.py" "$NET" "$PRJ/drive_test.kicad_pcb"
kicad-python "$GEN/route.py" "$PRJ/drive_test.kicad_pcb" "$PRJ/drive_test.kicad_pcb"
