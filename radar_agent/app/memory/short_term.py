"""Single-user conversation memory trimmed by complete user turns."""
import json
from pathlib import Path
from typing import Any, Sequence


class ShortTermMemory:
    def __init__(self, max_turns: int = 20, persist: bool = False, path: Path = Path("data/memory.json")) -> None:
        self.max_turns, self.persist, self.path = max_turns, persist, path
        self._messages: list[Any] = []
        if persist and path.exists(): self._messages = json.loads(path.read_text(encoding="utf-8"))
    def load(self) -> list[Any]: return list(self._messages)
    def append(self, messages: Sequence[Any]) -> None:
        self._messages.extend(m.model_dump() if hasattr(m, "model_dump") else m for m in messages)
        user_idxs = [i for i, m in enumerate(self._messages) if isinstance(m, dict) and m.get("type", m.get("role")) in ("human", "user")]
        if len(user_idxs) > self.max_turns: self._messages = self._messages[user_idxs[-self.max_turns]:]
        if self.persist:
            self.path.parent.mkdir(parents=True, exist_ok=True); self.path.write_text(json.dumps(self._messages, ensure_ascii=False, default=str), encoding="utf-8")
    def clear(self) -> None:
        self._messages.clear()
        if self.persist: self.path.unlink(missing_ok=True)
