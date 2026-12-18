"""Resolve named relative ranges into Redis-ready Unix timestamps."""

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

RangeType = Literal[
    "today",
    "yesterday",
    "day_before_yesterday",
    "last_n_days",
    "last_week",
    "last_month",
    "last_year",
]


@dataclass(frozen=True)
class TimeRange:
    """Resolved query bounds represented as inclusive Unix second scores."""

    start_time: int
    end_time: int
    timezone_name: str


class TimeRangeResolver:
    """Convert model-selected range parameters into UTC Unix timestamps.

    Calendar day ranges use the configured local timezone. Rolling ranges
    (last_week/month/year and last_n_days) end at the current instant.
    """

    _ROLLING_DAYS: dict[str, int] = {
        "last_week": 7,
        "last_month": 30,
        "last_year": 365,
    }

    def __init__(self, timezone_name: str = "Asia/Shanghai") -> None:
        self.timezone = ZoneInfo(timezone_name)

    def resolve(
        self,
        range_type: RangeType,
        *,
        days: int | None = None,
        now: datetime | None = None,
    ) -> TimeRange:
        """Return start/end Unix seconds for a supported relative range."""
        local_now = now or datetime.now(self.timezone)
        if local_now.tzinfo is None:
            local_now = local_now.replace(tzinfo=self.timezone)
        else:
            local_now = local_now.astimezone(self.timezone)

        if range_type in {"today", "yesterday", "day_before_yesterday"}:
            offset = {"today": 0, "yesterday": 1, "day_before_yesterday": 2}[range_type]
            target_date = local_now.date() - timedelta(days=offset)
            local_start = datetime.combine(target_date, time.min, self.timezone)
            local_end = local_start + timedelta(days=1)
        else:
            if range_type == "last_n_days":
                if days is None or not 1 <= days <= 365:
                    raise ValueError("range_type=last_n_days 时 days 必须在 1 到 365 之间")
                day_count = days
            else:
                if days is not None:
                    raise ValueError("只有 range_type=last_n_days 时才能传 days")
                try:
                    day_count = self._ROLLING_DAYS[range_type]
                except KeyError as exc:
                    raise ValueError(f"不支持的时间范围：{range_type}") from exc
            local_end = local_now
            local_start = local_end - timedelta(days=day_count)

        # Convert local boundaries to UTC before deriving Unix scores.
        start_utc = local_start.astimezone(timezone.utc)
        end_utc = local_end.astimezone(timezone.utc)
        return TimeRange(
            start_time=int(start_utc.timestamp()),
            end_time=int(end_utc.timestamp()),
            timezone_name=self.timezone.key,
        )
