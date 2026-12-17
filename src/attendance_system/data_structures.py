"""Classic Stack (LIFO) and Queue (FIFO) data structures for attendance workflows."""

from __future__ import annotations

from collections import deque
from datetime import datetime
from typing import Any


class AttendanceActionStack:
    """LIFO Stack for tracking attendance edits and supporting instant Undo."""

    def __init__(self, max_size: int = 50) -> None:
        self._items: list[dict[str, Any]] = []
        self.max_size = max_size

    def push(self, action: dict[str, Any]) -> None:
        """Push an action snapshot onto the top of the stack."""
        entry = {
            **action,
            "timestamp": action.get("timestamp") or datetime.now().strftime("%H:%M:%S"),
        }
        if len(self._items) >= self.max_size:
            self._items.pop(0)
        self._items.append(entry)

    def pop(self) -> dict[str, Any]:
        """Remove and return the most recent action from the top of the stack."""
        if self.is_empty():
            raise IndexError("Undo stack is empty.")
        return self._items.pop()

    def peek(self) -> dict[str, Any] | None:
        """Return the top action without removing it, or None if empty."""
        return self._items[-1] if self._items else None

    def is_empty(self) -> bool:
        """Return True if the stack contains no items."""
        return len(self._items) == 0

    def size(self) -> int:
        """Return the number of items currently on the stack."""
        return len(self._items)

    def clear(self) -> None:
        """Remove all items from the stack."""
        self._items.clear()

    def to_list(self) -> list[dict[str, Any]]:
        """Return items ordered from top of stack (most recent) to bottom."""
        return list(reversed(self._items))


class AtRiskAlertQueue:
    """FIFO Queue for scheduling and processing follow-ups for at-risk students."""

    def __init__(self) -> None:
        self._items: deque[dict[str, Any]] = deque()
        self.processed_log: list[dict[str, Any]] = []

    def enqueue(self, item: dict[str, Any]) -> bool:
        """Add an at-risk student alert to the back of the queue if not already queued."""
        sid = item.get("student_id")
        if sid and any(existing.get("student_id") == sid for existing in self._items):
            return False
        self._items.append(
            {
                **item,
                "queued_at": item.get("queued_at") or datetime.now().strftime("%H:%M:%S"),
            }
        )
        return True

    def enqueue_many(self, items: list[dict[str, Any]]) -> int:
        """Enqueue a list of flagged students; returns how many new items were added."""
        added = 0
        for item in items:
            if self.enqueue(item):
                added += 1
        return added

    def dequeue(self) -> dict[str, Any]:
        """Remove and return the student at the front of the queue (FIFO) and log processing."""
        if self.is_empty():
            raise IndexError("At-risk follow-up queue is empty.")
        item = self._items.popleft()
        processed_item = {
            **item,
            "processed_at": datetime.now().strftime("%H:%M:%S"),
        }
        self.processed_log.insert(0, processed_item)
        self.processed_log = self.processed_log[:20]
        return processed_item

    def peek(self) -> dict[str, Any] | None:
        """Inspect the front student in the queue without removing them."""
        return self._items[0] if self._items else None

    def is_empty(self) -> bool:
        """Return True if the queue has no pending students."""
        return len(self._items) == 0

    def size(self) -> int:
        """Return the number of students waiting in the queue."""
        return len(self._items)

    def clear(self) -> None:
        """Clear pending queue items."""
        self._items.clear()

    def to_list(self) -> list[dict[str, Any]]:
        """Return pending queue items ordered from front to back."""
        return list(self._items)
