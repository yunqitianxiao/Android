# 小新平台部署手册

一套命令把「学生端 H5 + 教师端管理后台 + FastAPI + MySQL + 异步 Worker」装到一台 Ubuntu 服务器上。

```
浏览器 ──HTTPS──> nginx :443
                    ├─ /            → /opt/xiaoxin/web/index.html        学生端
                    ├─ /admin/      → /opt/xiaoxin/web/admin/（Vue SPA）  教师端
                    └─ /api/        → 127.0.0.1:8001（uvicorn）
MySQL 127.0.0.1:3306
xiaoxin-api / xiaoxin-worker：systemd 常驻
```

管理端以 `VITE_BASE=/admin/` 构建，路由形如 `/admin/login`、`/admin/dashboard`；学生端只有 `/`。
`deploy.sh` 已按此构建，手工构建时务必带上 `VITE_BASE=/admin/`。


## 一、只有你能做的准备

| 事项 | 说明 |
| --- | --- |
| 云服务器 | Ubuntu 22.04/24.04，2 核 4G 起，系统盘 40G，带宽 3M 起（学生机即可） |
| 域名 | 任意注册商买一个，如 `xiaoxin.example.com` |
| ICP 备案 | **服务器在大陆就必须备案**，通常 7–20 个工作日；香港/海外可免备案但访问慢、且学校访问可能不稳 |
| DNS | 加一条 A 记录：`xiaoxin.example.com → 服务器公网 IP` |
| 安全组 | 放行 22（SSH）、80、443；**不要**放行 3306 和 8001 |
| SSH 登录 | 拿到 root 或带 sudo 的账号 |

域名解析生效后再部署，否则申请证书一定失败。

## 二、把代码放到服务器

仓库是私有的，任选一种：

```bash
# 方式 A：服务器上用部署密钥拉取（推荐）
sudo mkdir -p /opt/xiaoxin && sudo chown "$USER" /opt/xiaoxin
git clone git@github.com:zhangxinyue020-boop/3persons.git /opt/xiaoxin

# 方式 B：本机打包上传
rsync -av --exclude node_modules --exclude .venv --exclude __pycache__ \
  /home/ylf/3persons/ root@服务器IP:/opt/xiaoxin/
```

路径不必是 `/opt/xiaoxin`，脚本用 `--app-dir` 自行适配。

## 三、部署

```bash
cd /opt/xiaoxin
sudo bash deploy/deploy.sh --domain xiaoxin.example.com --email 你的邮箱@example.com
```

脚本会依次完成：装依赖 → 建服务账号 → 建 venv 装 Python 包 → 生成 `.env`（随机 JWT 与 Fernet 密钥）→ 建库导数据 → 构建管理端 → 装 systemd → 配 nginx → 申请证书 → 健康检查。

结束时终端会打印：

```
学生端： https://xiaoxin.example.com/
教师端： https://xiaoxin.example.com/admin/
数据库密码：xxxxxxxx（已写入 backend/.env，请另存）
```

**这一步会打印数据库密码，只出现一次，请立刻另存。**

备案没下来、只想先内网验证：把 `--email ...` 换成 `--no-cert`，只开 HTTP。

## 四、部署完必须做的三件事

1. **改教师初始密码**：打开 `/admin/`，用 `teacher` 登录，系统会强制改密（初始密码见 `backend/database/init_data.sql`）。
2. **填大模型密钥**：用超级管理员账号在「AI 服务配置」里填写，密钥只在服务端以 Fernet 密文入库，不会出现在接口响应、日志或前端。
3. **按手册验一遍**：学生端登录 → 改初始密码 → 提交一次作品 → 教师端查看并评分。

## 五、日常运维

```bash
systemctl status xiaoxin-api xiaoxin-worker     # 状态
journalctl -u xiaoxin-api -n 200 --no-pager     # 接口日志
journalctl -u xiaoxin-worker -n 200 --no-pager  # 任务日志
systemctl restart xiaoxin-api xiaoxin-worker    # 重启
nginx -t && systemctl reload nginx              # 改完 nginx 先测再 reload
```

升级：

```bash
cd /opt/xiaoxin && sudo -u xiaoxin git pull
sudo bash deploy/deploy.sh --domain 你的域名 --email 你的邮箱 --skip-build   # 跳过前端构建
```

备份（每天跑一次，或在云控制台开自动快照）：

```bash
mysqldump -u xiaoxin -p new_media_platform | gzip > /root/backup-$(date +%F).sql.gz
tar czf /root/uploads-$(date +%F).tar.gz -C /opt/xiaoxin/backend uploads
```

`API_KEY_ENCRYPTION_KEY` 丢了，库里的大模型密钥就全部解不开，`.env` 要单独备份。

## 六、常见问题

| 现象 | 处理 |
| --- | --- |
| 证书申请失败 | 域名没解析到本机，或 80 端口没放行；先 `curl http://域名` 看是否能到 nginx |
| 502 Bad Gateway | `journalctl -u xiaoxin-api -n 50`；多半是 MySQL 没起或 `.env` 里密码不对 |
| 后端起不来、提示 production requires | `.env` 里 `JWT_SECRET` 还是开发默认值，或 `API_KEY_ENCRYPTION_KEY` 为空 |
| 学生端接口 404 | 学生端必须与 `/api/` 同域；单独挂到别的域名要在页面里改 `API_BASE` |
| 上传大文件失败 | 检查 nginx `client_max_body_size`（模板已设 60m）和 `backend/.env` 的 `MAX_UPLOAD_MB` |
| 管理端刷新 404 | nginx 少了 `try_files $uri $uri/ /admin/index.html`；用脚本生成的配置即可避免 |
| 教师端样式错乱 | `web/admin` 里是旧的 `dist`，重新构建；nginx 需有 `/assets/ → web/admin` 这一段 |
