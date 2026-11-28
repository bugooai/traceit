# Traceit

Traceit 是一个本地运行的缺陷工单系统。项目用于归类缺陷，用户名录用于指派处理人。

## 启动

在仓库目录使用 uv 安装依赖并启动服务。项目使用 Python 3.12。

```powershell
uv sync --project app
uv run --project app python -m app.main
```

应用默认连接 `127.0.0.1:6102` 上的 PostgreSQL，数据库和应用角色均为 `traceit`。使用 Docker 时，端口映射为 `6102:5432`。启动前请准备好数据库和有权在其中创建 schema 的应用角色。应用首次启动时会创建表。

可将 `app/.env.example` 复制为 `app/.env`，设置 `PGHOST`、`PGPORT`、`PGDATABASE`、`PGUSER` 和 `PGPASSWORD`。请在 `app/.env` 的 `PGPASSWORD` 中填写数据库密码。服务启动时用 Pydantic Settings 加载这些配置，进程环境变量优先。

后台服务日志放在 `logs/`。Git 会忽略 `logs/`、`*.log`、`.env` 和旧版的 `.pgpass`、`instance/`。

源码和 `.env` 使用 UTF-8（无 BOM），应用的 PostgreSQL 连接也使用 UTF-8。

启动后访问 [工单系统](http://localhost:8000) 或 [API 文档](http://localhost:8000/docs)。

运行 `uv run --project app python -m app.main --demo --port 8001` 后，可以打开 [示例工单](http://127.0.0.1:8001)。日常数据位于 `traceit` schema，示例数据位于 `traceit_demo` schema。

## 登录与角色

首次启动会创建 `ahern` 和 `codex`。新用户在「用户管理」创建，默认密码与账号相同。每个账号都可以管理工单和自己的 MCP Token。

可以在终端为任一账号设置自选密码。命令会安全提示输入。使用演示数据库时，在命令末尾加 `--demo`。

```powershell
uv run --project app python -m app.auth_cli set-password ahern
uv run --project app python -m app.auth_cli set-password codex
```

登录后在「Token管理」页生成或撤销当前账号的 Token。Token 有效期为 90 天，生成时显示一次。重新生成会让该账号的旧 Token 立即失效。密码哈希、MCP Token 哈希和有效期由 PostgreSQL 保存。

## 在 Codex 中修复缺陷

Traceit 在同一端口提供 Streamable HTTP MCP。所有 MCP 请求使用 `Authorization: Bearer <Token>`。

```powershell
codex mcp add traceit --url http://localhost:8000/mcp --bearer-token-env-var TRACEIT_MCP_TOKEN
```

使用上面的注册方式时，将你的 Traceit 账号生成的 Token 提供给当前 Codex 进程的 `TRACEIT_MCP_TOKEN` 环境变量。Windows 上也可使用 Codex 的 `http_headers_helper`，运行 `uv --directory <Traceit 仓库路径> run --project app --locked python -m app.auth_cli mcp-headers` 从 Windows 凭据管理器读取客户端 Token。

本机使用凭据助手时，轮换 Token 后在 Traceit 仓库运行 `uv run --project app python -m app.auth_cli save-mcp-token`，按提示粘贴新 Token。

在待修复项目的代码仓库中新建 Codex 聊天，并用项目代号和工单编号指定工作范围。例如「在当前仓库修复 Traceit 项目 APP 的 DEF-0012。先读缺陷详情，验证修复后提交待验收。」

- `list_projects` 按名称或代号查找项目。
- `list_project_defects` 按项目代号和状态列出工单，默认返回待修复和修复中。
- `get_defect` 读取指定项目内的工单标题、复现步骤、预期结果、实际结果、评论和流转历史。
- `get_defect_image` 返回可直接查看的图片。先通过 `get_defect` 找到 `image_id`，再用项目代号、工单编号和该 ID 读取。评论里的图片还需传入该评论的 `comment_id`。
- `start_defect` 将工单从待修复更新到修复中。
- `submit_defect_for_review` 将工单更新到待验收，并以 Token 所属账号发表评论，记录 `root_cause`（Bug 原因）、`fix_plan`（修复方案）和 `verification`（验证结果）。

代码修改发生在 Codex 打开的仓库，修复和验证结果写回 Traceit。

## 目录

- `app/main.py` 和 `app/app_factory.py` 提供 FastAPI 入口和应用工厂。ASGI 入口为 `app.main:application`。
- `app/` 同时存放后端 Python 版本、依赖锁和运行配置。
- `app/configs/` 和 `app/core/database/` 管理 PostgreSQL 配置、连接和初始化。
- `app/controllers/` 注册 HTTP 接口和 MCP 工具，`app/schemas/` 定义请求和响应。
- `app/services/` 处理业务和事务，`app/dao/` 执行查询与写入，`app/models/` 定义数据库表。
- `web/` 存放前端页面和静态资源。
- `docs/` 存放项目文档和验收笔记。前后端共用的 `.editorconfig` 与 `.gitignore` 放在仓库根目录。

## 使用

1. 登录后创建项目。可在「用户管理」中创建账号并将其指派为处理人。
2. 新建缺陷时填写标题、项目和环境，可补充复现步骤、预期结果和实际结果。三个字段都支持选择文件或粘贴图片，保存后可在详情里查看。每个缺陷最多 9 张图片，单张不超过 2 MB，支持 PNG、JPEG、GIF 和 WebP。新缺陷自动进入看板的「待修复」列。
3. 在看板点开缺陷卡片，点击详情里的状态徽标，从下拉列表选择可流转的状态。编辑和删除入口位于关闭按钮左侧的「更多操作」菜单。Codex 也可以通过 MCP 开始修复和提交验收。
4. 待验收或已关闭的缺陷，可以在状态下拉列表选择「重新打开」，回到「待修复」。评论和流转记录会保留，用户可补充反馈，Codex 可读取最新评论并继续修复。发表评论时也可以选择或粘贴图片，每条评论最多 9 张，单张不超过 2 MB。

缺陷看板支持按项目、处理人、环境和状态筛选，也可以搜索编号、标题和缺陷内容。Codex 更新状态后，可点击「刷新」查看最新列。删除项目或用户前，需要先处理已关联的缺陷。
