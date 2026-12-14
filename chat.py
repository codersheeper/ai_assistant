import json

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from fastapi import FastAPI, HTTPException, Query

from convective import find_recent_convective_day

OLLAMA_HOST = "http://127.0.0.1:11434"
MODEL = "richardyoung/qwen3-4b-instruct-2507-abliterated:latest"
SYSTEM = (
    "你是雷达天气助手。 用户询问最近哪一天有强对流时，调用 find_recent_convective_day。"
    "站点号必须来自用户问题，例如 Z9571；用户没说站点时不要调用工具，直接说明需要提供站点号。"
    "日期和天气类型只能使用工具返回的 date、types。found 为 false 时说明该站点在查询天数内没有强对流记录。"
    "用中文回答，先给日期。"
)
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "find_recent_convective_day",
            "description": "查询指定雷达站点最近若干个自然日内，离今天最近的强对流日期。",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "向前查询的自然日天数，默认 7"},
                    "site": {"type": "string", "description": "雷达站点号，必须由用户问题提供，没有默认值"},
                },
                "required": ["site"],
            },
        },
    }
]

# Ollama 不校验密钥，但 OpenAI SDK 要求 api_key 非空。
client = OpenAI(base_url=f"{OLLAMA_HOST}/v1", api_key="ollama")

app = FastAPI(title="本地模型问答", version="1.0.0")


def ask_once(question: str) -> str:
    """把问题交给大模型。需要查强对流日期时，由模型调用 Redis 查询函数。"""
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=TOOLS,
        timeout=300,
    )
    message = response.choices[0].message
    if not message.tool_calls:
        return message.content or ""

    messages.append(message.model_dump())
    for call in message.tool_calls:
        result = find_recent_convective_day(**json.loads(call.function.arguments))
        messages.append({
            "role": "tool",
            "tool_call_id": call.id,
            "content": json.dumps(result, ensure_ascii=False),
        })
    response = client.chat.completions.create(model=MODEL, messages=messages, timeout=300)
    return response.choices[0].message.content or ""


@app.get("/ask")
def ask(
    question: str = Query(..., min_length=1, description="要向本地模型提出的问题"),
) -> dict[str, str]:
    """用 GET 向本地 Ollama 模型提问，返回答案。"""
    text = question.strip()
    if not text:
        raise HTTPException(status_code=400, detail="问题不能为空")

    try:
        answer = ask_once(text)
    except APIConnectionError as exc:
        raise HTTPException(status_code=503, detail=f"无法连接本地 Ollama：{exc}") from exc
    except (APITimeoutError, APIStatusError) as exc:
        raise HTTPException(status_code=502, detail=f"模型请求失败：{exc}") from exc

    return {"model": MODEL, "question": text, "answer": answer}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
