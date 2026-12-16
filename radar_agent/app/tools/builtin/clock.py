from datetime import datetime
from langchain.tools import tool
from ..registry import registry


@registry.register()
@tool
def get_current_time() -> str:
    """返回当前本地时间。"""
    return datetime.now().astimezone().isoformat(timespec="seconds")
