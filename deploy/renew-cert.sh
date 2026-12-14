#!/bin/sh
# Let's Encrypt IP 短期证书续期（cron 每 6 小时调用一次）
# 证书约 6 天有效；lego 在到期前 2 天才真正续期，其余运行直接退出。
set -eu
BASE="${BASE:-/opt/auto-deploy/linguade/current}"
DOMAIN="${DOMAIN:-YOUR_SERVER_IP}"
ACME_EMAIL="${ACME_EMAIL:-YOUR_EMAIL}"
LOG=/var/log/lego-renew.log

docker run --rm \
  -v /var/lib/lego:/data \
  -v "$BASE/deploy/webroot:/webroot" \
  goacme/lego:v5.6.0 run \
  --accept-tos --email "$ACME_EMAIL" --path /data \
  --profile shortlived --domains "$DOMAIN" --renew-days 2 \
  --http --http.webroot /webroot >>"$LOG" 2>&1

sh "$BASE/deploy/install-cert.sh"