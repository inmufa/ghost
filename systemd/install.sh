#!/usr/bin/env bash
# Install and start the Ghost user units. Safe to run again.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
target="$HOME/.config/systemd/user"
mkdir -p "$target"

for unit in "$here"/*.service; do
    cp "$unit" "$target/"
done

systemctl --user daemon-reload
for unit in "$here"/*.service; do
    systemctl --user enable --now "$(basename "$unit")"
done

loginctl show-user "$USER" -p Linger | grep -q "Linger=yes" \
    || echo "Linger is off: run 'loginctl enable-linger $USER' so the units start at boot."
systemctl --user --no-pager status ghost-bot.service | sed -n '1,4p'
