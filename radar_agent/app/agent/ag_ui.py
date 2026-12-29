"""AG-UI event stream generation."""
import asyncio
from collections.abc import AsyncIterator
from uuid import uuid4

from ag_ui.core import (
    PROTOCOL_VERSION,
    CustomEvent,
    RunFinishedCancelledOutcome,
    RunFinishedEvent,
    RunStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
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
    yield encoder.encode(TextMessageContentEvent(messageId=message_id, delta=result.text))
    yield encoder.encode(TextMessageEndEvent(messageId=message_id))
    for artifact in result.artifacts:
        yield encoder.encode(CustomEvent(name="artifact", value=artifact))
    yield encoder.encode(RunFinishedEvent(threadId=thread_id, runId=run_id))
