#!/usr/bin/env bash
# Called via SSH with a unique run directory and the expected source checksum.
set -euo pipefail
umask 077
[[ "$1" =~ ^[0-9a-f]{40}-[0-9]+-[0-9]+$ && "$2" =~ ^[0-9a-f]{64}$ ]]
root="$HOME/shadowbyte"
test -s "$root/.env"
cd "$root/releases/$1"
printf '%s  source.zip\n' "$2" | sha256sum --check -
unzip -q source.zip
ln -s "$root/.env" .env
# Keep volume names stable even though each release lives in its own directory.
compose=(docker compose -p shadowbyte -f docker-compose.yml -f compose.https.yml)
"${compose[@]}" config --quiet
"${compose[@]}" build api
"${compose[@]}" build web
"${compose[@]}" up -d --wait --wait-timeout 300
"${compose[@]}" exec -T web wget -qO- http://127.0.0.1/api/ready
ln -s "$PWD" "$root/.current-$1"
mv -Tf "$root/.current-$1" "$root/current"
