"""Decorator-based registry with builtin module discovery."""
import importlib
import pkgutil
from typing import Any, Callable


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Any] = {}

    def register(self, name: str | None = None) -> Callable[[Any], Any]:
        def decorator(tool: Any) -> Any:
            self.add(tool, name)
            return tool
        return decorator

    def add(self, tool: Any, name: str | None = None) -> None:
        self._tools[name or tool.name] = tool

    def get(self, name: str) -> Any:
        return self._tools[name]

    def export(self) -> list[Any]:
        return list(self._tools.values())

    def discover(self) -> None:
        package = f"{__package__}.builtin"
        module = importlib.import_module(package)
        for info in pkgutil.iter_modules(module.__path__, package + "."):
            importlib.import_module(info.name)


registry = ToolRegistry()
