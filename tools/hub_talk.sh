#!/bin/bash
# Run hub_talk.py with minotaur's broker login, read from busboom-home-network's dotconfig store.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
net=${BUSBOOM_NETWORK:-$here/../../../home-projects/busboom-home-network}
line=$(cd "$net" && dotconfig load -d main -S | grep '^MQTT_MINOTAUR_PASSWORD=') || { echo "no MQTT_MINOTAUR_PASSWORD in $net" >&2; exit 1; }
pw=${line#*=}; pw=${pw#[\"\']}; pw=${pw%[\"\']}
export MQTT_MINOTAUR_PASSWORD=$pw
exec uv run --no-project --with paho-mqtt python -u "$here/hub_talk.py" "$@"
