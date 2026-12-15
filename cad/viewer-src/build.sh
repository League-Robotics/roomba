#!/usr/bin/env bash
# Build the 3D viewer pages (viewer/bin_bottom.html, bin_fit_test.html, bin_lego.html)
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
  esac
}

for v in bin_bottom bin_fit_test bin_lego; do
  dir=stl/$v; rm -rf "$dir"; mkdir -p "$dir"
  for p in $(pieces $v); do
    log=$("$openscad" --backend=manifold -D 'part="none"' -D "piece=\"$p\"" \
          --export-format binstl -o "$dir/$p.stl" pieces.scad 2>&1) \
      || { echo "FAILED: $v/$p" >&2; echo "$log" >&2; exit 1; }
    if grep -qE 'WARNING|ERROR' <<< "$log"; then
      echo "FAILED (warnings): $v/$p" >&2; grep -E 'WARNING|ERROR' <<< "$log" >&2; exit 1
    fi
  done
  uv run -q --with numpy python pack.py "$dir" "$v" template.html "$out/$v.html"
done
