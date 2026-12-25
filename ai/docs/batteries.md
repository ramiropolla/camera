# 14500 batteries and plug-in contacts

Searched 2026-12-25. Nothing here is decided or tested. Prices and ratings are
from shop pages, not measurements.

## Cells

Current cell: LUFEIS 800 mAh, 51 × 14 mm, 2 A, SM-2P pigtail.

| Cell (protected) | Ends | Size (mm) | Max current | Price / stock |
|---|---|---|---|---|
| [Keeppower P1450C3, 1100 mAh](https://www.nkon.nl/en/keeppower-14500-1100mah-protected-3-7v.html) | button top | 51.3 × 14.2 or 52.1 × 14.4 (page contradicts itself) | 2 A | €5.45, in stock (NKON) |
| [Keeppower 1300 mAh, USB-C](https://www.nkon.nl/novat/2x-keeppower-14500-1300mah-protected-2a-usb-c.html) | ? | ? | 2 A | €9.95 for 2, pre-order (NKON) |
| [Keeppower 800 mAh](https://www.akkuteile.de/en/keeppower-14500-800mah-3-7v-li-ion-battery-protected_12002_1006) | button top | 52 × 14.3 | 1.6 A | not shown (Akkuteile) |
| [XTAR 800 mAh](https://xtardirect.com/products/battery-14500-800mah) | ? | ? | 2.25 A | ~$15 for 2 (US price, search result only) |
| [Keeppower P1450C2, 1000 mAh](https://www.nkon.nl/en/rechargeable/keeppower-14500-1000mah-protected-1a.html) | button top | 51.3 × 14.2 | 1 A at NKON, 4 A at Illumn | €3.45, expected 2026-12-28 (NKON) |
| [BatterySpace 750 mAh](https://www.batteryspace.com/li-ion-14500-rechargeable-cell-3-7v-750mah-2-77wh-1-0a-rate-flat-top-pcb-protected-with-wire---un38-3-passed.aspx) | wire leads | ? | 1 A | US shop |

- Best candidate: Keeppower P1450C3, if the slot takes its length.
- The solenoid alone can draw ~2 A at 4.2 V without PWM (see `todo.md`), so a
  2 A cell has no margin for the motor on top. The protection trip currents
  are not stated.
- SM-2P alternatives found are generic RC-car packs, mostly 500 mAh, with no
  confirmed current rating or protection.
- Metal-ended cells need a Li-ion charger that takes 14500. They must never go
  into an unmodified camera (4.2 V per cell).

## Plug-in PCB (idea)

The board sits in its AA slot like a battery and connects through the holder's
contacts.

- **End caps:** two 14 mm round PCBs, 1.0 mm thick, ENIG, bare centre pad with
  vias to the inner side. The main board's tabs solder into plated slots near
  the disc edge and take the spring force.
- **Positive end:** soldered brass nub, ~5 mm across and 1 mm high, for
  recessed contacts. The negative end stays flat.
- **Length:** 50 mm overall, so ~47 mm for the main board.
- **Power path:** the slots are assumed to be in series (check per camera), so
  the board's slot touches only one pole of the cell. Joining the camera's
  battery + and − wires, with the original electronics disconnected, brings
  the other pole to the board's far end.
- **Hazard:** with that link, two ordinary batteries in the holder are a dead
  short. Put a fuse in the link and label the holder.
- **Reverse polarity:** the board or the cell can go in backwards, so the board
  needs protection, e.g. a low-resistance P-channel MOSFET.
- **Camera wires:** motor, solenoid and film sensor still need six wires, e.g.
  one 6-pin connector on the side.
- **Voltage drop:** the current crosses four holder contacts. Every 50 mΩ
  costs 0.1 V at 2 A.
