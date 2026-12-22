# TaskDraw

本地优先的个人每日任务与长期计划应用。数据全部保存在本机 SQLite，不联网、不需要账号；界面是暖纸色玻璃质感的网页，桌面端用 WinForms + WebView2 包成独立窗口，带托盘、置顶挂起抽屉和桌面提醒。

## 下载

到 [Releases](https://github.com/Nairvana/TaskDraw/releases/latest) 下载最新的 Windows 发布包 `TaskDraw-v1.0.0-win-x64.zip`，解压后运行 `TaskDraw.exe` 即可。

## 快速开始

| 方式 | 命令 / 文件 | 说明 |
| --- | --- | --- |
| 桌面应用（推荐） | `TaskDraw.exe` 或 `start-desktop.bat` | 启动本地服务并打开桌面主窗口；关闭主窗口会收进挂起抽屉，托盘可退出 |
| 浏览器模式 | `start.bat` 或 `python server.py --open` | 只启动本地服务并打开默认浏览器，适合快速查看接口或调试 |

运行环境：Python 3.10+（仅标准库，无第三方依赖；桌面壳优先使用程序目录下的 `pythonw.exe`，否则从 PATH 中查找 `pythonw.exe` / `python.exe`）；桌面壳需要 .NET 10 运行时与 WebView2 Runtime（Windows 10/11 一般已自带）。服务默认监听 `127.0.0.1:8765`，端口被占用时会顺延。

## 功能概览

- **单日任务**：按日期查看，支持备注、精确到分钟的 `HH:MM` 时间、到点提醒与提前提醒；勾选框水位表示完成度（也可点按设置 0–100%）；拖动排序。
- **日历与统计**：左侧月历显示每天任务数，底部给出本月完成率；当日任务全部完成时在日进度条处触发“裂缝”过渡效果，并播放合成音效。
- **延期计数**：把日期在今天或更早的任务改到别的日期时，任务会累计一次延期，标题末尾显示红色上标 `[n]`（主窗口与挂起抽屉一致）。
- **长期计划**：可无限嵌套的计划树，文件夹式展开/收起；叶计划可设安排日期（同步出现在当天日程）或关联已有任务（日期、完成状态与完成度双向同步）；叶计划可设置 0–100% 的完成度，上级计划的百分比按叶计划完成度汇总；同级计划按日期/时间自动排序。
- **单日日程中的计划**：排到当天的小计划除勾选完成外，还直接提供与普通任务一致的设置完成度（进度条）、编辑和删除操作，并保留「在计划中查看」入口。
- **计划归档**：手动归档计划会连同整棵子树移入「已归档计划」，不再出现在计划树、单日日程、挂起抽屉和月统计中；可在归档面板中恢复或删除。
- **挂起抽屉**：主窗口可收起为贴右边缘的置顶窄条/面板，列出今天的任务与计划，勾选即完成。
- **桌面提醒**：到点与提前提醒显示为可堆叠的置顶长条窗口，勾选即完成任务；浏览器模式回退为应用内浮层提醒。
- **提示音**：全部用 Web Audio 实时合成，可在日历左上角开关；静音偏好存于 `localStorage`。

## 设置

入口在主界面右下角「数据仅存本机」右侧的「设置」按钮。

- **数据库位置**：显示当前 `tasks.db` 的完整路径。点击「更改位置…」选择新的文件夹后，应用会把现有数据库在线备份到新位置、校验完整性并切换过去，随后移除旧文件，无需重启；目标文件夹已有 `tasks.db` 时会拒绝覆盖。自定义位置会记录在 `data/settings.json`，下次启动沿用；可通过「恢复默认位置」迁回 `data/`。浏览器模式没有系统文件夹选择框，改为在对话框内手动输入完整路径。
- **开机自启动**（仅桌面应用）：勾选后写入当前用户注册表 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` 的 `TaskDraw` 项，登录 Windows 后自动启动；关闭即移除。不写系统级注册表，不需要管理员权限。

## 内置 MCP（供 Agent 调用）

TaskDraw 运行期间会在本地服务上提供内置的 [Model Context Protocol](https://modelcontextprotocol.io) 端点，让支持 MCP 的 Agent/IDE 读取并修改任务与计划。

- 端点：`POST http://127.0.0.1:8765/mcp`
- 传输：Streamable HTTP + JSON-RPC 2.0（单条 JSON 响应），协议版本 `2025-06-18`；纯 Python 标准库实现（`taskdraw_mcp.py`），无额外依赖。
- 只接受本机来源（非本机 `Origin` 返回 403），没有鉴权，因为服务只监听回环地址；请勿把端口暴露到局域网。
- 仓库根目录的 `.mcp.json` 已预置 Qoder 项目级连接器配置：

```json
{
  "mcpServers": {
    "taskdraw": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp"
    }
  }
}
```

新开 Qoder 会话（或重新打开项目）后即可看到 `taskdraw` 连接器；其他 MCP 客户端把同样的 URL 配成 Streamable HTTP 服务器即可。使用前请确认 TaskDraw 正在运行（桌面应用或 `start.bat`）；如果 8765 被占用导致端口顺延，请把 URL 中的端口改成实际监听的端口。

### 可用工具

| 工具 | 参数 | 作用 |
| --- | --- | --- |
| `list_tasks` | `date?`（`YYYY-MM-DD`，默认今天） | 列出某天任务及当天到期的未归档叶计划 |
| `create_task` | `title`、`date?`、`notes?`、`due_time?`、`advance_time?`、`remind?` | 新建单日任务；时间 `HH:MM`，提前提醒须早于任务时间 |
| `update_task` | `id` 及要改的 `title`/`notes`/`date`/`due_time`/`advance_time`/`remind`/`status`/`progress` | 修改任务；时间传空字符串可清除；改期按规则累计延期计数 |
| `delete_task` | `id` | 删除任务（不可恢复，关联计划自动解除） |
| `list_plans` | `include_archived?` | 列出长期计划（父子关系、日期、完成度、汇总百分比、归档、关联任务） |
| `create_plan` | `title`、`parent_id?`、`plan_date?`、`task_id?` | 新建大计划或子计划，可排期或关联已有任务 |
| `update_plan` | `id` 及 `title`/`plan_date`/`done`/`progress`/`task_id`/`archived` | 改名、排期/清日期、勾选完成、设置最末级小计划完成度 0–100、关联/解除任务、归档/恢复（级联子树） |
| `delete_plan` | `id` | 删除计划及其全部子计划（不可恢复） |

工具内部直接调用应用自己的 `/api/*` 接口，因此校验规则和副作用（延期计数、计划与任务同步、归档级联、提醒刷新）与界面操作一致。工具执行失败时以 `isError: true` 的文本返回原因。

## 数据

- 默认数据库：`data/tasks.db`（SQLite，WAL 模式；任务、长期计划都在其中）。
- 本地设置：`data/settings.json`（仅自定义数据库位置时存在）。
- 运行日志：`data/desktop.log`（桌面壳启动本地服务时的输出）。
- 数据不会上传到任何地方；备份或迁移直接复制 `tasks.db`（应用运行时请用设置页的迁移功能）。

## 目录结构

```
server.py           本地 HTTP 服务（静态页面、REST API、内置 /mcp 端点、SQLite）
taskdraw_mcp.py     MCP 协议处理与工具定义
static/             网页界面（index.html、app.js、styles.css、drawer.*、reminder.*、rift.*、sfx.js）
desktop/            WinForms 桌面壳（主窗口、挂起抽屉、提醒调度、自启动、服务进程管理）
assets/             应用图标与图片
data/               本地数据（已在 .gitignore 中忽略）
TaskDraw.exe        桌面壳单文件发布产物（已忽略，需本地构建）
```

修改 `desktop/*.cs` 后重新发布并覆盖根目录的 `TaskDraw.exe`（先退出正在运行的应用）：

```powershell
dotnet publish desktop\TaskDraw.Desktop.csproj -c Release -r win-x64 --self-contained false -o publish
Copy-Item publish\TaskDraw.exe .\TaskDraw.exe
```

## 快捷键

- `/` 或 `N`：聚焦新建任务/新建计划输入框（计划视图下为新建计划）
- `T`：回到今天
- `Esc`：依次关闭弹层/取消取日期/退出计划详情、归档面板或计划视图

## 接口速览

除 `/mcp` 外，界面使用的 REST API 均在 `/api/` 下：`GET /api/health`、`GET/POST /api/tasks`、`GET /api/tasks/all`、`GET/PATCH/DELETE /api/tasks/<id>`、`POST /api/tasks/reorder`、`GET/POST /api/plans`、`PATCH/DELETE /api/plans/<id>`、`GET /api/calendar`、`GET /api/settings`、`POST /api/settings/db-location`。

## 许可证

本项目采用 [MIT License](LICENSE) 开源。
