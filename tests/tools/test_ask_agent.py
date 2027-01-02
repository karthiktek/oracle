"""Tests for the Oracle specialist delegation tool."""

from __future__ import annotations

import json
import threading
from collections import deque
from pathlib import Path
from typing import Any, AsyncIterator, Sequence

import pytest

from openjarvis.core.events import EventBus, EventType
from openjarvis.core.types import Message, Role, ToolCall
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.oracle.loader import CODING_TOOLS, load_agent, load_agents
from openjarvis.tools._stubs import ToolExecutor
from openjarvis.tools.ask_agent import AskAgentTool


class FakeEngine(InferenceEngine):
    engine_id = "fake"

    def __init__(self, responses: list[dict[str, Any] | Exception]) -> None:
        self._responses = deque(responses)
        self.calls: list[dict[str, Any]] = []

    def generate(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "messages": list(messages),
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "kwargs": kwargs,
            }
        )
        response = self._responses.popleft()
        if isinstance(response, Exception):
            raise response
        return response

    async def stream(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        yield self.generate(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs,
        ).get("content", "")

    def list_models(self) -> list[str]:
        return ["fake-model"]

    def health(self) -> bool:
        return True


def _final(content: str = "Answer.") -> dict[str, Any]:
    return {"content": content, "usage": {}}


def _tool_call(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        "content": "",
        "tool_calls": [
            {
                "id": "call-1",
                "name": tool_name,
                "arguments": json.dumps(arguments),
            }
        ],
        "usage": {},
    }


def _call(tool: AskAgentTool, *, agent: str = "coding", task: str = "Inspect code"):
    return tool.execute(agent=agent, task=task)


def test_successful_task_uses_fake_engine():
    engine = FakeEngine([_final("The code is correct.")])
    result = _call(AskAgentTool(engine, model="fake-model"))

    assert result.success is True
    assert result.content == "The code is correct."
    assert engine.calls[0]["model"] == "fake-model"


def test_unknown_agent_returns_clear_failure():
    result = _call(
        AskAgentTool(FakeEngine([_final()]), model="fake-model"),
        agent="research",
    )

    assert result.success is False
    assert "Unknown Oracle agent 'research'" in result.content


def test_empty_task_returns_clear_failure():
    result = AskAgentTool(FakeEngine([_final()]), model="fake-model").execute(
        agent="coding",
        task="  ",
    )

    assert result.success is False
    assert "non-empty task" in result.content


def test_missing_engine_returns_clear_failure():
    result = _call(AskAgentTool(model="fake-model"))

    assert result.success is False
    assert "No inference engine" in result.content


@pytest.mark.parametrize(
    "forbidden_tool",
    ["ask_agent", "shell_exec", "file_write", "apply_patch", "git_commit"],
)
def test_loader_rejects_forbidden_tools(tmp_path: Path, forbidden_tool: str):
    (tmp_path / "unsafe.toml").write_text(
        "\n".join(
            [
                'name = "unsafe"',
                'description = "Invalid test agent."',
                'system_prompt = "Use {project_root}."',
                f'tools = ["{forbidden_tool}"]',
                "max_turns = 1",
                'triggers = ["unsafe"]',
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="forbidden tools"):
        load_agents(tmp_path)


def test_second_call_does_not_wait_for_active_specialist():
    entered_model = threading.Event()
    release_model = threading.Event()

    class BlockingEngine(FakeEngine):
        def generate(self, messages, *, model, **kwargs):
            entered_model.set()
            if not release_model.wait(timeout=3):
                raise TimeoutError("test engine was not released")
            return _final()

    tool = AskAgentTool(BlockingEngine([]), model="fake-model")
    first_results = []
    worker = threading.Thread(target=lambda: first_results.append(_call(tool)))
    worker.start()
    try:
        assert entered_model.wait(timeout=2)
        second = _call(tool, task="Another task")
        assert second.success is False
        assert second.content == (
            "Another specialist is still working. Try again shortly."
        )
    finally:
        release_model.set()
        worker.join(timeout=3)

    assert not worker.is_alive()
    assert first_results and first_results[0].success is True


def test_specialist_lock_is_released_after_error():
    engine = FakeEngine([RuntimeError("fake inference failure"), _final("Recovered.")])
    tool = AskAgentTool(engine, model="fake-model")

    failed = _call(tool)
    recovered = _call(tool)

    assert failed.success is False
    assert "fake inference failure" in failed.content
    assert recovered.success is True
    assert recovered.content == "Recovered."


def test_specialist_uses_only_its_tools_and_prompt_inside_shared_runner():
    engine = FakeEngine(
        [
            _tool_call("file_read", {"path": "README.md", "max_lines": 1}),
            _final("Read the project file."),
        ]
    )
    tool = AskAgentTool(engine, model="fake-model")
    call = ToolCall(
        id="outer-call",
        name="ask_agent",
        arguments=json.dumps({"agent": "coding", "task": "Read the README"}),
    )

    result = ToolExecutor([tool]).execute(call)

    assert result.success is True
    assert result.content == "Read the project file."
    offered_tools = engine.calls[0]["kwargs"]["tools"]
    offered_names = {
        item.get("function", {}).get("name", item.get("name"))
        for item in offered_tools
    }
    assert offered_names == CODING_TOOLS
    first_system_message = next(
        message
        for message in engine.calls[0]["messages"]
        if message.role == Role.SYSTEM
    )
    definition = load_agent("coding")
    from openjarvis.core.paths import _find_source_root

    project_root = _find_source_root()
    assert project_root is not None
    assert first_system_message.content == definition.system_prompt.replace(
        "{project_root}", str(project_root)
    )
    assert "Oracle manager" not in first_system_message.content
    assert engine.calls[0]["kwargs"]["tools"]


def test_missing_project_root_returns_clear_failure(monkeypatch):
    monkeypatch.setattr("openjarvis.tools.ask_agent._find_source_root", lambda: None)
    result = _call(AskAgentTool(FakeEngine([_final()]), model="fake-model"))

    assert result.success is False
    assert "source root was not found" in result.content


def test_tool_calls_after_specialist_deadline_are_blocked(monkeypatch):
    monkeypatch.setattr(
        "openjarvis.tools.ask_agent._SPECIALIST_DEADLINE_SECONDS",
        -1,
    )
    bus = EventBus(record_history=True)
    engine = FakeEngine(
        [
            _tool_call("file_read", {"path": "README.md"}),
            _final("The deadline prevented the tool call."),
        ]
    )

    result = _call(AskAgentTool(engine, model="fake-model", bus=bus))

    assert result.success is False
    assert "160-second deadline" in result.content
    assert not any(
        event.event_type == EventType.TOOL_CALL_START for event in bus.history
    )


def test_coding_definition_has_expected_tools_and_turn_limit():
    definition = load_agent("coding")

    assert set(definition.tools) == CODING_TOOLS
    assert definition.max_turns == 5
    spec = AskAgentTool(FakeEngine([_final()]), model="fake-model").spec
    assert spec.timeout_seconds == 180
    assert spec.parameters["properties"]["agent"]["enum"] == ["coding"]
