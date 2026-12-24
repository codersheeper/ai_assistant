import json
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from ...services.strong_convection import StrongConvectionQueryService
from ..registry import registry


class StrongConvectionArgs(BaseModel):
    sites: list[str] = Field(
        min_length=1,
        description=(
            "必填，至少一个雷达站点编号，例如 [\"Z9571\"]。"
            "用户未指定站点时，先调用 query_sites 获取可用站点，再传入站点编号。禁止传空列表。"
        ),
    )
    start_time: int = Field(description="调用 convert_time 获取的开始时间 Unix 秒。")
    end_time: int = Field(description="调用 convert_time 获取的结束时间 Unix 秒。")
    weather_types: list[Literal["HI", "OHP", "TS", "TVS"]] | None = Field(
        default=None,
        description=(
            "要查询的天气类型，只能是 HI 冰雹、OHP 强降水、TS 雷暴大风、TVS 龙卷。"
            "只查冰雹传 [\"HI\"]，查多种就传多个代码。用户没指定类型时传空列表，表示查询全部。"
        ),
    )


def make_strong_convection_tool(service: StrongConvectionQueryService):
    @registry.register()
    @tool(
        "query_strong_convection_data",
        args_schema=StrongConvectionArgs,
        response_format="content_and_artifact",
    )
  
    def query_strong_convection_data(
        sites: list[str],
        start_time: int,
        end_time: int,
        weather_types: list[Literal["HI", "OHP", "TS", "TVS"]] | None = None,
    ) -> tuple[str, dict]:
        """按站点、天气类型和Unix 秒时间范围查询强对流天气记录。只查传入站号，未传入站号则查全部。"""
        shanghai = ZoneInfo("Asia/Shanghai")
        print("调用工具: query_strong_convection_data")
        print("参数:", json.dumps({
            "sites": sites,
            "start_time": datetime.fromtimestamp(start_time, shanghai).strftime("%Y-%m-%d %H:%M:%S"),
            "end_time": datetime.fromtimestamp(end_time, shanghai).strftime("%Y-%m-%d %H:%M:%S"),
            "weather_types": weather_types,
        }, ensure_ascii=False))
        result = service.query_strong_convection_data(
            sites=sites,
            start_time=str(start_time),
            end_time=str(end_time),
            weather_types=weather_types,
        )

        if result["status"] != "ok":
            return ("强对流天气查询失败。", result)

        if not result["sites"]:
            return ("指定站点和时间范围内没有强对流天气记录。", result)

        summary = json.dumps(result, ensure_ascii=False)
        return (summary, result)

    return query_strong_convection_data
