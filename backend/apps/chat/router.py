import os
import re
import json
import time
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.apps.auth.auth import require_admin
from backend.apps.scripts.router import script_loader, SCRIPTS_DIR
from backend.apps.services.registry import service_registry, ServiceType
from backend.apps.services.docker_manager import docker_manager
from backend.apps.tasks.scheduler import task_scheduler

router = APIRouter()

SYSTEM_PROMPT = """You are an assistant for a home server. You manage Python scripts and Docker services.

## Scripts

Each script uses the `@endpoint` decorator pattern:

```python
\"\"\"Description of what this script does.\"\"\"

from backend.apps.scripts.loader import endpoint

@endpoint("/path", method="POST", description="What it does")
def my_function(param1: str, param2: int = 10) -> str:
    return f"Result: {param1} {param2}"
```

Script rules:
- Every script MUST start with a module-level docstring.
- Every script MUST import `endpoint` from `backend.apps.scripts.loader`.
- Use the `@endpoint` decorator on each function to expose it as an HTTP endpoint.
- The `method` can be "GET" or "POST". Use POST for functions that take parameters.
- Add type hints to parameters. Supported types: str, int, float, bool, list, dict.
- Script names must start with a letter and contain only letters, numbers, and underscores.

After creating or editing a script, use `call_endpoint` to test it and verify it works.

## Services

Services are Docker containers managed by the server. You can list them, check their status, start, stop, restart them, and view their logs. You can also create and delete service definitions.

## Scheduled Tasks

You can create, list, toggle, and delete scheduled tasks that run script endpoints on a cron schedule.

Common cron expressions:
- `*/5 * * * *` — every 5 minutes
- `0 * * * *` — every hour
- `0 0 * * *` — daily at midnight
- `0 9 * * 1-5` — weekdays at 9 AM
- `0 */6 * * *` — every 6 hours

Use the available tools to fulfill user requests."""

TOOLS = [
    {
        "name": "list_scripts",
        "description": "List all scripts on the server with their names, descriptions, endpoints, and any errors.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "get_script_content",
        "description": "Read the full source code of a script by name.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The script name (without .py extension)",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "create_script",
        "description": "Create a new script with the given name and Python source code. The name must start with a letter and contain only letters, numbers, and underscores.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The script name (without .py extension)",
                },
                "content": {
                    "type": "string",
                    "description": "The full Python source code for the script",
                },
            },
            "required": ["name", "content"],
        },
    },
    {
        "name": "edit_script",
        "description": "Overwrite an existing script with new Python source code.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The script name (without .py extension)",
                },
                "content": {
                    "type": "string",
                    "description": "The new full Python source code",
                },
            },
            "required": ["name", "content"],
        },
    },
    {
        "name": "delete_script",
        "description": "Delete a script by name.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The script name (without .py extension)",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "call_endpoint",
        "description": "Call a script endpoint to test it. Returns the result or an error. Use this after creating or editing a script to verify it works.",
        "input_schema": {
            "type": "object",
            "properties": {
                "script_name": {
                    "type": "string",
                    "description": "The script name (without .py extension)",
                },
                "path": {
                    "type": "string",
                    "description": "The endpoint path (e.g. /hello)",
                },
                "params": {
                    "type": "object",
                    "description": "Parameters to pass to the endpoint as keyword arguments",
                },
            },
            "required": ["script_name", "path"],
        },
    },
    {
        "name": "list_services",
        "description": "List all Docker services with their name, status, description, ports, and URL.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "start_service",
        "description": "Start a Docker service by name.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The service name",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "stop_service",
        "description": "Stop a running Docker service by name.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The service name",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "restart_service",
        "description": "Restart a Docker service by name (stops then starts it).",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The service name",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "get_service_logs",
        "description": "Get recent logs from a Docker service.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "The service name",
                },
                "lines": {
                    "type": "integer",
                    "description": "Number of log lines to return (default 50)",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "list_scheduled_tasks",
        "description": "List all scheduled tasks with their name, cron expression, target script/endpoint, enabled status, and last/next run times.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "create_scheduled_task",
        "description": "Create a new scheduled task that runs a script endpoint on a cron schedule.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "A descriptive name for the task",
                },
                "cron": {
                    "type": "string",
                    "description": "Cron expression (e.g. '*/5 * * * *' for every 5 minutes)",
                },
                "script_name": {
                    "type": "string",
                    "description": "The script name (without .py extension)",
                },
                "endpoint_path": {
                    "type": "string",
                    "description": "The endpoint path (e.g. /stats)",
                },
                "params": {
                    "type": "object",
                    "description": "Parameters to pass to the endpoint",
                },
                "enabled": {
                    "type": "boolean",
                    "description": "Whether the task should be enabled (default true)",
                },
            },
            "required": ["name", "cron", "script_name", "endpoint_path"],
        },
    },
    {
        "name": "toggle_scheduled_task",
        "description": "Enable or disable a scheduled task.",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "string",
                    "description": "The task ID",
                },
                "enabled": {
                    "type": "boolean",
                    "description": "Whether to enable or disable the task",
                },
            },
            "required": ["task_id", "enabled"],
        },
    },
    {
        "name": "delete_scheduled_task",
        "description": "Delete a scheduled task by ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "string",
                    "description": "The task ID",
                },
            },
            "required": ["task_id"],
        },
    },
]


async def _execute_tool(name: str, input: dict) -> str:
    """Execute a tool and return the result as a string."""
    try:
        if name == "list_scripts":
            scripts = script_loader.list_scripts()
            result = []
            for s in scripts:
                info = {
                    "name": s.name,
                    "description": s.description,
                    "endpoints": [
                        {
                            "name": ep.name,
                            "path": ep.path,
                            "method": ep.method,
                            "description": ep.description,
                        }
                        for ep in s.endpoints
                    ],
                }
                if s.error:
                    info["error"] = s.error
                result.append(info)
            return json.dumps(result, indent=2)

        elif name == "get_script_content":
            script_name = input["name"]
            script_path = SCRIPTS_DIR / f"{script_name}.py"
            if not script_path.exists():
                return json.dumps({"error": f"Script '{script_name}' not found"})
            return script_path.read_text()

        elif name == "create_script":
            script_name = input["name"]
            content = input["content"]

            if not re.match(r"^[a-zA-Z][a-zA-Z0-9_]*$", script_name):
                return json.dumps(
                    {
                        "error": "Script name must start with a letter and contain only letters, numbers, and underscores"
                    }
                )

            script_path = SCRIPTS_DIR / f"{script_name}.py"
            if script_path.exists():
                return json.dumps(
                    {"error": f"Script '{script_name}' already exists"}
                )

            SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
            script_path.write_text(content)
            script_loader.reload_all()
            script = script_loader.get_script(script_name)
            result = {"status": "created", "name": script_name}
            if script:
                result["endpoints"] = len(script.endpoints)
                if script.error:
                    result["error"] = script.error
            return json.dumps(result)

        elif name == "edit_script":
            script_name = input["name"]
            content = input["content"]
            script_path = SCRIPTS_DIR / f"{script_name}.py"

            if not script_path.exists():
                return json.dumps({"error": f"Script '{script_name}' not found"})

            script_path.write_text(content)
            script_loader.reload_script(script_name)
            script = script_loader.get_script(script_name)
            result = {"status": "updated", "name": script_name}
            if script:
                result["endpoints"] = len(script.endpoints)
                if script.error:
                    result["error"] = script.error
            return json.dumps(result)

        elif name == "delete_script":
            script_name = input["name"]
            script_path = SCRIPTS_DIR / f"{script_name}.py"

            if not script_path.exists():
                return json.dumps({"error": f"Script '{script_name}' not found"})

            script_path.unlink()
            script_loader.reload_all()
            return json.dumps({"status": "deleted", "name": script_name})

        elif name == "call_endpoint":
            from backend.apps.events.event_log import event_log

            script_name = input["script_name"]
            path = input["path"]
            params = input.get("params", {})

            if not path.startswith("/"):
                path = f"/{path}"

            ep = script_loader.find_endpoint(script_name, path)
            if not ep:
                return json.dumps({"error": f"Endpoint '{path}' not found in script '{script_name}'"})

            t0 = time.time()
            try:
                result = ep.handler(**params)
                if hasattr(result, "__await__"):
                    result = await result
                duration_ms = int((time.time() - t0) * 1000)
                result_str = str(result)[:200] if result is not None else None
                event_log.log(
                    "script", "success",
                    f"{script_name}{path} executed (chat)",
                    detail={"script": script_name, "endpoint": path, "params": params, "result": result_str, "source": "chat"},
                    duration_ms=duration_ms,
                )
                return json.dumps({"result": result}, default=str)
            except TypeError as e:
                duration_ms = int((time.time() - t0) * 1000)
                event_log.log(
                    "script", "error",
                    f"{script_name}{path} failed (chat): {e}",
                    detail={"script": script_name, "endpoint": path, "params": params, "error": str(e), "source": "chat"},
                    duration_ms=duration_ms,
                )
                return json.dumps({"error": f"Invalid parameters: {e}", "expected": ep.parameters})
            except Exception as e:
                duration_ms = int((time.time() - t0) * 1000)
                event_log.log(
                    "script", "error",
                    f"{script_name}{path} failed (chat): {e}",
                    detail={"script": script_name, "endpoint": path, "params": params, "error": str(e), "source": "chat"},
                    duration_ms=duration_ms,
                )
                return json.dumps({"error": f"Execution error: {e}"})

        elif name == "list_services":
            await docker_manager.refresh_all_statuses()
            services = service_registry.list_all()
            result = []
            for s in services:
                result.append({
                    "name": s.name,
                    "description": s.description,
                    "status": s.status.value,
                    "url": s.url,
                    "ports": s.config.ports,
                    "gpu": s.config.gpu,
                    "error": s.error,
                })
            return json.dumps(result, indent=2)

        elif name == "start_service":
            svc_name = input["name"]
            service = service_registry.get(svc_name)
            if not service:
                return json.dumps({"error": f"Service '{svc_name}' not found"})
            if service.type != ServiceType.DOCKER:
                return json.dumps({"error": "Only Docker services can be started"})
            if not await docker_manager.check_docker_available():
                return json.dumps({"error": "Docker is not available"})
            success = await docker_manager.start_service(service)
            service = service_registry.get(svc_name)
            return json.dumps({
                "status": service.status.value,
                "message": "Service started" if success else f"Failed to start: {service.error}",
            })

        elif name == "stop_service":
            svc_name = input["name"]
            service = service_registry.get(svc_name)
            if not service:
                return json.dumps({"error": f"Service '{svc_name}' not found"})
            if service.type != ServiceType.DOCKER:
                return json.dumps({"error": "Only Docker services can be stopped"})
            success = await docker_manager.stop_service(service)
            service = service_registry.get(svc_name)
            return json.dumps({
                "status": service.status.value,
                "message": "Service stopped" if success else f"Failed to stop: {service.error}",
            })

        elif name == "restart_service":
            svc_name = input["name"]
            service = service_registry.get(svc_name)
            if not service:
                return json.dumps({"error": f"Service '{svc_name}' not found"})
            await docker_manager.stop_service(service)
            success = await docker_manager.start_service(service)
            service = service_registry.get(svc_name)
            return json.dumps({
                "status": service.status.value,
                "message": "Service restarted" if success else f"Failed to restart: {service.error}",
            })

        elif name == "get_service_logs":
            svc_name = input["name"]
            lines = input.get("lines", 50)
            service = service_registry.get(svc_name)
            if not service:
                return json.dumps({"error": f"Service '{svc_name}' not found"})
            logs = await docker_manager.get_logs(service, lines)
            return json.dumps({"name": svc_name, "logs": logs})

        elif name == "list_scheduled_tasks":
            tasks = task_scheduler.list_tasks()
            return json.dumps(tasks, indent=2, default=str)

        elif name == "create_scheduled_task":
            try:
                task = task_scheduler.create_task(
                    name=input["name"],
                    cron=input["cron"],
                    script_name=input["script_name"],
                    endpoint_path=input["endpoint_path"],
                    params=input.get("params"),
                    enabled=input.get("enabled", True),
                )
                return json.dumps({"status": "created", "task": task}, default=str)
            except (ValueError, KeyError) as e:
                return json.dumps({"error": str(e)})

        elif name == "toggle_scheduled_task":
            try:
                task = task_scheduler.update_task(input["task_id"], enabled=input["enabled"])
                return json.dumps({"status": "updated", "task": task}, default=str)
            except KeyError as e:
                return json.dumps({"error": str(e)})

        elif name == "delete_scheduled_task":
            try:
                task_scheduler.delete_task(input["task_id"])
                return json.dumps({"status": "deleted", "task_id": input["task_id"]})
            except KeyError as e:
                return json.dumps({"error": str(e)})

        else:
            return json.dumps({"error": f"Unknown tool: {name}"})

    except Exception as e:
        return json.dumps({"error": str(e)})


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


@router.post("/")
async def chat(request: ChatRequest, user: dict = Depends(require_admin)):
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        from fastapi.responses import JSONResponse

        return JSONResponse(
            status_code=503,
            content={"detail": "ANTHROPIC_API_KEY is not configured. Set it in the API Keys section."},
        )

    import anthropic

    client = anthropic.AsyncAnthropic(api_key=api_key)

    messages = [{"role": m.role, "content": m.content} for m in request.messages]

    async def event_stream():
        nonlocal messages

        while True:
            # Stream a response from Claude
            collected_text = ""
            tool_uses = []
            stop_reason = None

            async with client.messages.stream(
                model="claude-sonnet-4-20250514",
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                messages=messages,
                tools=TOOLS,
            ) as stream:
                async for event in stream:
                    if event.type == "content_block_start":
                        if event.content_block.type == "tool_use":
                            tool_uses.append(
                                {
                                    "id": event.content_block.id,
                                    "name": event.content_block.name,
                                    "input_json": "",
                                }
                            )
                            yield f"event: tool_start\ndata: {json.dumps({'tool': event.content_block.name, 'id': event.content_block.id})}\n\n"

                    elif event.type == "content_block_delta":
                        if event.delta.type == "text_delta":
                            collected_text += event.delta.text
                            yield f"event: text\ndata: {json.dumps({'text': event.delta.text})}\n\n"
                        elif event.delta.type == "input_json_delta":
                            if tool_uses:
                                tool_uses[-1]["input_json"] += event.delta.partial_json

                final_message = await stream.get_final_message()
                stop_reason = final_message.stop_reason

            # If no tool use, we're done
            if stop_reason != "tool_use":
                yield f"event: done\ndata: {json.dumps({'stop_reason': stop_reason})}\n\n"
                return

            # Process tool calls
            # Build the assistant message content blocks
            assistant_content = []
            if collected_text:
                assistant_content.append({"type": "text", "text": collected_text})
            for tu in tool_uses:
                try:
                    tool_input = json.loads(tu["input_json"]) if tu["input_json"] else {}
                except json.JSONDecodeError:
                    tool_input = {}
                assistant_content.append(
                    {
                        "type": "tool_use",
                        "id": tu["id"],
                        "name": tu["name"],
                        "input": tool_input,
                    }
                )

            messages.append({"role": "assistant", "content": assistant_content})

            # Execute each tool and collect results
            tool_results = []
            for tu in tool_uses:
                try:
                    tool_input = json.loads(tu["input_json"]) if tu["input_json"] else {}
                except json.JSONDecodeError:
                    tool_input = {}

                result = await _execute_tool(tu["name"], tool_input)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tu["id"],
                        "content": result,
                    }
                )
                yield f"event: tool_result\ndata: {json.dumps({'id': tu['id'], 'tool': tu['name'], 'result': result})}\n\n"

            messages.append({"role": "user", "content": tool_results})

            # Continue the loop to get Claude's next response

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
