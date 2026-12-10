#!/bin/sh
# Let's Encrypt IP 短期证书续期（cron 每 6 小时调用一次）
# 证书约 6 天有效；lego 在到期前 2 天才会真正续期，其余运行直接退出。
set -eu
BASE=/opt/auto-deploy/lingguang
DOMAIN="${DOMAIN:-YOUR_SERVER_IP}"
LEGO=/usr/local/bin/lego
LOG=/var/log/lego-renew.log

"$LEGO" run \
  --accept-tos --email "${ACME_EMAIL:-YOUR_EMAIL}" --path /var/lib/lego \
  --profile shortlived --domains "$DOMAIN" --renew-days 2 \
  --http --http.webroot "$BASE/deploy/webroot" \
  --deploy-hook "$BASE/deploy/install-cert.sh" >>"$LOG" 2>&1
