"""Single-user conversation memory trimmed by complete user turns."""
import json
from pathlib import Path
from typing import Any, Sequence


class ShortTermMemory:
    def __init__(self, max_turns: int = 20, persist: bool = False, path: Path = Path("data/memory.json")) -> None:
        self.max_turns = max_turns
        self.persist = persist
        self.path = path
        self._messages: list[Any] = []
        if persist and path.exists():
            self._messages = json.loads(path.read_text(encoding="utf-8"))

    def load(self) -> list[Any]:
        return list(self._messages)

    def append(self, messages: Sequence[Any]) -> None:
        self._messages.extend(messages)
        user_indexes = [
            index
            for index, message in enumerate(self._messages)
            if message.get("type") == "human" or message.get("role") == "user"
        ]
        if len(user_indexes) > self.max_turns:
            self._messages = self._messages[user_indexes[-self.max_turns]:]
        if self.persist:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._messages, ensure_ascii=False, default=str), encoding="utf-8")

    def clear(self) -> None:
        self._messages.clear()
        if self.persist:
            self.path.unlink(missing_ok=True)
