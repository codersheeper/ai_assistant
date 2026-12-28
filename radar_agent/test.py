"""调用强对流查询。时间为 Asia/Shanghai 的 Unix 秒。"""
import json

from radar_agent.app.config import RedisSettings
from radar_agent.app.services.strong_convection import StrongConvectionQueryService

site = "Z9571"
start_time = "1795040820"
end_time = "1795058460"

print("查询参数:", {"site": site, "start_time": start_time, "end_time": end_time})
service = StrongConvectionQueryService(RedisSettings())
result = service.query_strong_convection_data(site=site, start_time=start_time, end_time=end_time)
print("查询结果:", json.dumps(result, ensure_ascii=False, indent=2))
