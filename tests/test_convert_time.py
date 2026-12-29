"""输入自然语言，由模型提取时间参数并调用 convert_time，打印 Unix 秒。"""
from datetime import datetime
from zoneinfo import ZoneInfo

from radar_agent.app.config import get_settings
from radar_agent.app.llm.factory import build_llm
from radar_agent.app.tools.builtin.convert_time import convert_time

SHANGHAI = ZoneInfo("Asia/Shanghai")
SYSTEM_PROMPT = """你只负责从用户的话里提取时间范围，并调用 convert_time。
今天、昨天、前天分别使用 today、yesterday、day_before_yesterday。
最近N天、最近N周、最近N月分别使用 last_days、last_weeks、last_months，并填写 count。
最近一年使用 last_year。
指定某一天或日期区间使用 date，并填写 start_date，区间再填写 end_date，格式 YYYY-MM-DD。
必须调用 convert_time，不要自己计算 Unix 秒。"""


def format_unix(ts: int) -> str:
    return datetime.fromtimestamp(ts, SHANGHAI).strftime("%Y-%m-%d %H:%M:%S")


def main() -> None:
    llm = build_llm(get_settings().llm).bind_tools([convert_time])
    print("输入自然语言时间描述，例如：最近两周。空行或 /exit 退出。")
    while True:
        text = input("> ").strip()
        if not text or text == "/exit":
            break

        message = llm.invoke([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ])
        calls = getattr(message, "tool_calls", None) or []
        if not calls:
            print("模型没有调用 convert_time。")
            if message.content:
                print(message.content)
            continue

        for call in calls:
            args = call.get("args", {})
            print("提取参数:", args)
            result = convert_time.invoke(args)
            print("start_time:", result["start_time"], format_unix(result["start_time"]))
            print("end_time:", result["end_time"], format_unix(result["end_time"]))


if __name__ == "__main__":
    main()
