#!/usr/bin/env bash
# Serve the 3D viewer and pictures on http://127.0.0.1:8776/. Idempotent.
cd "$(dirname "$0")/.." || exit 1
url=http://127.0.0.1:8776/viewer/bin_bottom.html
if ! curl -sf -o /dev/null "$url"; then
  # only these are linked in: the repo root holds .env and SD images
  root=build/www; mkdir -p "$root"
  ln -sfn "$PWD/viewer" "$root/viewer"; ln -sfn "$PWD/cad" "$root/cad"
  ln -sfn "$PWD/docs/interface-hat" "$root/interface-hat"
  ln -sfn "$PWD/docs/pi-hat" "$root/pi-hat"
  ln -sfn "$PWD/docs/gateway-board" "$root/gateway-board"
  nohup python3 -m http.server 8776 --bind 127.0.0.1 --directory "$root" > /dev/null 2>&1 &
  disown; sleep 1
fi
curl -sf -o /dev/null "$url" && echo "$url"
