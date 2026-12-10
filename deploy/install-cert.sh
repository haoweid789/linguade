#!/bin/sh
# 把 lego 签发的证书装进 nginx 挂载目录，并重建前端容器。
# 由 renew-cert.sh 的 deploy-hook 调用，也可手动执行。
set -eu
BASE=/opt/auto-deploy/lingguang
DOMAIN="${DOMAIN:-YOUR_SERVER_IP}"
SRC=/var/lib/lego/certificates
DST="$BASE/deploy/certs"

cp "$SRC/$DOMAIN.crt" "$DST/fullchain.pem"
cp "$SRC/$DOMAIN.key" "$DST/privkey.pem"
chmod 644 "$DST/fullchain.pem"
chmod 600 "$DST/privkey.pem"
cd "$BASE"
docker compose up -d --force-recreate frontend
