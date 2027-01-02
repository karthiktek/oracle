"""Delegate a task to a configured Oracle specialist agent."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Optional

from openjarvis.core.events import EventBus
from openjarvis.core.paths import _find_source_root
from openjarvis.core.registry import ToolRegistry
from openjarvis.core.types import ToolResult
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.oracle.loader import (
    CODING_TOOLS,
    OracleAgentDefinition,
    load_agent,
    load_agents,
)
from openjarvis.tools._stubs import BaseTool, ToolSpec

logger = logging.getLogger(__name__)

_SPECIALIST_LOCK = threading.Lock()
_SPECIALIST_TIMEOUT_SECONDS = 180.0
_SPECIALIST_DEADLINE_SECONDS = 160.0


@ToolRegistry.register("ask_agent")
class AskAgentTool(BaseTool):
    """Run one specialist task and return its answer."""

    tool_id = "ask_agent"

    def __init__(
        self,
        engine: Optional[InferenceEngine] = None,
        *,
        model: str = "",
        runtime_options: Optional[dict[str, Any]] = None,
        bus: Optional[EventBus] = None,
        capability_policy: Optional[Any] = None,
        rate_limiter: Optional[Any] = None,
        agent_id: str = "orchestrator",
    ) -> None:
        self._engine = engine
        self._model = model
        self._runtime_options = dict(runtime_options or {})
        self._bus = bus
        self._capability_policy = capability_policy
        self._rate_limiter = rate_limiter
        self._agent_id = agent_id

    @property
    def spec(self) -> ToolSpec:
        definitions = load_agents()
        available_agents = ", ".join(
            f"{definition.name}: {definition.description}"
            for definition in definitions.values()
        )
        return ToolSpec(
            name="ask_agent",
            description=(
                "Give a task to one Oracle specialist, wait for its answer, and "
                "use the result. Available specialists: "
                f"{available_agents}"
            ),
            parameters={
                "type": "object",
                "properties": {
                    "agent": {
                        "type": "string",
                        "enum": list(definitions),
                        "description": "The specialist to ask.",
                    },
                    "task": {
                        "type": "string",
                        "minLength": 1,
                        "description": "The task for the specialist.",
                    },
                },
                "required": ["agent", "task"],
            },
            category="agent",
            timeout_seconds=_SPECIALIST_TIMEOUT_SECONDS,
        )

    @staticmethod
    def _failure(message: str) -> ToolResult:
        return ToolResult(tool_name="ask_agent", content=message, success=False)

    @staticmethod
    def _make_tools(
        definition: OracleAgentDefinition,
        project_root: str,
    ) -> list[BaseTool]:
        from openjarvis.tools.file_read import FileReadTool
        from openjarvis.tools.git_tool import GitDiffTool, GitLogTool, GitStatusTool

        tool_types: dict[str, type[BaseTool]] = {
            "file_read": FileReadTool,
            "git_status": GitStatusTool,
            "git_log": GitLogTool,
            "git_diff": GitDiffTool,
        }
        tools: list[BaseTool] = []
        for name in definition.tools:
            tool_type = tool_types.get(name)
            if tool_type is None:
                raise RuntimeError(
                    f"Configured specialist tool {name!r} is unavailable."
                )
            tool_kwargs = (
                {"allowed_dirs": [project_root]} if name == "file_read" else {}
            )
            tool = tool_type(**tool_kwargs)
            if tool.spec.name != name:
                raise RuntimeError(
                    f"Configured specialist tool {name!r} registered as "
                    f"{tool.spec.name!r}."
                )
            tools.append(tool)
        if {tool.spec.name for tool in tools} != CODING_TOOLS:
            raise RuntimeError(
                "Coding specialist tools do not match the validated allowlist."
            )
        return tools

    def execute(self, **params: Any) -> ToolResult:
        agent_name = params.get("agent")
        task = params.get("task")
        if not isinstance(task, str) or not task.strip():
            return self._failure("A non-empty task is required.")
        if not isinstance(agent_name, str):
            return self._failure("An agent name is required.")
        try:
            definition = load_agent(agent_name)
        except KeyError as exc:
            return self._failure(str(exc))
        except (FileNotFoundError, ValueError) as exc:
            return self._failure(f"Unable to load specialist definitions: {exc}")
        if self._engine is None:
            return self._failure("No inference engine is configured for ask_agent.")
        if not self._model:
            return self._failure("No model is configured for ask_agent.")
        if not _SPECIALIST_LOCK.acquire(blocking=False):
            return self._failure(
                "Another specialist is still working. Try again shortly."
            )

        try:
            project_root = _find_source_root()
            if project_root is None:
                return self._failure(
                    "Cannot run the coding specialist: OpenJarvis source root "
                    "was not found."
                )
            root = str(project_root)
            specialist_tools = self._make_tools(definition, root)
            deadline = time.monotonic() + _SPECIALIST_DEADLINE_SECONDS
            deadline_reached = threading.Event()

            def before_tool_call(tool_name: str, _arguments: dict[str, Any]) -> bool:
                # An in-flight model reply cannot be force-stopped; block tools
                # requested after the specialist's deadline instead.
                if time.monotonic() >= deadline:
                    deadline_reached.set()
                    return False
                return tool_name in definition.tools

            from openjarvis.agents.orchestrator import OrchestratorAgent

            specialist = OrchestratorAgent(
                self._engine,
                self._model,
                tools=specialist_tools,
                bus=self._bus,
                max_turns=definition.max_turns,
                system_prompt=definition.system_prompt.replace(
                    "{project_root}", root
                ),
                parallel_tools=False,
                capability_policy=self._capability_policy,
                rate_limiter=self._rate_limiter,
                agent_id=self._agent_id,
                before_tool_call=before_tool_call,
            )
            specialist._engine_options = dict(self._runtime_options)
            result = specialist.run(task.strip())

            if deadline_reached.is_set():
                partial = result.content.strip()
                suffix = f" Partial answer: {partial}" if partial else ""
                return self._failure(
                    "The coding specialist exceeded its 160-second deadline; "
                    f"later tool calls were blocked.{suffix}"
                )
            if result.metadata.get("max_turns_exceeded"):
                content = result.content or (
                    "Maximum turns reached without a final answer."
                )
                return self._failure(
                    "The coding specialist reached its "
                    f"{definition.max_turns}-turn limit. "
                    f"Partial answer: {content}"
                )
            if not result.content.strip():
                return self._failure("The coding specialist returned an empty answer.")

            usage = {
                key: result.metadata[key]
                for key in ("prompt_tokens", "completion_tokens", "total_tokens")
                if key in result.metadata
            }
            return ToolResult(
                tool_name="ask_agent",
                content=result.content,
                success=True,
                usage=usage,
                metadata={"agent": definition.name, "turns": result.turns},
            )
        except Exception as exc:
            logger.exception("Oracle specialist %s failed", agent_name)
            return self._failure(f"Specialist {agent_name!r} failed: {exc}")
        finally:
            _SPECIALIST_LOCK.release()


__all__ = ["AskAgentTool"]
