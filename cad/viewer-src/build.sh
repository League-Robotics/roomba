#!/usr/bin/env bash
# Build the 3D viewer pages (viewer/bin_bottom.html, bin_fit_test.html, bin_lego.html,
# plate_frame.html)
# the garage way: http://robot-garage.home/cad-design-projects/3d-viewer
# pieces.scad gives one STL per part; pack.py packs them into template.html.
set -euo pipefail
cd "$(dirname "$0")"
out=../../viewer; mkdir -p "$out"
openscad=$(command -v openscad || echo /Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD)

pieces() {
  case $1 in
    bin_bottom)   echo "shell fit_test standoffs arduino caster screws pi_board pi_ports pi_header pi_chips latch original" ;;
    bin_fit_test) echo "fit_test screws latch" ;;
    bin_lego)     echo "shell rivets lego_plate screws latch" ;;
    plate_frame)  echo "frame_left frame_middle frame_right link_pins faceplate button_panel buttons grommet screws channel serial_plug cable panels_three panel_middle panel_side_front panel_side_rear" ;;
  esac
}
src() { case $1 in plate_frame) echo pieces_frame.scad ;; *) echo pieces.scad ;; esac; }

for v in bin_bottom bin_fit_test bin_lego plate_frame; do
  dir=stl/$v; rm -rf "$dir"; mkdir -p "$dir"
  for p in $(pieces $v); do
    log=$("$openscad" --backend=manifold -D 'part="none"' -D "piece=\"$p\"" \
          --export-format binstl -o "$dir/$p.stl" "$(src $v)" 2>&1) \
      || { echo "FAILED: $v/$p" >&2; echo "$log" >&2; exit 1; }
    if grep -qE 'WARNING|ERROR' <<< "$log"; then
      echo "FAILED (warnings): $v/$p" >&2; grep -E 'WARNING|ERROR' <<< "$log" >&2; exit 1
    fi
  done
  uv run -q --with numpy python pack.py "$dir" "$v" template.html "$out/$v.html"
done
# the print files: each part prints as it stands
rm -f ../print/plate_frame.stl
for p in left middle right; do
  "$openscad" --backend=manifold -D "part=\"$p\"" --export-format binstl -o "../print/plate_frame_$p.stl" ../scad/plate_frame.scad 2>/dev/null
done
