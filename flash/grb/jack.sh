#!/bin/bash

set -e
set -x

GBR2NGC_FLAGS="--feed 3 --spindle-speed 9000 --zsafe=0.1 --inches --no-comment --uppercase"

GBR2NGC_EXTREMES=$(/home/ramiro/code/gbr2ngc/src/gbr2ngc ${GBR2NGC_FLAGS} --find-extremes $1)
EXTREMES=(${GBR2NGC_EXTREMES//,/ })
OFFSET_X=${EXTREMES[2]}
OFFSET_Y=${EXTREMES[4]}

/home/ramiro/code/gbr2ngc/src/gbr2ngc ${GBR2NGC_FLAGS} --offset-x=${OFFSET_X} --offset-y=${OFFSET_Y} --scale-x=-1 $1 --zcut=-0.02 -o /tmp/x2.gcode
/home/ramiro/code/gbr2ngc/src/gbr2ngc ${GBR2NGC_FLAGS} --offset-x=${OFFSET_X} --offset-y=${OFFSET_Y} --scale-x=-1 $2 --zcut=-0.1 --drill -o /tmp/x3.gcode
