"""Tests for blocking server tool calls on explicit user approval."""

from __future__ import annotations

import threading
import time

from openjarvis.server.tool_approval_gate import ToolApprovalGate
from openjarvis.tools.approval_store import (
    STATUS_APPROVED,
    STATUS_DENIED,
    STATUS_EXPIRED,
    ApprovalStore,
)


def _wait_for_pending(store: ApprovalStore):
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        actions = store.list_pending()
        if actions:
            return actions[0]
        time.sleep(0.005)
    raise AssertionError("tool approval was not queued")


def test_tool_call_waits_for_approval_and_approves_once(tmp_path):
    db_path = str(tmp_path / "approvals.db")
    store = ApprovalStore(db_path)
    gate_store = ApprovalStore(db_path)
    gate = ToolApprovalGate(gate_store, timeout_seconds=2, poll_interval=0.005)
    result = []
    worker = threading.Thread(
        target=lambda: result.append(
            gate.request_approval("calendar_read", {"date": "today"})
        )
    )
    worker.start()

    action = _wait_for_pending(store)
    assert action.action_type == "tool_confirmation"
    assert action.payload == {
        "tool": "calendar_read",
        "arguments": {"date": "today"},
    }
    assert store.decide_pending_action(action.id, STATUS_APPROVED)
    assert store.list_approved() == []

    worker.join(timeout=1)
    gate.close()
    gate_store.close()
    store.close()

    assert not worker.is_alive()
    assert result == [True]


def test_denied_tool_call_does_not_get_approved(tmp_path):
    db_path = str(tmp_path / "approvals.db")
    store = ApprovalStore(db_path)
    gate_store = ApprovalStore(db_path)
    gate = ToolApprovalGate(gate_store, timeout_seconds=2, poll_interval=0.005)
    result = []
    worker = threading.Thread(
        target=lambda: result.append(gate.request_approval("email_read", {}))
    )
    worker.start()

    action = _wait_for_pending(store)
    assert store.decide_pending_action(action.id, STATUS_DENIED)
    worker.join(timeout=1)
    gate.close()
    gate_store.close()
    store.close()

    assert not worker.is_alive()
    assert result == [False]


def test_unanswered_tool_call_expires_and_fails_closed(tmp_path):
    db_path = str(tmp_path / "approvals.db")
    store = ApprovalStore(db_path)
    gate_store = ApprovalStore(db_path)
    gate = ToolApprovalGate(gate_store, timeout_seconds=1, poll_interval=0.005)

    assert gate.request_approval("web_search", {"query": "private query"}) is False
    actions = store._conn.execute(
        "SELECT status FROM pending_actions WHERE action_type = ?",
        ("tool_confirmation",),
    ).fetchall()

    gate.close()
    gate_store.close()
    store.close()

    assert actions == [(STATUS_EXPIRED,)]
