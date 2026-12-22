"""Built-in Model Context Protocol endpoint for TaskDraw.

Speaks JSON-RPC 2.0 over Streamable HTTP (POST /mcp, single JSON responses).
Tool implementations call TaskDraw's own REST API on the loopback interface so
agent actions go through the exact same validation and side effects as the UI.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import date

LATEST_PROTOCOL_VERSION = "2025-06-18"
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18",)
MAX_MCP_BODY_BYTES = 256 * 1024
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

TASK_KEYS = (
    "id", "title", "notes", "task_date", "due_time", "advance_time",
    "remind", "status", "progress", "delay_count", "position",
)
PLAN_KEYS = (
    "id", "parent_id", "task_id", "linked_task_title", "title", "plan_date",
    "due_time", "done", "progress", "archived", "archived_at", "percent",
    "leaf_done", "leaf_total", "child_count", "position",
)


class McpToolError(Exception):
    pass


def _origin_allowed(origin: str) -> bool:
    return origin.startswith("http://127.0.0.1") or origin.startswith("http://localhost")


def _date_arg(value, field="date", default=None) -> str:
    if value is None or value == "":
        if default is not None:
            return default
        raise McpToolError(f"{field} 不能为空")
    if not isinstance(value, str) or not DATE_RE.fullmatch(value):
        raise McpToolError(f"{field} 格式应为 YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise McpToolError(f"{field} 不是有效日期") from None
    return value


def _int_arg(value, field="id") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise McpToolError(f"{field} 应为整数")
    return value


def _task_view(task: dict) -> dict:
    return {key: task.get(key) for key in TASK_KEYS}


def _plan_view(plan: dict) -> dict:
    return {key: plan.get(key) for key in PLAN_KEYS}


def _dumps(data) -> str:
    return json.dumps(data, ensure_ascii=False)


def api_call(handler, method: str, path: str, payload=None):
    host, port = handler.server.server_address[0], handler.server.server_address[1]
    if host in ("0.0.0.0", "::", ""):
        host = "127.0.0.1"
    if ":" in host:
        host = f"[{host}]"
    url = f"http://{host}:{port}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = response.read().decode("utf-8")
            status = response.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        status = exc.code
    except (urllib.error.URLError, OSError) as exc:
        raise McpToolError(f"无法访问 TaskDraw 本地服务：{exc}") from None
    try:
        parsed = json.loads(body) if body else None
    except ValueError:
        parsed = None
    if status >= 400:
        message = parsed.get("error") if isinstance(parsed, dict) else None
        raise McpToolError(message or f"操作失败（HTTP {status}）")
    return parsed


def _tool_list_tasks(handler, args):
    day = _date_arg(args.get("date"), "date", default=date.today().isoformat())
    data = api_call(handler, "GET", f"/api/tasks?date={day}")
    plans = api_call(handler, "GET", "/api/plans")["plans"]
    day_plans = [
        {
            "id": plan["id"],
            "parent_id": plan["parent_id"],
            "title": plan["title"],
            "plan_date": plan["plan_date"],
            "done": plan["done"],
            "progress": plan["progress"],
            "percent": plan["percent"],
        }
        for plan in plans
        if not plan["archived"]
        and plan["child_count"] == 0
        and plan["task_id"] is None
        and plan["plan_date"] == day
    ]
    return _dumps({
        "date": day,
        "tasks": [_task_view(task) for task in data["tasks"]],
        "plans": day_plans,
    })


def _tool_create_task(handler, args):
    title = args.get("title")
    if not isinstance(title, str) or not title.strip():
        raise McpToolError("title 不能为空")
    payload = {
        "title": title,
        "task_date": _date_arg(args.get("date"), "date", default=date.today().isoformat()),
    }
    if args.get("notes") is not None:
        payload["notes"] = args["notes"]
    if args.get("due_time"):
        payload["due_time"] = args["due_time"]
    if args.get("advance_time"):
        payload["advance_time"] = args["advance_time"]
    if args.get("remind") is not None:
        payload["remind"] = bool(args["remind"])
    task = api_call(handler, "POST", "/api/tasks", payload)
    return _dumps({"task": _task_view(task)})


def _tool_update_task(handler, args):
    task_id = _int_arg(args.get("id"), "id")
    payload = {}
    if args.get("title") is not None:
        payload["title"] = args["title"]
    if args.get("notes") is not None:
        payload["notes"] = args["notes"]
    if args.get("date") is not None:
        payload["task_date"] = _date_arg(args["date"], "date")
    if args.get("due_time") is not None:
        payload["due_time"] = args["due_time"] or None
    if args.get("advance_time") is not None:
        payload["advance_time"] = args["advance_time"] or None
    if args.get("remind") is not None:
        payload["remind"] = bool(args["remind"])
    if args.get("status") is not None:
        payload["status"] = args["status"]
    if args.get("progress") is not None:
        payload["progress"] = args["progress"]
    if not payload:
        raise McpToolError("没有提供要修改的字段")
    task = api_call(handler, "PATCH", f"/api/tasks/{task_id}", payload)
    return _dumps({"task": _task_view(task)})


def _tool_delete_task(handler, args):
    task_id = _int_arg(args.get("id"), "id")
    api_call(handler, "DELETE", f"/api/tasks/{task_id}")
    return _dumps({"deleted": True, "id": task_id})


def _tool_list_plans(handler, args):
    include_archived = bool(args.get("include_archived", False))
    plans = api_call(handler, "GET", "/api/plans")["plans"]
    items = [
        _plan_view(plan)
        for plan in plans
        if include_archived or not plan["archived"]
    ]
    return _dumps({"plans": items})


def _tool_create_plan(handler, args):
    title = args.get("title")
    if not isinstance(title, str) or not title.strip():
        raise McpToolError("title 不能为空")
    payload = {"title": title}
    if args.get("parent_id") is not None:
        payload["parent_id"] = _int_arg(args["parent_id"], "parent_id")
    if args.get("plan_date") not in (None, ""):
        payload["plan_date"] = _date_arg(args["plan_date"], "plan_date")
    if args.get("task_id") is not None:
        payload["task_id"] = _int_arg(args["task_id"], "task_id")
    plan = api_call(handler, "POST", "/api/plans", payload)
    return _dumps({"plan": _plan_view(plan)})


def _tool_update_plan(handler, args):
    plan_id = _int_arg(args.get("id"), "id")
    payload = {}
    if args.get("title") is not None:
        payload["title"] = args["title"]
    if args.get("plan_date") is not None:
        payload["plan_date"] = args["plan_date"] or None
    if args.get("done") is not None:
        if not isinstance(args["done"], bool):
            raise McpToolError("done 应为 true 或 false")
        payload["done"] = args["done"]
    if args.get("progress") is not None:
        progress = args["progress"]
        if isinstance(progress, bool) or not isinstance(progress, int) or not 0 <= progress <= 100:
            raise McpToolError("progress 应为 0 到 100 的整数")
        payload["progress"] = progress
    if "task_id" in args:
        if args["task_id"] is not None:
            payload["task_id"] = _int_arg(args["task_id"], "task_id")
        else:
            payload["task_id"] = None
    if args.get("archived") is not None:
        if not isinstance(args["archived"], bool):
            raise McpToolError("archived 应为 true 或 false")
        payload["archived"] = args["archived"]
    if not payload and "task_id" not in args:
        raise McpToolError("没有提供要修改的字段")
    plan = api_call(handler, "PATCH", f"/api/plans/{plan_id}", payload)
    return _dumps({"plan": _plan_view(plan)})


def _tool_delete_plan(handler, args):
    plan_id = _int_arg(args.get("id"), "id")
    result = api_call(handler, "DELETE", f"/api/plans/{plan_id}")
    return _dumps({"deleted": True, "id": plan_id, "removed": result.get("deleted")})


TOOL_HANDLERS = {
    "list_tasks": _tool_list_tasks,
    "create_task": _tool_create_task,
    "update_task": _tool_update_task,
    "delete_task": _tool_delete_task,
    "list_plans": _tool_list_plans,
    "create_plan": _tool_create_plan,
    "update_plan": _tool_update_plan,
    "delete_plan": _tool_delete_plan,
}

MCP_TOOLS = [
    {
        "name": "list_tasks",
        "description": "列出某一天的任务（默认今天），同时返回当天到期的未关联长期计划（叶计划）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "日期 YYYY-MM-DD，不传则为今天"},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "create_task",
        "description": "新增一条单日任务。title 必填；date 默认今天。可设置任务时间 due_time、提前提醒时间 advance_time（HH:MM，需早于 due_time）和提醒开关 remind。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "任务内容，最多 120 字"},
                "date": {"type": "string", "description": "归入日期 YYYY-MM-DD，默认今天"},
                "notes": {"type": "string", "description": "备注，可选"},
                "due_time": {"type": "string", "description": "任务时间 HH:MM，可选"},
                "advance_time": {"type": "string", "description": "提前提醒时间 HH:MM，可选，必须早于 due_time"},
                "remind": {"type": "boolean", "description": "是否到点提醒，默认 true（仅当有 due_time 时有效）"},
            },
            "required": ["title"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "update_task",
        "description": "修改已有任务：内容、备注、归入日期、时间/提前提醒/提醒开关、完成状态 status（open/done）、完成度 progress（0-100）。只传要改的字段；due_time / advance_time 传空字符串可清除。把日期改到别的日子时，若原日期不晚于今天会累计一次延期计数。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "description": "任务 id"},
                "title": {"type": "string"},
                "notes": {"type": "string"},
                "date": {"type": "string", "description": "新的归入日期 YYYY-MM-DD"},
                "due_time": {"type": "string", "description": "HH:MM；空字符串清除"},
                "advance_time": {"type": "string", "description": "HH:MM；空字符串清除"},
                "remind": {"type": "boolean"},
                "status": {"type": "string", "enum": ["open", "done"]},
                "progress": {"type": "integer", "minimum": 0, "maximum": 100},
            },
            "required": ["id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "delete_task",
        "description": "删除一条任务（不可恢复；若有关联计划会解除关联）。",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "任务 id"}},
            "required": ["id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True},
    },
    {
        "name": "list_plans",
        "description": "列出长期计划（id、parent_id、标题、安排日期 plan_date、是否完成 done、自身完成度 progress、汇总百分比 percent、子计划数 child_count、归档状态 archived、关联任务 task_id 等）。parent_id 为 null 的是大计划，其余为子计划。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "include_archived": {"type": "boolean", "description": "是否包含已归档计划，默认 false"},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "create_plan",
        "description": "新建长期计划。不传 parent_id 创建大计划；传 parent_id 则作为该计划的子计划。叶计划可设安排日期 plan_date（YYYY-MM-DD，会出现在当天日程）或关联已有任务 task_id（日期与完成状态跟随任务）。已关联任务的计划不能再添加子计划。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "计划名称"},
                "parent_id": {"type": "integer", "description": "上级计划 id，可选"},
                "plan_date": {"type": "string", "description": "安排日期 YYYY-MM-DD，可选"},
                "task_id": {"type": "integer", "description": "关联的已有任务 id，可选"},
            },
            "required": ["title"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "update_plan",
        "description": "修改长期计划：改名 title、改安排日期 plan_date（空字符串清除日期）、勾选完成 done、设置最末级小计划的完成度 progress（0–100，100 即完成）、关联或解除关联任务 task_id（传 null 解除）、归档或恢复 archived（会级联整棵子树）。只传要改的字段。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "description": "计划 id"},
                "title": {"type": "string"},
                "plan_date": {"type": "string", "description": "YYYY-MM-DD；空字符串表示清除日期"},
                "done": {"type": "boolean"},
                "progress": {"type": "integer", "minimum": 0, "maximum": 100, "description": "最末级小计划的完成度 0–100；100 视为完成，低于 100 恢复为未完成；含子计划的计划不可设置"},
                "task_id": {"type": ["integer", "null"], "description": "关联任务 id；null 表示解除关联"},
                "archived": {"type": "boolean"},
            },
            "required": ["id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "delete_plan",
        "description": "删除长期计划及其全部子计划（不可恢复）。",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "计划 id"}},
            "required": ["id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True},
    },
]


def _handle_one(handler, message):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request"},
        }
    msg_id = message.get("id")
    is_notification = "id" not in message
    method = message.get("method")
    if not isinstance(method, str):
        if is_notification:
            return None
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32600, "message": "Invalid Request"},
        }
    params = message.get("params")
    if not isinstance(params, dict):
        params = {}

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else LATEST_PROTOCOL_VERSION
        result = {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "taskdraw", "version": "1.0.0"},
            "instructions": (
                "TaskDraw 是按日期组织的个人任务与长期计划应用。用 list_tasks / create_task / "
                "update_task / delete_task 操作某天的任务，用 list_plans / create_plan / "
                "update_plan / delete_plan 操作长期计划（含嵌套、日期、关联任务与归档）。"
                "日期用 YYYY-MM-DD，时间用 HH:MM；写入前建议先用 list_* 确认 id。"
            ),
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": MCP_TOOLS}
    elif method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments")
        if not isinstance(arguments, dict):
            arguments = {}
        tool = TOOL_HANDLERS.get(name)
        if tool is None:
            if is_notification:
                return None
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32602, "message": f"Unknown tool: {name}"},
            }
        try:
            text = tool(handler, arguments)
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        except McpToolError as exc:
            result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        except Exception as exc:  # keep the protocol session alive on tool bugs
            result = {
                "content": [{"type": "text", "text": f"工具执行失败：{exc}"}],
                "isError": True,
            }
    elif method == "resources/list":
        result = {"resources": []}
    elif method == "prompts/list":
        result = {"prompts": []}
    elif method.startswith("notifications/"):
        return None
    else:
        if is_notification:
            return None
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    if is_notification:
        return None
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def handle_post(handler) -> None:
    origin = handler.headers.get("Origin")
    if origin and not _origin_allowed(origin):
        handler._send_json(
            403,
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Origin not allowed"}},
        )
        return
    try:
        length = int(handler.headers.get("Content-Length") or 0)
    except ValueError:
        length = -1
    if length < 0 or length > MAX_MCP_BODY_BYTES:
        handler._send_json(
            413,
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Request too large"}},
        )
        return
    raw = handler.rfile.read(length) if length > 0 else b""
    try:
        message = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        handler._send_json(
            400,
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
        )
        return

    if isinstance(message, list):
        if not message:
            handler._send_json(
                400,
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}},
            )
            return
        responses = [r for r in (_handle_one(handler, item) for item in message) if r is not None]
        if not responses:
            handler._send_empty(202)
            return
        handler._send_json(200, responses)
        return

    response = _handle_one(handler, message)
    if response is None:
        handler._send_empty(202)
    else:
        handler._send_json(200, response)
