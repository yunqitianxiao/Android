#!/usr/bin/env bash
# 小新平台一键部署（Ubuntu 22.04 / 24.04，Debian 12 亦可）
# 用法：sudo bash deploy/deploy.sh --domain xx.example.com --email you@example.com
#       sudo bash deploy/deploy.sh --domain xx.example.com --no-cert   # 只开 HTTP
set -euo pipefail

DOMAIN=""
EMAIL=""
USE_CERT=1
SKIP_BUILD=0
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICE_USER="xiaoxin"

usage() {
  sed -n '2,6p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
  exit 1
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --domain) DOMAIN="${2:-}"; shift 2 ;;
    --email) EMAIL="${2:-}"; shift 2 ;;
    --app-dir) APP_DIR="$(cd "${2:-}" && pwd)"; shift 2 ;;
    --no-cert) USE_CERT=0; shift ;;
    --skip-build) SKIP_BUILD=1; shift ;;
    -h|--help) usage ;;
    *) echo "未知参数：$1"; usage ;;
  esac
done

[[ $EUID -eq 0 ]] || { echo "请用 root 或 sudo 运行"; exit 1; }
[[ -n "$DOMAIN" ]] || { echo "必须指定 --domain"; usage; }
[[ $USE_CERT -eq 1 && -z "$EMAIL" ]] && { echo "申请证书需要 --email（或加 --no-cert 跳过）"; exit 1; }

log() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }

# ---------------------------------------------------------------- 依赖
log "检查系统依赖"
export DEBIAN_FRONTEND=noninteractive
PKGS=(python3 python3-venv python3-dev build-essential nginx curl ca-certificates rsync)
[[ $USE_CERT -eq 1 ]] && PKGS+=(certbot python3-certbot-nginx)
MISSING=()
for p in "${PKGS[@]}"; do dpkg -s "$p" >/dev/null 2>&1 || MISSING+=("$p"); done
if [[ ${#MISSING[@]} -gt 0 ]]; then
  apt-get update -qq
  apt-get install -y -qq "${MISSING[@]}"
fi

NODE_OK=0
if command -v node >/dev/null 2>&1; then
  [[ "$(node -p 'process.versions.node.split(".")[0]')" -ge 18 ]] && NODE_OK=1
fi
if [[ $NODE_OK -eq 0 && $SKIP_BUILD -eq 0 ]]; then
  log "安装 Node.js 20（Vite 构建需要 ≥18）"
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y -qq nodejs
fi

# ---------------------------------------------------------------- 账号与目录
log "创建服务账号与目录"
id -u "$SERVICE_USER" >/dev/null 2>&1 || \
  useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$SERVICE_USER"
mkdir -p "$APP_DIR/backend/uploads" "$APP_DIR/web"
chown -R "$SERVICE_USER:$SERVICE_USER" "$APP_DIR"

# ---------------------------------------------------------------- Python 依赖
log "准备 Python 虚拟环境"
if [[ ! -x "$APP_DIR/.venv/bin/python" ]]; then
  python3 -m venv "$APP_DIR/.venv"
fi
"$APP_DIR/.venv/bin/pip" install -q --upgrade pip
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/backend/requirements.txt"

# ---------------------------------------------------------------- 生产配置
log "生成生产环境配置"
ENV_FILE="$APP_DIR/backend/.env"
DB_PASS=""
if [[ ! -f "$ENV_FILE" ]]; then
  DB_PASS="$(openssl rand -hex 16)"
  JWT_SECRET="$(openssl rand -hex 32)"
  FERNET_KEY="$(python3 -c 'import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())')"
  cat > "$ENV_FILE" <<EOF
DATABASE_URL=mysql+pymysql://xiaoxin:${DB_PASS}@127.0.0.1:3306/new_media_platform?charset=utf8mb4
JWT_SECRET=${JWT_SECRET}
API_KEY_ENCRYPTION_KEY=${FERNET_KEY}
CORS_ORIGINS=https://${DOMAIN}
ENVIRONMENT=production
SQL_ECHO=false
EOF
  chmod 600 "$ENV_FILE"
  echo "已生成 $ENV_FILE（数据库密码见下方汇总，请自行另存）"
else
  chmod 600 "$ENV_FILE"
  echo "检测到已有 .env，保持不变；请确认 ENVIRONMENT=production 且 CORS_ORIGINS 含 https://${DOMAIN}"
  DB_PASS="$(sed -n 's#^DATABASE_URL=.*://xiaoxin:\([^@]*\)@.*#\1#p' "$ENV_FILE" | head -1)"
fi
chown "$SERVICE_USER:$SERVICE_USER" "$ENV_FILE"

# ---------------------------------------------------------------- 数据库
log "初始化数据库"
if [[ -z "$DB_PASS" ]]; then
  echo "未能从 .env 解析数据库密码，跳过后端建库；请手工执行 deploy/init_db.sh"
else
  bash "$APP_DIR/deploy/init_db.sh" --app-dir "$APP_DIR" || \
    echo "建库未成功（可能 MySQL 未安装或 root 需要密码），请按 deploy/README.md 手工执行"
fi

# ---------------------------------------------------------------- 前端
log "构建前端产物"
install -m 0644 "$APP_DIR/小新-前端-真实后端.html" "$APP_DIR/web/index.html"
if [[ $SKIP_BUILD -eq 0 ]]; then
  ( cd "$APP_DIR/admin-web" && npm ci --no-audit --no-fund && VITE_BASE=/admin/ npm run build )
  rm -rf "$APP_DIR/web/admin"
  cp -r "$APP_DIR/admin-web/dist" "$APP_DIR/web/admin"
else
  [[ -d "$APP_DIR/web/admin" ]] || echo "已跳过构建，但 $APP_DIR/web/admin 不存在"
fi
chown -R "$SERVICE_USER:$SERVICE_USER" "$APP_DIR/web"

# ---------------------------------------------------------------- systemd
log "安装并启动服务"
for unit in xiaoxin-api xiaoxin-worker; do
  sed "s#__APP_DIR__#${APP_DIR}#g" "$APP_DIR/deploy/systemd/${unit}.service" \
    > "/etc/systemd/system/${unit}.service"
done
systemctl daemon-reload
systemctl enable --now xiaoxin-api xiaoxin-worker
systemctl restart xiaoxin-api xiaoxin-worker

# ---------------------------------------------------------------- nginx
log "配置 nginx"
render_conf() {
  local tpl="$1" dest="/etc/nginx/sites-available/xiaoxin"
  sed -e "s#__DOMAIN__#${DOMAIN}#g" -e "s#__APP_DIR__#${APP_DIR}#g" "$tpl" > "$dest"
  ln -sf "$dest" /etc/nginx/sites-enabled/xiaoxin
  rm -f /etc/nginx/sites-enabled/default
  nginx -t
  systemctl reload nginx
}

if [[ $USE_CERT -eq 0 ]]; then
  render_conf "$APP_DIR/deploy/nginx/xiaoxin-http.conf.template"
else
  # 先起 HTTP 让 certbot 完成域名校验，再切 HTTPS 配置
  render_conf "$APP_DIR/deploy/nginx/xiaoxin-http.conf.template"
  if [[ ! -f "/etc/letsencrypt/live/${DOMAIN}/fullchain.pem" ]]; then
    certbot certonly --nginx -d "$DOMAIN" --agree-tos -m "$EMAIL" --non-interactive --keep-until-expiring
  fi
  render_conf "$APP_DIR/deploy/nginx/xiaoxin-https.conf.template"
fi

# ---------------------------------------------------------------- 健康检查
log "健康检查"
sleep 2
curl -fsS -o /dev/null http://127.0.0.1:8001/api/v1/openapi.json \
  && echo "后端 127.0.0.1:8001 正常" || { echo "后端未拉起，执行：journalctl -u xiaoxin-api -n 50"; exit 1; }
systemctl is-active --quiet xiaoxin-worker && echo "Worker 运行中"
curl -fsS -o /dev/null "http://127.0.0.1/" && echo "站点首页可访问"

SCHEME="https"
[[ $USE_CERT -eq 0 ]] && SCHEME="http"
cat <<EOF

部署完成
  学生端： ${SCHEME}://${DOMAIN}/
  教师端： ${SCHEME}://${DOMAIN}/admin/
  数据库： 127.0.0.1:3306 / new_media_platform / 用户 xiaoxin
EOF
[[ -n "$DB_PASS" ]] && echo "  数据库密码：${DB_PASS}（已写入 ${ENV_FILE}，请另存备份）"
cat <<EOF

还需要人工完成：
  1. deploy/init_db.sh 若报错，按 deploy/README.md 手工建库
  2. 教师账号首次登录会被要求改初始密码
  3. 在「AI 服务配置」里填大模型密钥（仅超级管理员可见）
EOF
