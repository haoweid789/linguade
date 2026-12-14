#!/bin/sh
# 把 lego 签发的 IP 证书装进 nginx 挂载目录，并重建前端容器。
set -eu
BASE="${BASE:-/opt/auto-deploy/linguade/current}"
DOMAIN="${DOMAIN:-YOUR_SERVER_IP}"
SRC=/var/lib/lego/certificates
DST="$BASE/deploy/certs"

cp "$SRC/$DOMAIN.crt" "$DST/fullchain.pem"
cp "$SRC/$DOMAIN.key" "$DST/privkey.pem"
chmod 644 "$DST/fullchain.pem"
chmod 600 "$DST/privkey.pem"
cd "$BASE"
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d --force-recreate frontend