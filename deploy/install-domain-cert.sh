#!/bin/sh
# 把域名证书装进 nginx 挂载目录并热重载（不中断现有连接）
set -eu
BASE=/opt/auto-deploy/lingguang
DOMAIN=deutschweg.asia
SRC=/var/lib/lego/certificates
DST="$BASE/deploy/certs"

cp "$SRC/$DOMAIN.crt" "$DST/domain-fullchain.pem"
cp "$SRC/$DOMAIN.key" "$DST/domain-privkey.pem"
chmod 644 "$DST/domain-fullchain.pem"
chmod 600 "$DST/domain-privkey.pem"
cd "$BASE"
docker compose exec -T frontend nginx -s reload