"""AG-UI event stream generation."""
from uuid import uuid4

from ag_ui.core import (
    CustomEvent,
    RunFinishedEvent,
    RunStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
)
from ag_ui.encoder import EventEncoder

from .schemas import AgentResult


def stream_events(result: AgentResult, thread_id: str, run_id: str):
    message_id = str(uuid4())
    events = [
        RunStartedEvent(threadId=thread_id, runId=run_id),
        TextMessageStartEvent(messageId=message_id, role="assistant"),
        TextMessageContentEvent(messageId=message_id, delta=result.text),
        TextMessageEndEvent(messageId=message_id),
        *(CustomEvent(name="artifact", value=artifact) for artifact in result.artifacts),
        RunFinishedEvent(threadId=thread_id, runId=run_id),
    ]
    encoder = EventEncoder()
    for event in events:
        yield encoder.encode(event)

