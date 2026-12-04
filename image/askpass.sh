#!/bin/sh
# sudo askpass helper: a macOS password dialog, for runs with no terminal
# (image/write-card.sh sets SUDO_ASKPASS to this when stdin is not a TTY).
exec osascript -e 'text returned of (display dialog "sudo needs your Mac password to write the Raspberry Pi SD card image (roomba image/write-card.sh)." default answer "" with hidden answer with title "Flash Pi card" buttons {"Cancel","OK"} default button "OK")'
