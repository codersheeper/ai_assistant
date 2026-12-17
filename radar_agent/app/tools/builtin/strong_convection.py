import json

from langchain.tools import tool
from pydantic import BaseModel, Field

from ...services.strong_convection import StrongConvectionQueryService
from ..registry import registry


class StrongConvectionArgs(BaseModel):
    sites: list[str] = Field(
        description="要查询的雷达站点编号列表，例如 [\"Z9571\"]。用户未指定站点时传空列表。"
    )
    start_time: str = Field(
        description="查询开始时间，Asia/Shanghai 秒级 Unix 时间戳，例如 1795425300"
    )
    end_time: str = Field(
        description="查询结束时间，Asia/Shanghai 秒级 Unix 时间戳，例如 1795428180"
    )


def make_strong_convection_tool(service: StrongConvectionQueryService):
    @registry.register()
    @tool(
        "query_strong_convection_data",
        description="查询指定站点和时间范围内的强对流天气记录。",
        args_schema=StrongConvectionArgs,
        response_format="content_and_artifact",
    )
    def query_strong_convection_data(
        sites: list[str],
        start_time: str,
        end_time: str,
    ) -> tuple[str, dict]:
        result = service.query_strong_convection_data(
            sites=sites,
            start_time=start_time,
            end_time=end_time,
        )

        if result["status"] != "ok":
            return ("强对流天气查询失败。", result)

        if not result["sites"]:
            return ("指定站点和时间范围内没有强对流天气记录。", result)

        summary = json.dumps(result, ensure_ascii=False)
        return (summary, result)

    return query_strong_convection_data