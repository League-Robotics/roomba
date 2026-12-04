# image/common.sh: shared settings for build-image.sh and write-card.sh.
# Sourced, not run.

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${HERE}/.." && pwd)"
BUILD_DIR="${BUILD_DIR:-${REPO}/build}"

# The garage network repo holds the secrets (.env, from `dotconfig load`) and
# the fleet `ansible` public key. HOME_NETWORK_REPO overrides where it is.
HOME_NET="${HOME_NETWORK_REPO:-$(cd "${REPO}/../../home-projects/busboom-home-network" 2>/dev/null && pwd || true)}"

# Robot Garage Wi-Fi (busboom-home-network subnets/robot-garage).
WIFI_SSID="Robot_Garage"
WIFI_COUNTRY="US"
NET_PREFIX=23
NET_GW="192.168.4.1"
NET_DNS="192.168.4.1"
NET_SEARCH="home"
TIMEZONE="America/Los_Angeles"

# Raspberry Pi OS Lite, 64-bit. The "latest" URL redirects to the dated file.
RPIOS_LATEST_URL="https://downloads.raspberrypi.com/raspios_lite_arm64_latest"
IMAGE_CACHE="${IMAGE_CACHE:-${HOME}/Downloads}"

die()  { echo "ERROR: $*" >&2; exit 1; }
note() { echo "==> $*"; }

[[ "$(uname -s)" == "Darwin" ]] || die "macOS only (uses diskutil)."

# Look a robot up in the Ansible inventory; sets ROBOT_IP and ROBOT_MODEL.
robot_lookup() {
  local name="$1" vars
  command -v ansible-inventory >/dev/null || die "ansible-inventory not found (install Ansible)."
  vars="$(cd "${REPO}/ansible" && ansible-inventory --host "$name" 2>/dev/null)" \
    || die "'$name' is not in ansible/inventory/hosts.ini."
  ROBOT_IP="$(jq -r '.ansible_host // empty' <<<"$vars")"
  ROBOT_MODEL="$(jq -r '.pi_model // empty' <<<"$vars")"
  [[ -n "$ROBOT_IP" ]]    || die "No ansible_host for $name in the inventory."
  [[ -n "$ROBOT_MODEL" ]] || die "No pi_model in ansible/inventory/host_vars/${name}.yml."
}

# Read KEY from the environment, else literally (no shell evaluation) from the
# home-network .env. Prints the value; empty if not found.
secret() {
  local key="$1" v="${!1:-}"
  if [[ -z "$v" && -n "$HOME_NET" && -f "${HOME_NET}/.env" ]]; then
    v="$(grep -E "^(export[[:space:]]+)?${key}=" "${HOME_NET}/.env" | tail -1 || true)"
    v="${v#*=}"
    case "$v" in \'*\') v="${v:1:${#v}-2}" ;; \"*\") v="${v:1:${#v}-2}" ;; esac
  fi
  printf '%s' "$v"
}
