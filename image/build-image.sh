#!/usr/bin/env bash
# image/build-image.sh: make a ready-to-boot SD card image for one Roomba Pi.
#
# Takes the stock Raspberry Pi OS Lite (64-bit) image and writes cloud-init
# files onto its boot partition, so the Pi comes up on first boot with:
#
#   - hostname <name> (the Pi's machine name, a Norse god)
#   - Wi-Fi on Robot_Garage at the Pi's static address, plus the robot's
#     monster-name address as a second address (both from the inventory);
#     the Ethernet port uses DHCP
#   - SSH on, password logins allowed
#   - user DEFAULT_USER (jtl) with DEFAULT_PASSWORD (the shared school login),
#     plus Eric's key; in sudo (asks for the password) and dialout (serial)
#   - user `ansible`, key only (the garage fleet key), passwordless sudo
#
# The result is build/<name>.img. Write it with image/write-card.sh, or with
# any other card writer. No sudo, no card needed.
#
# Usage:
#   image/build-image.sh kjarr                  build build/kjarr.img
#   image/build-image.sh kjarr --render-only D  write the cloud-init files to D only
#   image/build-image.sh kjarr -m FILE.img.xz   use this base image
#
# Name, addresses and model come from ansible/inventory. Secrets come from the
# environment, this repo's .env (`dotconfig load`), or busboom-home-network's
# .env: DEFAULT_USER and DEFAULT_PASSWORD (falls back to jtl and
# PI_JTL_PASSWORD), ROBOT_GARAGE_WIFI_PASSWORD.
#
# The image holds the Wi-Fi password in clear text and a hash of the user's
# password: build/ is gitignored, keep it that way.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

usage() { awk 'NR==1 && /^#!/ {next} /^#/ {sub(/^# ?/, ""); print; next} {exit}' "$0"; exit 0; }

NAME=""; BASE_IMAGE=""; RENDER_DIR=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    -m) BASE_IMAGE="$2"; shift 2 ;;
    --render-only) RENDER_DIR="$2"; shift 2 ;;
    -h|--help) usage ;;
    -*) die "Unknown option: $1 (use -h)" ;;
    *) [[ -z "$NAME" ]] || die "Only one Pi name, please."; NAME="$1"; shift ;;
  esac
done
[[ -n "$NAME" ]] || die "Missing Pi name (use -h)."
echo "$NAME" | grep -qE '^[a-z][a-z0-9-]*$' || die "Invalid hostname: $NAME"

pi_lookup "$NAME"
case "$PI_MODEL" in
  3|3b|3b+|4|4b|5|zero2w) ;;   # all arm64
  *) die "pi_model '$PI_MODEL' is not a 64-bit Pi this image supports." ;;
esac

WIFI_PSK="$(secret ROBOT_GARAGE_WIFI_PASSWORD)"
USER_NAME="$(secret DEFAULT_USER)"; USER_NAME="${USER_NAME:-jtl}"
USER_PASSWORD="$(secret DEFAULT_PASSWORD)"; USER_PASSWORD="${USER_PASSWORD:-$(secret PI_JTL_PASSWORD)}"
[[ -n "$WIFI_PSK" ]]     || die "ROBOT_GARAGE_WIFI_PASSWORD not set (dotconfig load, in busboom-home-network)."
[[ -n "$USER_PASSWORD" ]] || die "DEFAULT_PASSWORD not set (dotconfig load)."
echo "$USER_NAME" | grep -qE '^[a-z_][a-z0-9_-]*$' || die "Invalid DEFAULT_USER: $USER_NAME"
ADDRESSES="${PI_IP}/${NET_PREFIX}"
[[ -n "$ROBOT_IP" && "$ROBOT_IP" != "$PI_IP" ]] && ADDRESSES+=", ${ROBOT_IP}/${NET_PREFIX}"

ANSIBLE_PUB="${HOME_NET}/config/keys/ansible.pub"
OPERATOR_PUB="${HOME_NET}/config/keys/eric.pub"
[[ -f "$ANSIBLE_PUB" ]]  || die "Fleet ansible key not found: $ANSIBLE_PUB"
[[ -f "$OPERATOR_PUB" ]] || die "Operator key not found: $OPERATOR_PUB"

# ── cloud-init files ──────────────────────────────────────────────────────────
# One YAML list item per key line in a .pub file (eric.pub holds several).
key_items() { grep -E '^(ssh-|ecdsa-|sk-)' "$1" | sed 's/^/      - "/; s/$/"/'; }

write_cloudinit() {
  local boot="$1" hash esc_psk
  hash="$(printf '%s' "$USER_PASSWORD" | openssl passwd -6 -stdin)"
  esc_psk="${WIFI_PSK//\\/\\\\}"; esc_psk="${esc_psk//\"/\\\"}"

  cat > "${boot}/meta-data" <<EOF
instance-id: ${NAME}-$(date +%Y%m%d%H%M%S)
local-hostname: ${NAME}
EOF

  cat > "${boot}/network-config" <<EOF
network:
  version: 2
  renderer: NetworkManager
  ethernets:
    eth0:
      dhcp4: true
      optional: true
  wifis:
    wlan0:
      dhcp4: false
      optional: true
      regulatory-domain: "${WIFI_COUNTRY}"
      access-points:
        "${WIFI_SSID}":
          password: "${esc_psk}"
      addresses: [${ADDRESSES}]
      routes:
        - to: default
          via: ${NET_GW}
      nameservers:
        addresses: [${NET_DNS}]
        search: [${NET_SEARCH}]
EOF

  cat > "${boot}/user-data" <<EOF
#cloud-config
hostname: ${NAME}
manage_etc_hosts: true
timezone: ${TIMEZONE}
keyboard:
  model: pc105
  layout: us
ssh_pwauth: true
users:
  - name: ${USER_NAME}
    gecos: "${USER_NAME}"
    shell: /bin/bash
    groups: [users, adm, dialout, audio, netdev, video, plugdev, input, gpio, spi, i2c, render, sudo]
    lock_passwd: false
    passwd: "${hash}"
    ssh_authorized_keys:
$(key_items "$OPERATOR_PUB")
  - name: ansible
    gecos: "Ansible automation account"
    shell: /bin/bash
    lock_passwd: true
    sudo: "ALL=(ALL) NOPASSWD:ALL"
    ssh_authorized_keys:
$(key_items "$ANSIBLE_PUB")
runcmd:
  - [raspi-config, nonint, do_wifi_country, ${WIFI_COUNTRY}]
  - [systemctl, enable, --now, ssh]
EOF

  # Belt and braces: Raspberry Pi OS also turns SSH on when bootfs has "ssh".
  : > "${boot}/ssh"
}

if [[ -n "$RENDER_DIR" ]]; then
  mkdir -p "$RENDER_DIR"
  write_cloudinit "$RENDER_DIR"
  note "Rendered cloud-init for ${NAME} into ${RENDER_DIR}."
  exit 0
fi

# ── Base image: -m, else the newest cached, else download the latest ──────────
if [[ -z "$BASE_IMAGE" ]]; then
  BASE_IMAGE="$(ls -t "${IMAGE_CACHE}"/*-raspios-*-arm64-lite.img.xz 2>/dev/null | head -1 || true)"
  if [[ -z "$BASE_IMAGE" ]]; then
    url="$(curl -fsSIL -o /dev/null -w '%{url_effective}' "$RPIOS_LATEST_URL")" \
      || die "Could not reach downloads.raspberrypi.com. Pass -m <image>."
    BASE_IMAGE="${IMAGE_CACHE}/$(basename "$url")"
    note "Downloading $(basename "$url") (~550 MB, cached in ${IMAGE_CACHE}) ..."
    curl -fL --retry 3 "$url" -o "${BASE_IMAGE}.partial"
    want="$(curl -fsSL "${url}.sha256" | awk '{print $1}')"
    got="$(shasum -a 256 "${BASE_IMAGE}.partial" | awk '{print $1}')"
    [[ "$want" == "$got" ]] || { rm -f "${BASE_IMAGE}.partial"; die "Checksum mismatch on download."; }
    mv "${BASE_IMAGE}.partial" "$BASE_IMAGE"
  fi
fi
[[ -f "$BASE_IMAGE" ]] || die "Base image not found: $BASE_IMAGE"
note "Base image: ${BASE_IMAGE}"

mkdir -p "$BUILD_DIR"
OUT="${BUILD_DIR}/${NAME}.img"
note "Unpacking to ${OUT} ..."
case "$BASE_IMAGE" in
  *.xz) xz -dc "$BASE_IMAGE" > "${OUT}.partial" ;;
  *)    cp "$BASE_IMAGE" "${OUT}.partial" ;;
esac

# ── Attach the image, mount its FAT boot partition, write the seed ────────────
DEV=""
cleanup() { [[ -n "$DEV" ]] && diskutil eject "$DEV" >/dev/null 2>&1 || true; }
trap cleanup EXIT

DEV="$(diskutil image attach --noMount "${OUT}.partial" \
        | awk 'NR==1{print $1}')"
[[ "$DEV" == /dev/disk* ]] || die "diskutil could not attach the image."
MNT="$(mktemp -d)"
diskutil mount -mountPoint "$MNT" "${DEV}s1" >/dev/null || die "Could not mount ${DEV}s1."
[[ -f "${MNT}/config.txt" ]] || die "${DEV}s1 does not look like a Pi boot partition."

note "Writing cloud-init seed for ${NAME} (${ADDRESSES}, Pi ${PI_MODEL}) ..."
write_cloudinit "$MNT"
sync
diskutil unmount "$MNT" >/dev/null
rmdir "$MNT"
diskutil eject "$DEV" >/dev/null; DEV=""
mv "${OUT}.partial" "$OUT"

cat <<EOF

Built ${OUT}
  pi    ${NAME}: ${PI_IP} on ${WIFI_SSID}, Raspberry Pi ${PI_MODEL}
  robot ${ROBOT_NAME:-(none)}${ROBOT_IP:+: ${ROBOT_IP}, also on this Pi}
  base  $(basename "$BASE_IMAGE")

Next: image/write-card.sh ${NAME} --detect
EOF
