#!/usr/bin/env bash
# Build the firmware on a Mac, in Docker: ./build.sh [build_firmware.py arguments]
# Default: the full image for the HuskyLens. Result in dist/.
set -euo pipefail
cd "$(dirname "$0")"
docker build -q --platform linux/amd64 -t huskylens-build docker >/dev/null
docker run --rm --pull=never --platform linux/amd64 -v "$PWD":/huskylens-work huskylens-build \
  python3 tools/build_firmware.py "${@:-full --board huskylens-sen0305}"
