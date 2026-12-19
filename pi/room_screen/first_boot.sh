#!/usr/bin/env bash
# Installs the room screen on the first boot of a card made by prepare_card.ps1.
# cloud-init runs it once; it leaves a service which tries again until the
# installation succeeds (no network yet, for instance), then restarts the Pi.
set -euo pipefail

src=$(dirname "$(readlink -f "$0")")
done_file=/var/lib/room-screen-installed
log=$src/installation.log

if [[ ${1:-} != --run ]]; then
    cat >/etc/systemd/system/room-screen-setup.service <<UNIT
[Unit]
Description=Room screen: installation on first boot
Wants=network-online.target
After=network-online.target
ConditionPathExists=!$done_file
StartLimitIntervalSec=0

[Service]
Type=oneshot
ExecStart=/usr/bin/bash $src/first_boot.sh --run
Restart=on-failure
RestartSec=60

[Install]
WantedBy=multi-user.target
UNIT
    systemctl daemon-reload
    systemctl enable room-screen-setup.service
    # --no-block: cloud-init must not wait for a service which waits for it.
    systemctl start --no-block room-screen-setup.service
    exit 0
fi

# The log stays on the boot partition, readable from Windows.
url=$(tr -d '\r\n' <"$src/address.txt" 2>/dev/null || true)
export DEBIAN_FRONTEND=noninteractive
echo "--- $(date)" >>"$log"
bash "$src/install.sh" "$url" 2>&1 | tee -a "$log"
touch "$done_file"
echo "Installation terminée : redémarrage." | tee -a "$log"
systemctl reboot
