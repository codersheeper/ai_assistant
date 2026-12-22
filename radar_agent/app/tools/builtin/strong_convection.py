import json
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from langchain.tools import tool
from pydantic import BaseModel, Field

from ...services.strong_convection import StrongConvectionQueryService
from ...utils import TimeRangeResolver
from ..registry import registry


class StrongConvectionArgs(BaseModel):
    sites: list[str] = Field(
        min_length=1,
        description=(
            "必填，至少一个雷达站点编号，例如 [\"Z9571\"]。"
            "用户未指定站点时，先调用 query_sites 获取可用站点，再传入站点编号。禁止传空列表。"
        ),
    )
    range_type: Literal[
        "today",
        "yesterday",
        "day_before_yesterday",
        "last_n_days",
        "last_n_weeks",
        "last_n_months",
        "last_year",
    ] = Field(
        description=(
            "查询范围：今天、昨天、前天、最近N天、最近N周、最近N个月、最近一年。"
            "最近三天传 last_n_days 并设置 days=3；最近两周传 last_n_weeks 并设置 weeks=2；"
            "最近一个月传 last_n_months 并设置 months=1。"
        )
    )
    days: int | None = Field(
        default=None,
        ge=1,
        le=365,
        description="仅 range_type=last_n_days 时填写天数，例如最近三天传 3。",
    )
    weeks: int | None = Field(
        default=None,
        ge=1,
        le=52,
        description="仅 range_type=last_n_weeks 时填写周数，例如最近两周传 2。",
    )
    months: int | None = Field(
        default=None,
        ge=1,
        le=12,
        description="仅 range_type=last_n_months 时填写月数，例如最近一个月传 1，最近两个月传 2。",
    )
    weather_types: list[Literal["HI", "OHP", "TS", "TVS"]] | None = Field(
        default=None,
        description=(
            "要查询的天气类型，只能是 HI 冰雹、OHP 强降水、TS 雷暴大风、TVS 龙卷。"
            "只查冰雹传 [\"HI\"]，查多种就传多个代码。用户没指定类型时传空列表，表示查询全部。"
        ),
    )


def make_strong_convection_tool(service: StrongConvectionQueryService):
    time_resolver = TimeRangeResolver()

    @registry.register()
    @tool(
        "query_strong_convection_data",
        args_schema=StrongConvectionArgs,
        response_format="content_and_artifact",
    )
  
    def query_strong_convection_data(
        sites: list[str],
        range_type: str,
        days: int | None = None,
        weeks: int | None = None,
        months: int | None = None,
        weather_types: list[Literal["HI", "OHP", "TS", "TVS"]] | None = None,
    ) -> tuple[str, dict]:
        """按站点、天气类型和相对时间范围查询强对流天气记录。只查用户点名的类型，没点名则查全部。"""
        sites = list(dict.fromkeys(site.strip() for site in sites if site.strip()))
        if not sites:
            return (
                "查询失败：至少需要一个站点编号。",
                {"status": "error", "error": "sites_required"},
            )

        time_range = time_resolver.resolve(range_type, days=days, weeks=weeks, months=months)
        zone = ZoneInfo(time_range.timezone_name)
        start_text = datetime.fromtimestamp(time_range.start_time, zone).strftime("%Y-%m-%d %H:%M:%S")
        end_text = datetime.fromtimestamp(time_range.end_time, zone).strftime("%Y-%m-%d %H:%M:%S")
        print(f"查询时间范围：{start_text} - {end_text}")
        result = service.query_strong_convection_data(
            sites=sites,
            start_time=str(time_range.start_time),
            end_time=str(time_range.end_time),
            weather_types=list(weather_types) if weather_types else None,
        )

        print(result)

        if result["status"] != "ok":
            return ("强对流天气查询失败。", result)

        if not result["sites"]:
            return ("指定站点和时间范围内没有强对流天气记录。", result)

        summary = json.dumps(result, ensure_ascii=False)
        return (summary, result)

    return query_strong_convection_data
