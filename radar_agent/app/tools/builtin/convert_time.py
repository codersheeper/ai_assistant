import json
import logging
from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from langchain_core.tools import tool
from pydantic import BaseModel, Field, model_validator

from ..registry import registry

logger = logging.getLogger(__name__)
SHANGHAI = ZoneInfo("Asia/Shanghai")


class TimeArgs(BaseModel):
    range_type: Literal[
        "today", "yesterday", "day_before_yesterday",
        "last_days", "last_weeks", "last_months", "last_year",
        "date",
    ] = Field(description="时间范围类型：today、yesterday、day_before_yesterday、last_days、last_weeks、last_months、last_year、date。指定某一天或日期区间时使用 date。")
    count: int | None = Field(default=None, ge=1, description="仅最近 N 天、周、月时填写 N。")
    start_date: date | None = Field(default=None, description="仅 range_type 为 date 时填写，格式 YYYY-MM-DD。")
    end_date: date | None = Field(default=None, description="仅日期区间时填写结束日，格式 YYYY-MM-DD。不传则与 start_date 同一天。")

    @model_validator(mode="after")
    def validate_range(self):
        if self.range_type == "date":
            if self.start_date is None:
                raise ValueError("指定日期需要 start_date")
            if self.count is not None:
                raise ValueError("指定日期不接受 count")
            if self.end_date is not None and self.end_date < self.start_date:
                raise ValueError("end_date 不能早于 start_date")
            return self
        if self.start_date is not None or self.end_date is not None:
            raise ValueError("该范围不接受 start_date 或 end_date")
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
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, int]:
    """将今天、昨天、最近 N 天、指定日期区间转换为 Unix 秒起止时间。查询工具需要时间范围时调用。"""
    logger.info("convert_time %s", json.dumps({
        "range_type": range_type,
        "count": count,
        "start_date": start_date,
        "end_date": end_date,
    }, ensure_ascii=False, default=str))
    if range_type == "date":
        start = datetime.combine(start_date, time.min, SHANGHAI)
        end = datetime.combine(end_date or start_date, time.min, SHANGHAI) + timedelta(days=1) - timedelta(seconds=1)
        return {"start_time": int(start.timestamp()), "end_time": int(end.timestamp())}

    now = datetime.now(SHANGHAI)
    if range_type in {"today", "yesterday", "day_before_yesterday"}:
        offset = {"today": 0, "yesterday": 1, "day_before_yesterday": 2}[range_type]
        start = datetime.combine(now.date() - timedelta(days=offset), time.min, SHANGHAI)
        end = start + timedelta(days=1) - timedelta(seconds=1)
    else:
        unit_days = {"last_days": 1, "last_weeks": 7, "last_months": 30, "last_year": 365}[range_type]
        end = now
        start = end - timedelta(days=unit_days * (1 if count is None else count))

    return {"start_time": int(start.timestamp()), "end_time": int(end.timestamp())}
