"""Table data tool for conversation artifacts."""
import json
import logging

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ..registry import registry
from ..store import DataKind, DataStore

logger = logging.getLogger(__name__)


class TableArgs(BaseModel):
    data_ref: str = Field(description="视图工具返回的展示数据 data_ref。")
    title: str = Field(min_length=1, description="表格标题。")


def make_table_tool(store: DataStore):
    @registry.register()
    @tool("create_table", args_schema=TableArgs, response_format="content_and_artifact")
    def create_table(data_ref: str, title: str) -> tuple[str, dict | None]:
        """根据展示数据生成表格。用户要求表格展示时调用。依赖视图工具返回的 data_ref，不负责查询和聚合。"""
        logger.info("create_table %s", json.dumps({"data_ref": data_ref, "title": title}, ensure_ascii=False))
        try:
            item = store.get(data_ref)
        except KeyError:
            return ("找不到该 data_ref。", None)
        if item["kind"] != DataKind.VIEW:
            return ("该 data_ref 不是展示数据，请先调用对应业务的视图工具。", None)
        data = item["payload"]
        table = {
            "type": "table",
            "title": title,
            "columns": data["columns"],
            "rows": data["rows"],
        }
        return (f"已生成表格：{title}", table)

    return create_table
