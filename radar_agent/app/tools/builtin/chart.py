"""Chart data tool for conversation artifacts."""
import json
import logging
from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ..registry import registry
from ..store import DataKind, DataStore

logger = logging.getLogger(__name__)


class ChartArgs(BaseModel):
    data_ref: str = Field(description="视图工具返回的展示数据 data_ref。")
    title: str = Field(min_length=1, description="图表标题。")
    chart_type: Literal["line", "bar", "pie"] = Field(description="图表类型：line、bar 或 pie。")


def make_chart_tool(store: DataStore):
    @registry.register()
    @tool("create_chart", args_schema=ChartArgs, response_format="content_and_artifact")
    def create_chart(data_ref: str, title: str, chart_type: str) -> tuple[str, dict | None]:
        """根据展示数据生成折线图、柱状图或饼图。用户要求图表展示时调用。依赖视图工具返回的 data_ref，不负责查询和聚合。"""
        logger.info("create_chart %s", json.dumps({
            "data_ref": data_ref,
            "title": title,
            "chart_type": chart_type,
        }, ensure_ascii=False))
        try:
            item = store.get(data_ref)
        except KeyError:
            return ("找不到该 data_ref。", None)
        if item["kind"] != DataKind.VIEW:
            return ("该 data_ref 不是展示数据，请先调用对应业务的视图工具。", None)
        data = item["payload"]
        chart = {
            "type": "chart",
            "chart_type": chart_type,
            "title": title,
            "categories": data["categories"],
            "series": data["series"],
            "x_axis_name": data["x_axis_name"],
            "y_axis_name": data["y_axis_name"],
            "unit": data["unit"],
        }
        return (f"已生成图表：{title}", chart)

    return create_chart
