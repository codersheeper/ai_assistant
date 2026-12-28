import json
from datetime import datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from langchain_core.tools import tool
from pydantic import BaseModel, Field, model_validator

from ..registry import registry

SHANGHAI = ZoneInfo("Asia/Shanghai")


class TimeArgs(BaseModel):
    range_type: Literal[
        "today", "yesterday", "day_before_yesterday",
        "last_days", "last_weeks", "last_months", "last_year",
    ] = Field(description="时间范围类型：today、yesterday、day_before_yesterday、last_days、last_weeks、last_months、last_year。")
    count: int | None = Field(default=None, ge=1, description="仅最近 N 天、周、月时填写 N。")

    @model_validator(mode="after")
    def validate_range(self):
        if self.range_type in {"last_days", "last_weeks", "last_months"}:
            if self.count is None:
                raise ValueError("最近N天/周/月需要 count")
        elif self.count is not None:
            raise ValueError("该范围不接受 count")
        return self


@registry.register()
@tool(args_schema=TimeArgs)
def convert_time(
    range_type: str,
    count: int | None = None,
) -> dict[str, int]:
    """将今天、昨天、最近 N 天等时间描述转换为 Unix 秒起止时间。查询工具需要时间范围时调用。"""
    print("调用工具: convert_time")
    print("参数:", json.dumps({"range_type": range_type, "count": count}, ensure_ascii=False))
    now = datetime.now(SHANGHAI)
    if range_type in {"today", "yesterday", "day_before_yesterday"}:
        offset = {"today": 0, "yesterday": 1, "day_before_yesterday": 2}[range_type]
        start = datetime.combine(now.date() - timedelta(days=offset), time.min, SHANGHAI)
        end = start + timedelta(days=1) - timedelta(seconds=1)
    else:
        days = {"last_days": 1, "last_weeks": 7, "last_months": 30, "last_year": 365}
        end = now
        start = end - timedelta(days=days[range_type] * (count or 1))

    return {"start_time": int(start.timestamp()), "end_time": int(end.timestamp())}
