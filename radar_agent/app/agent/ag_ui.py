"""AG-UI event stream generation."""
import asyncio
import json
from collections.abc import AsyncIterator
from uuid import uuid4

from ag_ui.core import (
    PROTOCOL_VERSION,
    RunFinishedCancelledOutcome,
    RunFinishedEvent,
    RunStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
)
from ag_ui.encoder import EventEncoder

from .assistant import RadarAssistant


async def stream_events(
    assistant: RadarAssistant,
    text: str,
    thread_id: str,
    run_id: str,
    cancel_event: asyncio.Event,
) -> AsyncIterator[str]:
    encoder = EventEncoder()
    yield encoder.encode(RunStartedEvent(
        threadId=thread_id,
        runId=run_id,
        protocolVersion=PROTOCOL_VERSION,
    ))
    result = await assistant.chat(text, cancel_event=cancel_event)
    if result.cancelled:
        yield encoder.encode(RunFinishedEvent(
            threadId=thread_id,
            runId=run_id,
            outcome=RunFinishedCancelledOutcome(),
        ))
        return

    message_id = str(uuid4())
    yield encoder.encode(TextMessageStartEvent(messageId=message_id, role="assistant"))
    for render in result.renders:
        tool_call_id = render["id"]
        yield encoder.encode(ToolCallStartEvent(
            toolCallId=tool_call_id,
            toolCallName=render["name"],
            parentMessageId=message_id,
        ))
        yield encoder.encode(ToolCallArgsEvent(
            toolCallId=tool_call_id,
            delta=json.dumps(render["args"], ensure_ascii=False),
        ))
        yield encoder.encode(ToolCallEndEvent(toolCallId=tool_call_id))
        yield encoder.encode(ToolCallResultEvent(
            messageId=str(uuid4()),
            toolCallId=tool_call_id,
            content=json.dumps(render["artifact"], ensure_ascii=False),
        ))
    yield encoder.encode(TextMessageContentEvent(messageId=message_id, delta=result.text))
    yield encoder.encode(TextMessageEndEvent(messageId=message_id))
    yield encoder.encode(RunFinishedEvent(threadId=thread_id, runId=run_id))
