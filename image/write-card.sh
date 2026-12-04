#!/usr/bin/env bash
# image/write-card.sh: write a robot's image (from build-image.sh) to an SD card.
#
# Usage:
#   image/write-card.sh --detect                                 list cards, no writes
#   image/write-card.sh minotaur -d /dev/diskN --confirm /dev/diskN
#
# Writes build/<name>.img. Pass a path ending in .img instead of a name to
# write some other image. Everything on the card is erased.
#
# Safety: the target must be an external disk no bigger than --max-gb
# (default 130), and --confirm must repeat -d exactly. The write needs sudo;
# with no terminal, a macOS password dialog asks (image/askpass.sh).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

usage() { awk 'NR==1 && /^#!/ {next} /^#/ {sub(/^# ?/, ""); print; next} {exit}' "$0"; exit 0; }

TARGET=""; DEVICE=""; CONFIRM=""; MAX_GB=130; DETECT=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    -d) DEVICE="$2"; shift 2 ;;
    --confirm) CONFIRM="$2"; shift 2 ;;
    --max-gb) MAX_GB="$2"; shift 2 ;;
    --detect) DETECT=1; shift ;;
    -h|--help) usage ;;
    -*) die "Unknown option: $1 (use -h)" ;;
    *) TARGET="$1"; shift ;;
  esac
done

dev_bytes()    { diskutil info "$1" 2>/dev/null | sed -n 's/.*(\([0-9][0-9]*\) Bytes.*/\1/p' | head -1; }
dev_location() { diskutil info "$1" 2>/dev/null | awk -F: '/Device Location/{gsub(/^[ \t]+/,"",$2); print $2; exit}'; }
dev_name()     { diskutil info "$1" 2>/dev/null | awk -F: '/Device \/ Media Name/{gsub(/^[ \t]+/,"",$2); print $2; exit}'; }
gb()           { awk -v b="$1" 'BEGIN{ printf "%.1f", b/1000000000 }'; }
fits()         { awk -v b="$1" -v m="$MAX_GB" 'BEGIN{exit !(b > 1000000000 && b <= m*1000000000)}'; }

if (( DETECT )); then
  note "External physical disks (PICK=YES: external, 1-${MAX_GB} GB):"
  printf "  %-12s %-10s %-5s %s\n" DEVICE SIZE PICK "MEDIA NAME"
  found=0
  while read -r dev; do
    [[ -n "$dev" ]] || continue; found=1
    b="$(dev_bytes "$dev")"; b="${b:-0}"
    pick=no; [[ "$(dev_location "$dev")" == External ]] && fits "$b" && pick=YES
    printf "  %-12s %-10s %-5s %s\n" "$dev" "$(gb "$b") GB" "$pick" "$(dev_name "$dev")"
  done < <(diskutil list external physical 2>/dev/null | grep -oE '^/dev/disk[0-9]+')
  (( found )) || echo "  (none attached)"
  exit 0
fi

[[ -n "$TARGET" ]] || die "Missing robot name or .img path (use -h)."
if [[ "$TARGET" == *.img ]]; then IMG="$TARGET"; else IMG="${BUILD_DIR}/${TARGET}.img"; fi
[[ -f "$IMG" ]] || die "No image at $IMG. Run image/build-image.sh ${TARGET} first."

[[ -n "$DEVICE" ]] || die "Missing -d /dev/diskN (run --detect first)."
[[ "$DEVICE" =~ ^/dev/disk[0-9]+$ ]] || die "-d must be a whole disk like /dev/disk5."
[[ "$CONFIRM" == "$DEVICE" ]] || die "--confirm must repeat -d exactly (got '${CONFIRM}')."
[[ "$(dev_location "$DEVICE")" == External ]] || die "$DEVICE is not an external disk. Refusing."
BYTES="$(dev_bytes "$DEVICE")"; BYTES="${BYTES:-0}"
fits "$BYTES" || die "$DEVICE is $(gb "$BYTES") GB, outside 1-${MAX_GB} GB. Refusing (use --max-gb)."
IMG_BYTES="$(stat -f %z "$IMG")"
(( IMG_BYTES <= BYTES )) || die "Image is bigger than the card."

RAW="${DEVICE/\/dev\/disk//dev/rdisk}"
cat <<EOF

  Image : ${IMG}  ($(gb "$IMG_BYTES") GB)
  Card  : ${DEVICE}  $(gb "$BYTES") GB  "$(dev_name "$DEVICE")"
  EVERYTHING ON ${DEVICE} WILL BE ERASED.

EOF

if [[ ! -t 0 && -z "${SUDO_ASKPASS:-}" ]]; then export SUDO_ASKPASS="${HERE}/askpass.sh"; fi
SUDO=(sudo); [[ -t 0 ]] || SUDO=(sudo -A)

note "Unmounting ${DEVICE} ..."
diskutil unmountDisk "$DEVICE" >/dev/null
note "Writing (a few minutes; Ctrl-T shows progress) ..."
"${SUDO[@]}" dd if="$IMG" of="$RAW" bs=4m
sync
note "Ejecting ${DEVICE} ..."
diskutil eject "$DEVICE" >/dev/null 2>&1 || true

NAME="$(basename "$IMG" .img)"
cat <<EOF

Done. Put the card in the Pi and power it on. First boot takes 2-3 minutes
(it expands the filesystem and reboots). Then:

  ssh jtl@${NAME}.home
  cd ansible && ansible ${NAME} -m ping && ansible-playbook playbooks/site.yml --limit ${NAME}
EOF
