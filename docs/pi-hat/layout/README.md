# Laying out the two boards

Source: `../schematic.py` (nets), `place.py` (rules and starting places), `placed.json` (where parts ended up), `routes.json` (tracks and joining pins). Everything else is made from these.

| Step | Command |
|---|---|
| Move small parts to cut crossings, route each try | `python3 anneal.py 14 40 3,8 out/<folder>` (the folder holds a `placed.json` and its `pads.json`) |
| Pads for the router | `./kpy.sh boards.py pads` |
| Route, tidy, keep the neatest | `python3 route.py 400 45`, then copy `out/routes.json` to `routes.json` |
| Write `../kicad/top.kicad_pcb` and `lower.kicad_pcb` | `./kpy.sh boards.py final` (overwrites hand edits) |
| Check the saved boards | `uv run --with shapely --with numpy python check.py` |
| Drawing; spacer data for the 3D model | `python3 page.py`; `uv run --with shapely python parts3d.py`, then `cad/viewer-src/build.sh pi_hat` |

`check.py` reads the KiCad files back: spacing, every net joined across both boards, pins in line, voltage lost in the copper.
KiCad's own check reports nets as unconnected where they join through the other board; that is expected.
J6 (Qwiic) stays put: its opening must face the board's edge.
