"""Table data tool for conversation artifacts."""
import json

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ..registry import registry


class TableArgs(BaseModel):
    title: str = Field(min_length=1, description="表格标题。")
    columns: list[str] = Field(min_length=1, description="表格列名。")
    rows: list[list[str | int | float | bool | None]] = Field(
        min_length=1,
        description="表格数据行。每行的值按 columns 顺序排列，数量必须与列数相同。",
    )


@registry.register()
@tool("create_table", args_schema=TableArgs, response_format="content_and_artifact")
def create_table(
    title: str,
    columns: list[str],
    rows: list[list[str | int | float | bool | None]],
) -> tuple[str, dict]:
    """根据已有工具结果生成对话表格。只能使用已有数据，不得估算或编造。"""
    print("调用工具: create_table")
    print("参数:", json.dumps({
        "title": title,
        "columns": columns,
        "rows": rows,
    }, ensure_ascii=False))
    if any(len(row) != len(columns) for row in rows):
        raise ValueError("每行的数据数量必须与 columns 一致")
    table = {
        "type": "table",
        "title": title,
        "columns": columns,
        "rows": rows,
    }
    return (f"已生成表格：{title}", table)
