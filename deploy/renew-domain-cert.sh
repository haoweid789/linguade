#!/bin/sh
# Let's Encrypt 域名证书续期（cron 每 6 小时调用一次）
# 默认 90 天有效；lego 在到期前 30 天才会真正续期，其余运行直接退出。
set -eu
BASE=/opt/auto-deploy/lingguang
DOMAIN=deutschweg.asia
LEGO=/usr/local/bin/lego
LOG=/var/log/lego-renew.log

"$LEGO" run \
  --accept-tos --email "${ACME_EMAIL:-YOUR_EMAIL}" --path /var/lib/lego \
  --domains "$DOMAIN" --domains "www.$DOMAIN" --renew-days 30 \
  --http --http.webroot "$BASE/deploy/webroot" \
  --deploy-hook "$BASE/deploy/install-domain-cert.sh" >>"$LOG" 2>&1