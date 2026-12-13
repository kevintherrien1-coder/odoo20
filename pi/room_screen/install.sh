#!/usr/bin/env bash
# Turns a fresh Raspberry Pi OS Lite (64-bit) into a room screen.
# Usage: sudo bash install.sh [https://site]
# With the address of the Odoo site, the screen shows a code to pair it there.
# A full page address is shown as it is.
# Can be run again to update; an existing ecran.txt is kept unless an address
# is given.
set -euo pipefail

src=$(dirname "$(readlink -f "$0")")
dest=/opt/ofunero-screen
config=/boot/firmware/ecran.txt
url=${1:-}

if [[ $EUID -ne 0 ]]; then
    echo "Lancez avec sudo : sudo bash install.sh" >&2
    exit 1
fi
if [[ $(systemctl get-default) == graphical.target ]]; then
    echo "Ce script vise Raspberry Pi OS Lite (sans bureau)." >&2
    exit 1
fi
if [[ -n $url && ! $url =~ ^https?:// ]]; then
    echo "L'adresse doit commencer par https://" >&2
    exit 1
fi

# Odoo gets its captures from Chromium; grim takes one by hand, on the Pi.
apt-get update
apt-get install -y --no-install-recommends \
    cage chromium python3-websocket fonts-dejavu-core sudo grim

id ecran >/dev/null 2>&1 || useradd --create-home --shell /usr/sbin/nologin ecran
usermod --append --groups video,render,input ecran

install -d "$dest"
install -m 755 "$src/kiosk.sh" "$src/watcher.py" "$dest/"
install -m 644 "$src/waiting.html" "$dest/"
install -m 644 "$src/room-screen-kiosk.service" "$src/room-screen-watcher.service" \
    /etc/systemd/system/

cat >/etc/pam.d/room-screen <<'EOF'
auth     required pam_unix.so nullok
account  required pam_unix.so
session  required pam_unix.so
session  required pam_systemd.so
EOF

# "Redémarrer" in Odoo: the watcher may restart the device, and nothing else.
echo 'ecran ALL=(root) NOPASSWD: /usr/bin/systemctl reboot' >/etc/sudoers.d/room-screen
chmod 440 /etc/sudoers.d/room-screen

# A screen has no use for a mouse, and cage draws a cursor in the middle of it as
# soon as a pointer exists (some keyboard receivers count as one).
cat >/etc/udev/rules.d/99-room-screen-no-pointer.rules <<'EOF'
SUBSYSTEM=="input", ENV{ID_INPUT_MOUSE}=="1", ENV{LIBINPUT_IGNORE_DEVICE}="1"
SUBSYSTEM=="input", ENV{ID_INPUT_POINTINGSTICK}=="1", ENV{LIBINPUT_IGNORE_DEVICE}="1"
EOF
# Some devices still pass for a pointer (the HDMI remote control of the Pi can):
# an empty cursor theme leaves nothing to draw, whatever they are.
cursors=$dest/cursors/default/cursors
install -d "$cursors"
python3 - "$cursors/default" <<'EOF'
import struct
import sys

# One transparent pixel in the Xcursor format: file header, table of contents,
# then the image.
IMAGE, SIZE = 0xfffd0002, 24
with open(sys.argv[1], 'wb') as cursor:
    cursor.write(struct.pack('<4sIII', b'Xcur', 16, 0x10000, 1))
    cursor.write(struct.pack('<III', IMAGE, SIZE, 28))
    cursor.write(struct.pack('<9I', 36, IMAGE, SIZE, 1, 1, 1, 0, 0, 0))
    cursor.write(struct.pack('<I', 0))
EOF
for name in left_ptr arrow pointer hand1 hand2 text xterm wait watch progress left_ptr_watch; do
    ln -sf default "$cursors/$name"
done

# The hardware watchdog of the Pi restarts a frozen system.
mkdir -p /etc/systemd/system.conf.d
cat >/etc/systemd/system.conf.d/zz-room-screen-watchdog.conf <<'EOF'
[Manager]
RuntimeWatchdogSec=15s
RebootWatchdogSec=2min
EOF

if [[ -n $url || ! -e $config ]]; then
    cat >"$config" <<EOF
# Adresse du site Odoo (ex. https://monsalon.example) : l'écran affiche alors un
# code à entrer dans Odoo. Une adresse complète de page est affichée telle quelle.
# Une seule adresse, sur sa propre ligne, sans # devant.
$url
EOF
fi

systemctl daemon-reload
systemctl disable getty@tty1.service
systemctl enable room-screen-kiosk.service room-screen-watcher.service

echo
echo "Installation terminée. Redémarrez : sudo reboot"
