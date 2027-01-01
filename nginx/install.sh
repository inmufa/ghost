#!/usr/bin/env bash
# Show the app at its https address. Run as root on the server, from a copy of
# this folder. Safe to run again; "install.sh undo" puts back what was there.
set -euo pipefail

domain=ghost.inmufa.com
here="$(cd "$(dirname "$0")" && pwd)"
site="/etc/nginx/sites-available/$domain.conf"
link="/etc/nginx/sites-enabled/$domain.conf"
pages=/var/www/ghost
sshd=/etc/ssh/sshd_config.d/70-ghost-tunnel.conf
kept=/var/backups/ghost-site
before="$kept/$domain.conf"

fail() { echo "$1" >&2; exit 1; }
reload() { nginx -t && systemctl reload nginx; }
reload_ssh() { sshd -t && systemctl reload ssh; }

put_back() {
    cp "$before" "$site"
    rm -f "$sshd"
    reload && reload_ssh
}

[[ "$(id -u)" == 0 ]] || fail "Run it as root."

if [[ "${1:-}" == undo ]]; then
    [[ -e "$before" ]] || fail "Nothing to undo: no earlier site is kept."
    put_back
    rm -rf "$pages" "$kept"
    echo "The earlier site is back."
    exit 0
fi

[[ -e "$site" ]] || fail "$site is missing."
[[ -e "/etc/letsencrypt/live/$domain/fullchain.pem" ]] || fail "No certificate for $domain."

# Only the very first run keeps a copy, so undo always goes back to the start.
mkdir -p "$kept" "$pages"
[[ -e "$before" ]] || cp -p "$site" "$before"

install -m 644 "$here/asleep.html" "$pages/asleep.html"
install -m 644 "$here/$domain.conf" "$site"
install -m 644 "$here/sshd-ghost-tunnel.conf" "$sshd"
ln -sfn "$site" "$link"
if ! { reload && reload_ssh; }; then
    put_back
    fail "The server refused the new files, the earlier ones are back."
fi
echo "https://$domain is set up."
