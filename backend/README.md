# 小新后端 V3.1

FastAPI + SQLAlchemy 2.x + MySQL 8 后端。目标运行版本为 Python 3.11；当前开发机仅有
Python 3.14，因此本目录的最终自测在 3.14.6 执行，源码保持 Python 3.11 兼容语法。

## 1. 本地准备

在 PowerShell 中执行：

```powershell
cd C:\Users\ThinkBook\Desktop\xiaoxin-backend\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

编辑 `.env`：

- `DATABASE_URL` 改成实际 MySQL 账号和密码。
- `JWT_SECRET` 改成至少 32 字节随机值。
- `API_KEY_ENCRYPTION_KEY` 写入 Fernet Key。可用以下命令生成：

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

不要把真实 Key 写进 `.env.example`，也不要提交 `.env`。

## 2. 建库与演示数据

MySQL 8 可执行：

```powershell
mysql --default-character-set=utf8mb4 -u root -p -e "source C:/Users/ThinkBook/Desktop/xiaoxin-backend/backend/database/schema.sql"
mysql --default-character-set=utf8mb4 -u root -p -e "source C:/Users/ThinkBook/Desktop/xiaoxin-backend/backend/database/init_data.sql"
```

`schema.sql` 共 32 张表，使用 InnoDB/utf8mb4，不包含 `DROP`。

演示账号：

| 角色 | 账号 | 初始密码 |
|---|---|---|
| 学生 | `20260001`、`20260002`、`20260003` | `123456` |
| 教师/管理员 | `teacher` | `123456` |

两个后加入口：

- 学生：`POST /api/v1/auth/login`
- 教师：`POST /api/v1/auth/admin/login`

初始账号的 `password_changed=0`，登录后可访问 `/auth/me`、`/auth/password`、
`/auth/logout`；其他受保护接口返回业务码 `40104`。改密成功后用响应中的新 Token。

## 3. 启动 Web（必须单 Worker）

```powershell
cd C:\Users\ThinkBook\Desktop\xiaoxin-backend\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

OpenAPI：

- `http://127.0.0.1:8000/api/v1/openapi.json`
- 开发文档：`http://127.0.0.1:8000/docs`

不要增加 `--workers`。异步任务不依赖 Web 进程内队列。

## 4. 启动独立 Worker

另开一个 PowerShell：

```powershell
cd C:\Users\ThinkBook\Desktop\xiaoxin-backend\backend
.\.venv\Scripts\Activate.ps1
python -m app.workers.task_worker --worker-id worker-1
```

只运行一个 Worker 实例。它领取 `async_task`，处理：

- `portrait_analyze`
- `review_assign`
- `deadline_scan`
- `purge_conversation`
- `draft_cleanup`

Worker 通过租约、心跳、10/30/90 秒退避和 `dead` 人工重试状态处理故障。

## 5. 配置 AI Key

教师必须先完成首次改密，再调用：

```text
POST /api/v1/admin/ai/apikey
Authorization: Bearer <teacher_token>
Content-Type: application/json
```

```json
{
  "api_key": "实际服务密钥",
  "base_url": "https://服务商地址/v1",
  "model_name": "模型名",
  "client_token": "UUIDv4"
}
```

Key 使用 Fernet 加密写入 `ai_config.api_key_ciphertext`。接口响应只返回后四位掩码；
日志不记录请求体。连接测试失败时配置保存为 `error`，聊天返回 `50201`。

## 6. 跑测试

测试不需要 MySQL，每个用例在 `backend/.runtime/` 下建临时 SQLite 库，并在结束后删除。
生产数据库结构仍只以 MySQL `schema.sql` 为准。

```powershell
cd C:\Users\ThinkBook\Desktop\xiaoxin-backend\backend
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

当前自测结果：`7 passed`。覆盖 request_id 幂等、消息状态机、模型 score 拒绝、证据不足
score=null、删除联动与快照脱敏、密码复杂度和 40104、API Key 日志与响应脱敏。

## 7. 关键实现说明

- AI 调用前提交 `user(success)` 与 `assistant(pending)`，成功/失败后回写状态。
- 同一请求由 `(user_id, request_id, role)` 唯一键防止两行重复；因同一 request_id
  必须保存 user 与 assistant 两行，不能直接建立普通 `(user_id, request_id)` 唯一索引。
- 模型画像输出递归检查 `score`/`confidence` 字段，一旦出现整体拒绝。
- 后端按 `skill.md` 锚点计算分数：最高命中基准分 + `min(10, 2 × 证据数)`。
- 少于 2 条证据的维度强制 `score=null`；未复核画像不对学生展示。
- 删除联动在单事务内完成消息/证据删除、全部历史快照脱敏、剩余证据重算和审计。
- API Key 只在网关调用期间在内存解密。

## 8. 文件位置

- Web 入口：`app/main.py`
- 统一配置：`app/core/config.py`
- 鉴权门禁：`app/core/deps.py`
- AI 主链路：`app/services/chat_service.py`、`ai_gateway.py`、`skill_service.py`
- 画像与删除联动：`app/services/portrait_service.py`
- 后台接口：`app/api/v1/admin/`
- 所有表模型：`app/models/`
- Worker：`app/workers/task_worker.py`
- Skill：`skills/xiaoxin/skill.md`
- MySQL 脚本：`database/schema.sql`、`database/init_data.sql`
