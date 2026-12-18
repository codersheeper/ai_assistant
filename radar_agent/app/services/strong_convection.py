"""Redis-backed strong-convection query service."""
from datetime import datetime
from typing import Any, Protocol
from zoneinfo import ZoneInfo
import redis
from redis import Redis
from ..config import RedisSettings


class StrongConvectionQuery(Protocol):
    def query(self, *, sites: list[str] | None = None,
              start_time: str | None = None, end_time: str | None = None) -> dict[str, Any]: ...
            
''' 
强对流天气查询服务
'''
class StrongConvectionQueryService:

    WEATHER_TYPES = (
        {"type_code": "HI", "type_name": "冰雹"},
        {"type_code": "TS", "type_name": "雷暴大风"},
        {"type_code": "TVS", "type_name": "龙卷"},
        {"type_code": "OHP", "type_name": "强降水"},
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

    def query_strong_convection_data(self, *, sites: list[str] | None = None,
              start_time: str | None = None, end_time: str | None = None,
              weather_types: list[str] | None = None) -> dict[str, Any]:
        
        if not sites:
            raise ValueError("sites 不能为空；请先查询并传入至少一个雷达站点编号")
        if start_time is None or end_time is None:
            raise ValueError("start_time 和 end_time 都必须提供")

        sites = list(dict.fromkeys(site.strip() for site in sites if site and site.strip()))
        if not sites:
            raise ValueError("sites 中必须至少包含一个有效的雷达站点编号")

        selected = self._selected_weather_types(weather_types)
        site_results: list[dict[str, Any]] = []

        for site in sites:
            weather_results: list[dict[str, Any]] = []

            for weather_type in selected:
                key = f"WPD::ProductInfo_{site}_66_COMP_NUAM_{weather_type['type_code']}"
                rows = self.client.zrangebyscore(key, start_time, end_time, withscores=True)
                records = [int(float(score)) for _, score in rows]

                if not records:
                    continue

                shanghai = ZoneInfo("Asia/Shanghai")
                weather_results.append(
                    {
                        "type_code": weather_type['type_code'],
                        "type_name": weather_type['type_name'],
                        "count": len(records),
                        "start_time": datetime.fromtimestamp(records[0], shanghai).strftime("%Y-%m-%d %H:%M:%S"),
                        "end_time": datetime.fromtimestamp(records[-1], shanghai).strftime("%Y-%m-%d %H:%M:%S"),
                        "timestamps": records,
                    }
                )

            total_count = sum(item["count"] for item in weather_results)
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
                "sites": sites,
                "weather_types": [item["type_code"] for item in selected],
            },
            "sites": site_results,
        }
