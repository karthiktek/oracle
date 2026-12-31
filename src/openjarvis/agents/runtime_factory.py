"""Centralized construction of Oracle runtime agents."""

from __future__ import annotations

import inspect
from typing import Any, Iterable, Optional

from openjarvis.core.config import JarvisConfig
from openjarvis.core.events import EventBus
from openjarvis.core.registry import AgentRegistry
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.prompt.builder import SystemPromptBuilder
from openjarvis.security.runtime import (
    agent_security_kwargs,
    wire_agent_security,
)
from openjarvis.tools._stubs import BaseTool


class AgentRuntimeFactory:
    """Build registered agents with one consistent runtime contract."""

    def __init__(
        self,
        config: JarvisConfig,
        engine: InferenceEngine,
        model: str,
        *,
        bus: Optional[EventBus] = None,
        tools: Optional[Iterable[BaseTool]] = None,
        capability_policy: Any = None,
        rate_limiter: Any = None,
        session_store: Any = None,
        memory_backend: Any = None,
        skill_few_shot_examples: Optional[list[str]] = None,
    ) -> None:
        self.config = config
        self.engine = engine
        self.model = model
        self.bus = bus
        self.tools = list(tools or [])
        self.capability_policy = capability_policy
        self.rate_limiter = rate_limiter
        self.session_store = session_store
        self.memory_backend = memory_backend
        self.skill_few_shot_examples = skill_few_shot_examples or []

    def create(
        self,
        agent_name: str,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        tools: Optional[Iterable[BaseTool]] = None,
        system_prompt: Optional[str] = None,
        operator_id: Optional[str] = None,
        prompt_builder: Optional[SystemPromptBuilder] = None,
    ) -> Any:
        """Resolve and instantiate a registered agent."""
        try:
            agent_cls = AgentRegistry.get(agent_name)
        except KeyError as exc:
            raise KeyError(f"Unknown agent: {agent_name}") from exc

        try:
            accepted = set(inspect.signature(agent_cls.__init__).parameters)
        except (TypeError, ValueError):
            accepted = set()

        agent_tools = list(tools or self.tools)
        kwargs: dict[str, Any] = {
            "bus": self.bus,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if getattr(agent_cls, "accepts_tools", False):
            kwargs["tools"] = agent_tools
            kwargs["max_turns"] = self.config.agent.max_turns
            kwargs["agent_id"] = agent_name
            kwargs["capability_policy"] = self.capability_policy
            kwargs["rate_limiter"] = self.rate_limiter
            if self.skill_few_shot_examples:
                kwargs["skill_few_shot_examples"] = self.skill_few_shot_examples

        kwargs.update(
            agent_security_kwargs(
                agent_cls,
                capability_policy=self.capability_policy,
                rate_limiter=self.rate_limiter,
                agent_id=agent_name,
            )
        )

        if system_prompt:
            kwargs["system_prompt"] = system_prompt
        elif system_prompt == "":
            kwargs["system_prompt"] = ""

        if operator_id is not None:
            kwargs["operator_id"] = operator_id
        if self.session_store is not None:
            kwargs["session_store"] = self.session_store
        if self.memory_backend is not None:
            kwargs["memory_backend"] = self.memory_backend

        if agent_name == "morning_digest" and hasattr(self.config, "digest"):
            dc = self.config.digest
            section_sources = {
                section: getattr(getattr(dc, section, None), "sources", [])
                for section in dc.sections
            }
            kwargs.update(
                {
                    "persona": dc.persona,
                    "sections": dc.sections,
                    "section_sources": section_sources,
                    "timezone": dc.timezone,
                    "voice_id": dc.voice_id,
                    "voice_speed": dc.voice_speed,
                    "tts_backend": dc.tts_backend,
                    "honorific": dc.honorific,
                }
            )
            from openjarvis.tools.digest_collect import DigestCollectTool
            from openjarvis.tools.text_to_speech import TextToSpeechTool

            kwargs["tools"] = [
                DigestCollectTool(),
                TextToSpeechTool(),
                *kwargs.get("tools", []),
            ]

        if (
            system_prompt is None
            and prompt_builder is None
            and "prompt_builder" in accepted
        ):
            prompt_builder = SystemPromptBuilder(
                agent_template=getattr(
                    self.config.agent, "default_system_prompt", ""
                )
                or "",
                memory_files_config=self.config.memory_files,
                system_prompt_config=self.config.system_prompt,
            )
        if prompt_builder is not None:
            kwargs["prompt_builder"] = prompt_builder

        if accepted:
            kwargs = {
                name: value for name, value in kwargs.items() if name in accepted
            }

        try:
            agent = agent_cls(self.engine, self.model, **kwargs)
        except TypeError:
            agent = agent_cls(self.engine, self.model)

        wire_agent_security(
            agent,
            bus=self.bus,
            capability_policy=self.capability_policy,
            rate_limiter=self.rate_limiter,
            agent_id=agent_name,
        )
        return agent
