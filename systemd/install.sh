#!/usr/bin/env bash
# Install and start the bot; pass "watcher" to add the team-chat watcher.
# Safe to run again.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
target="$HOME/.config/systemd/user"
mkdir -p "$target"

units=(ghost-bot.service)
[[ "${1:-}" == "watcher" ]] && units+=(ghost-watcher.service)

for unit in "${units[@]}"; do
    cp "$here/$unit" "$target/"
done

systemctl --user daemon-reload
for unit in "${units[@]}"; do
    systemctl --user enable --now "$unit"
done

loginctl show-user "$USER" -p Linger | grep -q "Linger=yes" \
    || echo "Linger is off: run 'loginctl enable-linger $USER' so the units start at boot."
systemctl --user --no-pager status ghost-bot.service | sed -n '1,4p'
