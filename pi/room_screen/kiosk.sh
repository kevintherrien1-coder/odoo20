#!/bin/sh
# Chromium alone, full screen, on the waiting page: watcher.py sends it to the
# address of ecran.txt. The DevTools port only listens on this device.
# --no-memcheck: on a Pi with little memory, the launcher of Raspberry Pi OS
# otherwise waits on a warning that nobody can close.
exec chromium \
    --no-memcheck \
    --kiosk \
    --ozone-platform=wayland \
    --user-data-dir="$HOME/.kiosk" \
    --remote-debugging-port=9222 \
    --no-first-run \
    --noerrdialogs \
    --disable-infobars \
    --disable-session-crashed-bubble \
    --disable-features=Translate \
    --password-store=basic \
    --check-for-update-interval=31536000 \
    file:///opt/ofunero-screen/waiting.html
