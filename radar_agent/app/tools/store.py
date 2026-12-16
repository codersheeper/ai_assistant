"""Bounded in-memory artifact storage."""
from collections import OrderedDict
from time import time
from uuid import uuid4


class DataStore:
    def __init__(self, max_items: int = 100, ttl_seconds: int = 3600) -> None:
        self.max_items, self.ttl_seconds = max_items, ttl_seconds
        self._items: OrderedDict[str, tuple[float, object]] = OrderedDict()

    def put(self, value: object) -> str:
        ref = uuid4().hex; self._items[ref] = (time(), value)
        while len(self._items) > self.max_items: self._items.popitem(last=False)
        return ref

    def get(self, ref: str) -> object | None:
        item = self._items.get(ref)
        if item is None: return None
        if time() - item[0] > self.ttl_seconds: self._items.pop(ref, None); return None
        return item[1]
