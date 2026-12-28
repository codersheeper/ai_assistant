"""Redis-backed strong-convection query service."""
from collections import defaultdict
from datetime import datetime
from typing import Any, Protocol
from zoneinfo import ZoneInfo
import redis
from redis import Redis
from ..config import RedisSettings

SHANGHAI = ZoneInfo("Asia/Shanghai")


class StrongConvectionQuery(Protocol):
    def query(self, *, site: str | None = None,
              start_time: str | None = None, end_time: str | None = None) -> dict[str, Any]: ...
            
''' 
强对流天气查询服务
'''
class StrongConvectionQueryService:

    WEATHER_TYPES = (
        {"type_code": "HI", "type_name": "冰雹"},
        {"type_code": "TS", "type_name": "雷暴大风"},
        {"type_code": "TVS", "type_name": "龙卷"},
        {"type_code": "HR", "type_name": "强降水"},
    )

    def __init__(self, settings: RedisSettings, client: Redis | None = None) -> None:
        self.settings = settings
        self.client = client or redis.Redis(
            host=settings.host, port=settings.port, db=settings.db,
            username=settings.username, password=settings.password,
            socket_timeout=settings.timeout, decode_responses=True,
        )

    def is_healthy(self) -> bool:
        return bool(self.client.ping())

    def _selected_weather_types(self, weather_types: list[str] | None) -> list[dict[str, str]]:
        """Use the requested type codes, or every type when none are given."""
        if not weather_types:
            return list(self.WEATHER_TYPES)
        wanted = {code.strip().upper() for code in weather_types if code and code.strip()}
        if not wanted:
            return list(self.WEATHER_TYPES)
        return [item for item in self.WEATHER_TYPES if item["type_code"] in wanted]

    def query_strong_convection_data(self, *, site: str | None = None,
              start_time: str | None = None, end_time: str | None = None,
              weather_types: list[str] | None = None) -> dict[str, Any]:
        
        if not site or not site.strip():
            raise ValueError("site 不能为空；请先查询并传入一个雷达站点编号")
        if start_time is None or end_time is None:
            raise ValueError("start_time 和 end_time 都必须提供")

        site = site.strip()
        selected = self._selected_weather_types(weather_types)
        weather_results: list[dict[str, Any]] = []

        for weather_type in selected:
            key = f"WPD::ProductInfo_{site}_66_COMP_NUAM_{weather_type['type_code']}"
            rows = self.client.zrangebyscore(key, start_time, end_time, withscores=True)
            records = [int(float(score)) for _, score in rows]

            if not records:
                continue

            weather_results.append(
                {
                    "type_code": weather_type['type_code'],
                    "type_name": weather_type['type_name'],
                    "count": len(records),
                    "start_time": datetime.fromtimestamp(records[0], SHANGHAI).strftime("%Y-%m-%d %H:%M:%S"),
                    "end_time": datetime.fromtimestamp(records[-1], SHANGHAI).strftime("%Y-%m-%d %H:%M:%S"),
                    "timestamps": records,
                }
            )

        total_count = sum(item["count"] for item in weather_results)
        site_results = []
        if total_count:
            site_results.append(
                {
                    "site_code": site,
                    "total_count": total_count,
                    "weather_types": weather_results,
                }
            )

        return {
            "status": "ok",
            "query": {
                "start_time": start_time,
                "end_time": end_time,
                "site": site,
                "weather_types": [item["type_code"] for item in selected],
            },
            "sites": site_results,
        }


def summarize_strong_convection(result: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": result["status"],
        "query": result["query"],
        "sites": [
            {
                "site_code": site["site_code"],
                "total_count": site["total_count"],
                "weather_types": [
                    {key: item[key] for key in ("type_code", "type_name", "count", "start_time", "end_time")}
                    for item in site["weather_types"]
                ],
            }
            for site in result["sites"]
        ],
    }


def list_strong_convection_records(
    result: dict[str, Any],
    site_code: str | None = None,
    weather_type: str | None = None,
) -> list[dict[str, str]]:
    records = []
    for site in result["sites"]:
        if site_code and site["site_code"] != site_code:
            continue
        for item in site["weather_types"]:
            if weather_type and item["type_code"] != weather_type:
                continue
            for timestamp in item["timestamps"]:
                records.append({
                    "site_code": site["site_code"],
                    "type_code": item["type_code"],
                    "type_name": item["type_name"],
                    "time": datetime.fromtimestamp(timestamp, SHANGHAI).strftime("%Y-%m-%d %H:%M:%S"),
                })
    return records


def aggregate_strong_convection(result: dict[str, Any], group_by: str) -> dict[str, Any]:
    records = list_strong_convection_records(result)
    type_names = list(dict.fromkeys(record["type_name"] for record in records))
    site_codes = list(dict.fromkeys(record["site_code"] for record in records))

    if group_by == "day":
        days = sorted({record["time"][:10] for record in records})
        counts = defaultdict(lambda: defaultdict(int))
        for record in records:
            counts[record["time"][:10]][record["type_name"]] += 1
        return {
            "columns": ["日期", *type_names],
            "rows": [[day, *[counts[day][name] for name in type_names]] for day in days],
            "categories": days,
            "series": [{"name": name, "data": [counts[day][name] for day in days]} for name in type_names],
            "x_axis_name": "日期",
            "y_axis_name": "次数",
            "unit": "次",
        }

    if group_by == "site":
        counts = defaultdict(lambda: defaultdict(int))
        for record in records:
            counts[record["site_code"]][record["type_name"]] += 1
        return {
            "columns": ["站点", *type_names, "合计"],
            "rows": [
                [site, *[counts[site][name] for name in type_names], sum(counts[site].values())]
                for site in site_codes
            ],
            "categories": site_codes,
            "series": [{"name": name, "data": [counts[site][name] for site in site_codes]} for name in type_names],
            "x_axis_name": "站点",
            "y_axis_name": "次数",
            "unit": "次",
        }

    type_counts = defaultdict(int)
    for site in result["sites"]:
        for item in site["weather_types"]:
            type_counts[item["type_name"]] += item["count"]
    return {
        "columns": ["站点", "天气类型", "次数", "开始时间", "结束时间"],
        "rows": [
            [site["site_code"], item["type_name"], item["count"], item["start_time"], item["end_time"]]
            for site in result["sites"]
            for item in site["weather_types"]
        ],
        "categories": type_names,
        "series": [{"name": "次数", "data": [type_counts[name] for name in type_names]}],
        "x_axis_name": "天气类型",
        "y_axis_name": "次数",
        "unit": "次",
    }
