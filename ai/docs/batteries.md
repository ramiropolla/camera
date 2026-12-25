# 14500 batteries and their connection to the board

Searched 2026-12-25, nothing tested. Prices and ratings are from shop pages,
not measurements. The chosen connection is a wired cell with an XH plug (see
`decisions.md`).

## Cells

Current cell: LUFEIS 800 mAh, 51 × 14 mm, 2 A, SM-2P pigtail.

| Cell (protected unless noted) | Ends | Size (mm) | Max current | Price / stock |
|---|---|---|---|---|
| [Keeppower P1450C3, 1100 mAh](https://www.nkon.nl/en/keeppower-14500-1100mah-protected-3-7v.html) | button top | 51.3 × 14.2 or 52.1 × 14.4 (page contradicts itself) | 2 A | €5.45, in stock (NKON) |
| [Keeppower 1300 mAh, USB-C](https://www.nkon.nl/novat/2x-keeppower-14500-1300mah-protected-2a-usb-c.html) | ? | ? | 2 A | €9.95 for 2, pre-order (NKON) |
| [Keeppower 800 mAh](https://www.akkuteile.de/en/keeppower-14500-800mah-3-7v-li-ion-battery-protected_12002_1006) | button top | 52 × 14.3 | 1.6 A | not shown (Akkuteile) |
| [XTAR 800 mAh](https://xtardirect.com/products/battery-14500-800mah) | ? | ? | 2.25 A | ~$15 for 2 (US price, search result only) |
| [Keeppower P1450C2, 1000 mAh](https://www.nkon.nl/en/rechargeable/keeppower-14500-1000mah-protected-1a.html) | button top | 51.3 × 14.2 | 1 A at NKON, 4 A at Illumn | €3.45, expected 2026-12-28 (NKON) |
| [AMZZN 1000 mAh](https://www.amazon.fr/AMZZN-1000mah-Batterie-t%C3%A9l%C3%A9commande-ding%C3%A9nierie/dp/B0CY87LDGP), protection not confirmed | JST-2P plug, type not stated | 50 × 14 | "10C" or "15C", not credible | €11.99 for 2 (Amazon.fr) |
| [BatterySpace 750 mAh](https://www.batteryspace.com/li-ion-14500-rechargeable-cell-3-7v-750mah-2-77wh-1-0a-rate-flat-top-pcb-protected-with-wire---un38-3-passed.aspx) | wire leads | ? | 1 A | US shop |

- With wires: start with the LUFEIS. Second source: AMZZN, if it turns out to
  have a protection board.
- With metal ends: Keeppower P1450C3, if the slot takes its length.
- The solenoid alone can draw ~2 A at 4.2 V without PWM (see `todo.md`), so a
  2 A cell has no margin for the motor on top. The protection trip currents
  are not stated.
- SM-2P alternatives found are generic RC-car packs, mostly 500 mAh, with no
  confirmed current rating or protection.
- Metal-ended cells need a Li-ion charger that takes 14500. They must never go
  into an unmodified camera (4.2 V per cell).

## Battery lead with an XH plug

- Board side: S2B-XH-A, side entry, 3 A, 7.4 mm wide, 11.5 mm deep, 6.1 mm
  high. Put it at the board end nearest the cell's wires, facing outward, and
  allow ~5 mm beyond it for the wires to bend. Check for a dividing wall
  between the two slots.
- Lead side: XHP-2 housing with SXH-001T-P0.6 contacts (AWG 22–28; AWG 22 is
  best at 2 A).
- "JST-2P" in shop listings can mean PH (2.0 mm, 2 A), XH, RCY or SM. If it
  isn't XH, cut the plug off and crimp an XHP-2.
- Cut one wire at a time and insulate it: the cell is always live.
- Polarity is not standardised. Mark + on the silkscreen and check every
  finished plug with a multimeter.
- The cut-off plug with a mating XH end makes an adapter for the supplied
  charger.
- On a board that also has 2-pin XH camera connectors, the battery can be
  plugged into the wrong one. S3B-XH-A with an empty middle pin avoids that.

## Camera wires on the final board

- Soldering is the leading option: six pads at 2 mm pitch take ~12 × 3 mm. Add
  a strain-relief hole per wire.
- Wire: AWG 24 for the solenoid, AWG 26 for the motor, AWG 28 for the film
  sensor. UL10064 FEP is about half as thick as silicone (UL3239):
  0.72–0.80 mm against ~1.55 mm at AWG 24, 0.60–0.70 against ~1.4 mm at
  AWG 26, ~0.50 mm at AWG 28. It is stiffer.
- Where to buy it: AliExpress is the likeliest for short lengths (no listing
  checked). [DigiKey](https://www.digikey.at/en/products/detail/cnc-tech/10064-24-1-0500-004-1-TS/28220534)
  lists 152 m spools. LCSC only showed pre-crimped AWG 32.
- Keep silicone wire for the battery lead: FEP is probably too thin for the XH
  contact's insulation crimp.
- Small connectors are limited by the solenoid's ~2 A peak. Per pin: PH 2 A;
  ZH, GH, PicoBlade and SH 1 A.
- To keep the board removable: short soldered wires to a wire-to-wire
  connector in the space left by the original electronics, or an 8-pin GH
  with two pins per solenoid wire (~13 mm wide).

## Plug-in PCB (alternative, not pursued)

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
