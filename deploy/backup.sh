#!/bin/sh
# 每日热备 SQLite；保留 7 天。备份内含 LLM Key 与密码哈希，目录/文件权限收到 700/600。
# 品牌改名迁移期：目录/容器/数据库优先用 lingguang，找不到时回退旧 ling* 名称。
set -eu
DIR=${APP_DIR:-/opt/auto-deploy/lingguang}
if [ ! -d "$DIR" ] && [ -d /opt/auto-deploy/linguade ]; then
  DIR=/opt/auto-deploy/linguade
fi
mkdir -p "$DIR/data/backup"
chmod 700 "$DIR/data/backup"
STAMP=$(date +%Y%m%d-%H%M%S)
C=${BACKEND_CONTAINER:-$(docker ps --format '{{.Names}}' | grep -E 'backend' | head -1)}
if [ -z "${C:-}" ]; then
  echo "backup failed: backend container not found" >&2
  exit 1
fi
DB=/data/lingguang.db
if ! docker exec "$C" test -f "$DB"; then
  DB=/data/linguade.db
fi
FILE="/data/backup/lingguang-$STAMP.db"
docker exec "$C" python -c "import sqlite3,sys; s=sqlite3.connect('$DB'); d=sqlite3.connect('$FILE'); s.backup(d); r=d.execute('PRAGMA integrity_check').fetchone()[0]; d.close(); s.close(); sys.exit(0 if r=='ok' else 1)"
chmod 600 "$DIR/data/backup/lingguang-$STAMP.db"
find "$DIR/data/backup" -name 'lingguang-*.db' -mtime +7 -delete
echo "$(date '+%F %T') backup ok: $FILE ($(du -h "$DIR/data/backup/lingguang-$STAMP.db" | cut -f1))"
