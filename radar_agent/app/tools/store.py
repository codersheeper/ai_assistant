"""Bounded in-memory artifact storage."""
from collections import OrderedDict
from enum import StrEnum
from time import time
from uuid import uuid4


class DataKind(StrEnum):
    QUERY = "query"
    VIEW = "view"


class DataStore:
    def __init__(self, max_items: int = 100, ttl_seconds: int = 3600) -> None:
        self.max_items = max_items
        self.ttl_seconds = ttl_seconds
        self._items: OrderedDict[str, tuple[float, dict]] = OrderedDict()

    def put(self, value: dict) -> str:
        ref = uuid4().hex
        self._items[ref] = (time(), value)
        while len(self._items) > self.max_items:
            self._items.popitem(last=False)
        return ref

    def get(self, ref: str) -> dict:
        item = self._items.get(ref)
        if item is None or time() - item[0] > self.ttl_seconds:
            self._items.pop(ref, None)
            raise KeyError(ref)
        return item[1]
