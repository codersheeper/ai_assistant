"""Decorator-based registry with builtin module discovery."""
import importlib, pkgutil
from pathlib import Path
from typing import Any, Callable


class ToolRegistry:
    def __init__(self) -> None: self._tools: dict[str, Any] = {}
    def register(self, name: str | None = None) -> Callable[[Any], Any]:
        def decorator(tool: Any) -> Any:
            self._tools[name or tool.name] = tool; return tool
        return decorator
    def get(self, name: str) -> Any: return self._tools[name]
    def export(self) -> list[Any]: return list(self._tools.values())
    def discover(self) -> None:
        package = f"{__package__}.builtin"
        module = importlib.import_module(package)
        for info in pkgutil.iter_modules(module.__path__, package + "."): importlib.import_module(info.name)


registry = ToolRegistry()
