import importlib.util
import inspect
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any, Callable
from functools import wraps


@dataclass
class Endpoint:
    name: str
    path: str
    method: str  # GET, POST
    handler: Callable
    description: str
    parameters: list[dict]  # List of parameter info
    script_name: str


@dataclass
class Script:
    name: str
    path: Path
    description: str
    endpoints: list[Endpoint] = field(default_factory=list)
    error: str | None = None


# Decorator for marking functions as endpoints
def endpoint(path: str = "", method: str = "POST", description: str = ""):
    """Decorator to mark a function as an API endpoint.

    Usage:
        @endpoint("/cosine", method="POST", description="Calculate cosine similarity")
        def cosine_similarity(vec1: list[float], vec2: list[float]) -> float:
            ...
    """
    def decorator(func: Callable) -> Callable:
        func._endpoint_info = {
            "path": path or f"/{func.__name__}",
            "method": method.upper(),
            "description": description or func.__doc__ or "",
        }
        return func
    return decorator


class ScriptLoader:
    """Loads Python scripts and extracts endpoints."""

    def __init__(self, scripts_dir: Path):
        self.scripts_dir = scripts_dir
        self._scripts: dict[str, Script] = {}

    def load_all(self) -> dict[str, Script]:
        """Load all Python scripts from the scripts directory."""
        self._scripts.clear()

        if not self.scripts_dir.exists():
            self.scripts_dir.mkdir(parents=True, exist_ok=True)
            return self._scripts

        for script_path in self.scripts_dir.glob("*.py"):
            if script_path.name.startswith("_"):
                continue
            self._load_script(script_path)

        return self._scripts

    def _load_script(self, script_path: Path) -> Script | None:
        """Load a single script and extract its endpoints."""
        script_name = script_path.stem

        try:
            # Load the module dynamically
            spec = importlib.util.spec_from_file_location(script_name, script_path)
            if spec is None or spec.loader is None:
                raise ImportError(f"Could not load spec for {script_path}")

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Get module description
            description = module.__doc__ or f"Endpoints from {script_name}.py"

            # Find all endpoint-decorated functions
            endpoints = []
            for name, obj in inspect.getmembers(module):
                if callable(obj) and hasattr(obj, "_endpoint_info"):
                    info = obj._endpoint_info

                    # Extract parameter info from function signature
                    sig = inspect.signature(obj)
                    parameters = []
                    for param_name, param in sig.parameters.items():
                        param_info = {
                            "name": param_name,
                            "type": str(param.annotation) if param.annotation != inspect.Parameter.empty else "any",
                            "required": param.default == inspect.Parameter.empty,
                        }
                        if param.default != inspect.Parameter.empty:
                            param_info["default"] = param.default
                        parameters.append(param_info)

                    endpoints.append(Endpoint(
                        name=name,
                        path=info["path"],
                        method=info["method"],
                        handler=obj,
                        description=info["description"],
                        parameters=parameters,
                        script_name=script_name,
                    ))

            script = Script(
                name=script_name,
                path=script_path,
                description=description.strip(),
                endpoints=endpoints,
            )
            self._scripts[script_name] = script
            return script

        except Exception as e:
            script = Script(
                name=script_name,
                path=script_path,
                description="",
                error=str(e),
            )
            self._scripts[script_name] = script
            return script

    def get_script(self, name: str) -> Script | None:
        """Get a script by name."""
        return self._scripts.get(name)

    def list_scripts(self) -> list[Script]:
        """List all loaded scripts."""
        return list(self._scripts.values())

    def get_all_endpoints(self) -> list[Endpoint]:
        """Get all endpoints from all scripts."""
        endpoints = []
        for script in self._scripts.values():
            endpoints.extend(script.endpoints)
        return endpoints

    def find_endpoint(self, script_name: str, path: str) -> Endpoint | None:
        """Find an endpoint by script name and path."""
        script = self._scripts.get(script_name)
        if not script:
            return None

        for ep in script.endpoints:
            if ep.path == path or ep.path == f"/{path}":
                return ep
        return None

    def reload_script(self, name: str) -> Script | None:
        """Reload a specific script."""
        script = self._scripts.get(name)
        if script:
            return self._load_script(script.path)
        return None

    def reload_all(self) -> dict[str, Script]:
        """Reload all scripts."""
        return self.load_all()
