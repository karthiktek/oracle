"""Tests for centralized agent runtime construction."""

from __future__ import annotations

from openjarvis.agents._stubs import AgentResult, BaseAgent
from openjarvis.agents.runtime_factory import AgentRuntimeFactory
from openjarvis.core.config import JarvisConfig
from openjarvis.core.events import EventBus
from openjarvis.core.registry import AgentRegistry


class _OracleRuntimeAgent(BaseAgent):
    agent_id = "oracle_runtime_test"

    def run(self, input, context=None, **kwargs):
        return AgentResult(content="ok")


def test_factory_creates_agent_with_persona_builder():
    key = "oracle_runtime_test"
    AgentRegistry.register_value(key, _OracleRuntimeAgent)
    try:
        bus = EventBus()
        config = JarvisConfig()
        factory = AgentRuntimeFactory(
            config,
            object(),
            "test-model",
            bus=bus,
        )

        agent = factory.create(
            key,
            temperature=0.2,
            max_tokens=256,
        )

        assert isinstance(agent, _OracleRuntimeAgent)
        assert agent._bus is bus
        assert agent._temperature == 0.2
        assert agent._max_tokens == 256
        assert agent._prompt_builder is not None
    finally:
        AgentRegistry._entries().pop(key, None)


def test_factory_rejects_unknown_agent():
    factory = AgentRuntimeFactory(JarvisConfig(), object(), "test-model")

    try:
        factory.create("not_a_registered_agent")
        assert False, "Expected KeyError"
    except KeyError as exc:
        assert "Unknown agent" in str(exc)
