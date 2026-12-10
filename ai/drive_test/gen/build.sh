#!/bin/sh
# Regenerate the drive_test symbol library, footprints and schematic.
# The board is not touched: bring schematic changes into it with KiCad's
# "Update PCB from Schematic". build_pcb.sh makes a new board from scratch.
# Runs under the KiCad 10 AppImage (kicad-python, kicad-cli), which sets
# KICAD10_SYMBOL_DIR and KICAD10_FOOTPRINT_DIR to its stock libraries.
set -e
GEN=$(dirname "$(readlink -f "$0")")
PRJ=$(dirname "$GEN")

kicad-python "$GEN/make_lib.py" "$PRJ/drive_test.kicad_sym"
kicad-python "$GEN/make_fp.py" "$PRJ/drive_test.pretty"
kicad-python "$GEN/design.py"
