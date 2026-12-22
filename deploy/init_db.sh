#!/usr/bin/env bash
# 建库、建账号、导入结构（幂等）。库名/账号/密码取自 backend/.env 的 DATABASE_URL。
# 用法：sudo bash deploy/init_db.sh [--app-dir /opt/xiaoxin]
#       root 有密码时：MYSQL_ROOT_PASSWORD=xxx sudo -E bash deploy/init_db.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --app-dir) APP_DIR="$(cd "${2:-}" && pwd)"; shift 2 ;;
    *) echo "未知参数：$1"; exit 1 ;;
  esac
done

ENV_FILE="$APP_DIR/backend/.env"
[[ -f "$ENV_FILE" ]] || { echo "缺少 $ENV_FILE，请先跑 deploy.sh 或手工创建"; exit 1; }

read -r DB_USER DB_PASS DB_HOST DB_PORT DB_NAME < <(
  python3 - "$ENV_FILE" <<'PY'
import sys, urllib.parse as u
from pathlib import Path
line = next(l for l in Path(sys.argv[1]).read_text().splitlines() if l.startswith("DATABASE_URL="))
url = u.urlparse(line.split("=", 1)[1].split("?", 1)[0])
print(url.username or "", u.unquote(url.password or ""), url.hostname or "127.0.0.1",
      url.port or 3306, (url.path or "/new_media_platform").lstrip("/"))
PY
)

echo "目标：${DB_HOST}:${DB_PORT}/${DB_NAME}  账号：${DB_USER}"

if [[ -n "${MYSQL_ROOT_PASSWORD:-}" ]]; then
  MYSQL=(mysql -h "$DB_HOST" -P "$DB_PORT" -u root "-p${MYSQL_ROOT_PASSWORD}")
else
  MYSQL=(mysql -h "$DB_HOST" -P "$DB_PORT" -u root)  # Ubuntu 默认 root 走 socket 免密
fi

"${MYSQL[@]}" -e "SELECT 1" >/dev/null || {
  echo "无法以 root 连接 MySQL。请确认 mysql-server 已安装，或改用 MYSQL_ROOT_PASSWORD=... 运行"; exit 1;
}

"${MYSQL[@]}" <<SQL
CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` DEFAULT CHARSET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER IF NOT EXISTS '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASS}';
ALTER USER '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASS}';
GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'localhost';
FLUSH PRIVILEGES;
SQL

"${MYSQL[@]}" "$DB_NAME" < "$APP_DIR/backend/database/schema.sql"
"${MYSQL[@]}" "$DB_NAME" < "$APP_DIR/backend/database/init_data.sql"

"${MYSQL[@]}" -N -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='${DB_NAME}'" \
  | sed 's/^/已建表数量：/'
echo "数据库初始化完成。用 backend/.env 里的账号可直接连：mysql -u ${DB_USER} -p ${DB_NAME}"
