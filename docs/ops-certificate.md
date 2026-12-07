# Lingguang 证书与 HTTPS 运维手册（IP 短期证书）

> 状态（2026-11-06）：`https://YOUR_SERVER_IP` 已上线 Let's Encrypt **short-lived（160h）** IP 证书；HTTP 只保留 ACME 挑战并 301 到 HTTPS。证书续期由 root cron 每 6 小时驱动。

## 当前证书事实（实测）

- 签发时间：2026-11-06 21:19（北京时间）；到期：2026-11-13 13:18（北京时间）
- SAN：`IP Address:YOUR_SERVER_IP`（IP 证书必须使用 `shortlived` profile）
- Issuer：`Let's Encrypt CN=YE1`；fullchain 共 4 张证书
- 外部验证：`curl https://YOUR_SERVER_IP/`（不加 `-k`）`ssl_verify_result=0`；Chromium 默认信任链可正常登录
- 证书文件：`/var/lib/lego/certificates/YOUR_SERVER_IP.crt` / `.key`
- 运行位置：`deploy/certs/fullchain.pem` / `privkey.pem`，只读挂载到容器 `/etc/nginx/certs`

## 架构

- 签发客户端：`lego v5.6.0`（`/usr/local/bin/lego`）
- 账户：`/var/lib/lego`（`YOUR_EMAIL`）
- 挑战路径：**http-01 webroot**
- **挂载必须精确到 challenge 目录**：
  ```yaml
  # docker-compose.yml
  - ./deploy/webroot/.well-known/acme-challenge:/usr/share/nginx/html/.well-known/acme-challenge:ro
  ```
  2026-11-06 初次失败的根本原因就是挂载了 `./deploy/webroot` 整个目录，容器里多出一层 `.well-known`，ACME 请求 404，lego 无法完成验证。
- Nginx（`deploy/nginx.conf`）：
  - `80`：`/.well-known/acme-challenge/` 明文回源（不能先 301），其余 `301` 到 `https://$host$request_uri`
  - `443`：应用 + `/api` 反代（带 `X-Forwarded-Proto`）+ 与 HTTP 相同的 CSP/nosniff/Referrer-Policy/X-Frame-Options
  - `/sw.js` 与页面 `no-cache`，避免回访用户卡旧外壳
  - **HSTS 暂未开启**（IP 证书 + 6 天短期，等域名备案后再加）

## 续期自动化（已启用）

lego v5.6.0 **没有 `renew` 子命令**，续期就是再跑一次 `lego run`（到期前 2 天才真正续）：

1. `deploy/renew-cert.sh`：调用 `lego run --renew-days 2`，`--deploy-hook` 指向 `install-cert.sh`
2. `deploy/install-cert.sh`：复制新证书到 `deploy/certs`，`docker compose up -d --force-recreate frontend`
3. root crontab（已装）：
   ```
   0 */6 * * * /opt/auto-deploy/lingguang/deploy/renew-cert.sh >> /var/log/lego-renew.log 2>&1
   ```
4. 日志：`/var/log/lego-renew.log`；非到期运行会记录 `Skip renewal: ...` 并退出 0

> 失败报警尚未配置：建议在阿里云监控为 `https://YOUR_SERVER_IP` 加证书到期/可用性告警（到期前 3 天）。

## 手动重签

```bash
# 1) 确认容器在跑、challenge 目录能通过外网访问
cd /opt/auto-deploy/lingguang
docker compose ps
echo test > deploy/webroot/.well-known/acme-challenge/probe.txt
curl -s http://YOUR_SERVER_IP/.well-known/acme-challenge/probe.txt   # 应回显 test
rm -f deploy/webroot/.well-known/acme-challenge/probe.txt

# 2) 签发/续期（lego 会自动复用 /var/lib/lego 的账户）
/usr/local/bin/lego run --accept-tos --email YOUR_EMAIL --path /var/lib/lego \
  --profile shortlived --domains YOUR_SERVER_IP --renew-days 2 \
  --http --http.webroot /opt/auto-deploy/lingguang/deploy/webroot \
  --deploy-hook /opt/auto-deploy/lingguang/deploy/install-cert.sh

# 3) 验证
curl -I https://YOUR_SERVER_IP/
```

Let's Encrypt 对 IP 的失败授权有限额（约 5 次/小时）；失败先停手看 `lego` 输出，不要连续重试。

## 域名备案后的切换

域名可解析、80 可回源后：

1. 用域名重新签发：`--domains <域名>`（去掉 IP；域名证书默认 90 天，可不再用 `shortlived`）
2. 用 `deploy/nginx.https.conf` 模板生成域名版配置（保留 CSP/安全头/ACME 路由），替换 `deploy/nginx.conf`
3. 证书换到 `deploy/certs`，重启 frontend；确认 HTTPS 正常后再加 HSTS
4. 更新 `renew-cert.sh` 的 `DOMAIN` 与 cron；`LINGUANG_COOKIE_SECURE=1` 保持不变
5. 更新 manifest / 站点地址 / README 与备案信息
