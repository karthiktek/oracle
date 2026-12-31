"""Per-call approval gate for tools invoked by the primary server chat agent."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from openjarvis.tools.approval_store import (
    STATUS_APPROVED,
    STATUS_DENIED,
    STATUS_EXPIRED,
    STATUS_PENDING,
    TIER_HIGH,
    ApprovalStore,
)

logger = logging.getLogger(__name__)

_APPROVAL_TIMEOUT_SECONDS = 120
_POLL_INTERVAL_SECONDS = 0.2


class ToolApprovalGate:
    """Queue tool calls for explicit UI approval and fail closed on timeout."""

    def __init__(
        self,
        store: ApprovalStore | None = None,
        *,
        timeout_seconds: int = _APPROVAL_TIMEOUT_SECONDS,
        poll_interval: float = _POLL_INTERVAL_SECONDS,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if poll_interval <= 0:
            raise ValueError("poll_interval must be positive")
        self._store = store or ApprovalStore()
        self._owns_store = store is None
        self._timeout_seconds = timeout_seconds
        self._poll_interval = poll_interval
        self._lock = threading.Lock()
        self._active_ids: set[str] = set()
        self._closed = False

    def request_approval(self, tool_name: str, arguments: dict[str, Any]) -> bool:
        """Wait for approval of one exact tool call; never remember decisions."""
        with self._lock:
            if self._closed:
                return False
            action = self._store.queue_action(
                action_type="tool_confirmation",
                description=f"Allow Jarvis to call '{tool_name}'?",
                payload={"tool": tool_name, "arguments": arguments},
                permission_key=f"tool_call:{tool_name}",
                tier=TIER_HIGH,
                ttl_seconds=self._timeout_seconds,
            )
            self._active_ids.add(action.id)

        deadline = time.monotonic() + self._timeout_seconds
        try:
            while True:
                with self._lock:
                    if self._closed:
                        return False
                    current = self._store.get_action(action.id)
                if current is None:
                    logger.error("Pending tool approval %s disappeared", action.id)
                    return False
                if current.status == STATUS_APPROVED:
                    return True
                if current.status != STATUS_PENDING:
                    return False

                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    with self._lock:
                        self._store.decide_pending_action(action.id, STATUS_EXPIRED)
                    return False
                time.sleep(min(self._poll_interval, remaining))
        finally:
            with self._lock:
                self._active_ids.discard(action.id)

    def close(self) -> None:
        """Deny outstanding requests before closing an owned store."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            for action_id in self._active_ids:
                self._store.decide_pending_action(action_id, STATUS_DENIED)
            if self._owns_store:
                self._store.close()


__all__ = ["ToolApprovalGate"]
