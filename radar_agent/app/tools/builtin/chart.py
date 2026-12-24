"""Chart data tool for conversation artifacts."""
import json
from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ..registry import registry


class ChartSeries(BaseModel):
    name: str = Field(description="数据系列名称，例如强降水次数。")
    data: list[int | float] = Field(min_length=1, description="与 categories 一一对应的数据。")


class ChartArgs(BaseModel):
    title: str = Field(min_length=1, description="图表标题。")
    chart_type: Literal["line", "bar", "pie"] = Field(description="图表类型。")
    categories: list[str] = Field(min_length=1, description="分类或横轴标签。")
    series: list[ChartSeries] = Field(min_length=1, description="数据系列。")
    x_axis_name: str | None = Field(default=None, description="横轴名称，饼图不使用。")
    y_axis_name: str | None = Field(default=None, description="纵轴名称，饼图不使用。")
    unit: str | None = Field(default=None, description="数值单位，例如次、个。")


@registry.register()
@tool("create_chart", args_schema=ChartArgs, response_format="content_and_artifact")
def create_chart(
    title: str,
    chart_type: str,
    categories: list[str],
    series: list[ChartSeries],
    x_axis_name: str | None = None,
    y_axis_name: str | None = None,
    unit: str | None = None,
) -> tuple[str, dict]:
    """根据已查询到的统计数据生成对话图表。只能使用已有工具结果中的数据，不得估算或编造。"""
    print("调用工具: create_chart")
    print("参数:", json.dumps({
        "title": title,
        "chart_type": chart_type,
        "categories": categories,
        "series": [item.model_dump() if hasattr(item, "model_dump") else item for item in series],
        "x_axis_name": x_axis_name,
        "y_axis_name": y_axis_name,
        "unit": unit,
    }, ensure_ascii=False))
    if any(len(item.data) != len(categories) for item in series):
        raise ValueError("每个数据系列的 data 长度必须与 categories 一致")
        
    chart = {
        "type": "chart",
        "chart_type": chart_type,
        "title": title,
        "categories": categories,
        "series": [item.model_dump() for item in series],
        "x_axis_name": x_axis_name,
        "y_axis_name": y_axis_name,
        "unit": unit,
    }
    
    return (f"已生成图表：{title}", chart)
