#!/usr/bin/env bash
# Give the app its https address. Run as root on the server; safe to run again.
# Needs nginx and certbot, and the domain must already point here.
set -euo pipefail

domain=ghost.inmufa.com
here="$(cd "$(dirname "$0")" && pwd)"
sites=/etc/nginx/conf.d
site="$sites/ghost.conf"

reload() { nginx -t && systemctl reload nginx; }

mkdir -p /var/www/certbot
cp "$here/ghost-http.conf" "$sites/"
reload

if [[ ! -e "/etc/letsencrypt/live/$domain/fullchain.pem" ]]; then
    certbot certonly --webroot -w /var/www/certbot -d "$domain" \
        --deploy-hook "systemctl reload nginx"
fi

before="$(mktemp)"
trap 'rm -f "$before"' EXIT
[[ -e "$site" ]] && cp "$site" "$before"
cp "$here/ghost.conf" "$site"
if ! reload; then
    if [[ -s "$before" ]]; then cp "$before" "$site"; else rm -f "$site"; fi
    echo "nginx refused the new site, the old one is back." >&2
    exit 1
fi
echo "https://$domain is set up."
