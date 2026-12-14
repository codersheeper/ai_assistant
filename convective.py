"""从本地 Redis 查询最近一天的强对流天气。"""

import json
import sys
from datetime import datetime, timedelta, timezone

import redis

REDIS_HOST = "127.0.0.1"
REDIS_PORT = 6379
PRODUCTS = (
    ("COMP_NUAM_HI", "冰雹"),
    ("COMP_NUAM_TS", "雷暴大风"),
    ("COMP_NUAM_TVS", "龙卷"),
    ("COMP_NUAM_OHP", "短时强降水"),
)


def find_recent_convective_day(site: str, days: int = 7) -> dict:
    """查询指定站点最近 days 个世界时自然日内离今天最近的强对流日期。站点号必须传入。"""
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

    by_date = {}
    for prod_name, weather_type in PRODUCTS:
        key = f"WPD::JsonProdInfo_{site}_{prod_name}"
        members = client.zrangebyscore(key, int(start.timestamp()), int(now.timestamp()))
        for member in members:
            payload = json.loads(member)
            event_date = datetime.fromtimestamp(payload["VolStartTime"], timezone.utc).date().isoformat()
            by_date.setdefault(event_date, set()).add(weather_type)

    if not by_date:
        return {
            "found": False,
            "date": "",
            "types": [],
            "region": site,
            "summary": "",
            "searched_days": days,
        }

    date = max(by_date)
    types = [weather_type for _, weather_type in PRODUCTS if weather_type in by_date[date]]
    return {
        "found": True,
        "date": date,
        "types": types,
        "region": site,
        "summary": f"{site} 出现{'、'.join(types)}",
        "searched_days": days,
    }


if __name__ == "__main__":
    print(json.dumps(find_recent_convective_day(sys.argv[1]), ensure_ascii=False, indent=2))
