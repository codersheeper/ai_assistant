"""Runtime tool dependencies."""
from dataclasses import dataclass
from typing import Any


@dataclass
class ToolContext:
    current_user: str = "local"
    data_store: Any = None
    knowledge_base: Any = None
    business_client: Any = None  # EXTEND: inject domain service clients here.
