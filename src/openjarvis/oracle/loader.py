"""Load and validate Oracle specialist-agent definitions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

import tomllib

CODING_TOOLS = frozenset({"file_read", "git_status", "git_log", "git_diff"})
FORBIDDEN_TOOLS = frozenset(
    {"ask_agent", "shell_exec", "file_write", "apply_patch", "git_commit"}
)
_AGENTS_DIR = Path(__file__).with_name("agents")
_REQUIRED_FIELDS = frozenset(
    {"name", "description", "system_prompt", "tools", "max_turns", "triggers"}
)


@dataclass(frozen=True, slots=True)
class OracleAgentDefinition:
    name: str
    description: str
    system_prompt: str
    tools: tuple[str, ...]
    triggers: tuple[str, ...]
    max_turns: int


def _parse_agent(path: Path) -> OracleAgentDefinition:
    try:
        with path.open("rb") as source:
            document = tomllib.load(source)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"Unable to load Oracle agent file {path}: {exc}") from exc

    if not isinstance(document, Mapping):
        raise ValueError(f"Oracle agent file {path} must contain a TOML table.")
    fields = frozenset(document)
    if fields != _REQUIRED_FIELDS:
        missing = sorted(_REQUIRED_FIELDS - fields)
        extra = sorted(fields - _REQUIRED_FIELDS)
        raise ValueError(
            f"Invalid fields in Oracle agent file {path}; "
            f"missing={missing}, unexpected={extra}."
        )

    name = document["name"]
    description = document["description"]
    system_prompt = document["system_prompt"]
    tools = document["tools"]
    triggers = document["triggers"]
    max_turns = document["max_turns"]

    if not isinstance(name, str) or not name or name != path.stem:
        raise ValueError(
            f"Oracle agent name in {path} must match its filename."
        )
    for field_name, value in (
        ("description", description),
        ("system_prompt", system_prompt),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Oracle agent {name!r} requires a non-empty {field_name}."
            )
    if "{project_root}" not in system_prompt:
        raise ValueError(
            f"Oracle agent {name!r} system_prompt must include {{project_root}}."
        )
    if (
        not isinstance(tools, list)
        or not tools
        or any(not isinstance(tool, str) for tool in tools)
        or len(tools) != len(set(tools))
    ):
        raise ValueError(
            f"Oracle agent {name!r} tools must be a non-empty list of unique names."
        )
    if (
        not isinstance(triggers, list)
        or not triggers
        or any(
            not isinstance(trigger, str)
            or not trigger
            or trigger != trigger.strip()
            or trigger != trigger.lower()
            for trigger in triggers
        )
    ):
        raise ValueError(
            f"Oracle agent {name!r} triggers must be a non-empty list of "
            "lowercase phrases."
        )
    if len({trigger.casefold() for trigger in triggers}) != len(triggers):
        raise ValueError(
            f"Oracle agent {name!r} triggers must contain unique phrases."
        )

    forbidden = FORBIDDEN_TOOLS.intersection(tools)
    if forbidden:
        raise ValueError(
            f"Oracle agent {name!r} cannot use forbidden tools: "
            f"{', '.join(sorted(forbidden))}."
        )
    unsupported = set(tools) - CODING_TOOLS
    if unsupported:
        raise ValueError(
            f"Oracle agent {name!r} contains unsupported tools: "
            f"{', '.join(sorted(unsupported))}."
        )
    if name == "coding" and set(tools) != CODING_TOOLS:
        raise ValueError(
            "The coding agent must use exactly file_read, git_status, git_log, "
            "and git_diff."
        )
    if isinstance(max_turns, bool) or not isinstance(max_turns, int) or max_turns < 1:
        raise ValueError(f"Oracle agent {name!r} max_turns must be a positive integer.")

    return OracleAgentDefinition(
        name=name,
        description=description,
        system_prompt=system_prompt,
        tools=tuple(tools),
        triggers=tuple(triggers),
        max_turns=max_turns,
    )


def load_agents(agents_dir: Path | None = None) -> dict[str, OracleAgentDefinition]:
    """Load and validate all specialist definitions from the agent directory."""
    directory = agents_dir if agents_dir is not None else _AGENTS_DIR
    if not directory.is_dir():
        raise FileNotFoundError(f"Oracle agent directory not found: {directory}")

    definitions: dict[str, OracleAgentDefinition] = {}
    for path in sorted(directory.glob("*.toml")):
        definition = _parse_agent(path)
        if definition.name in definitions:
            raise ValueError(f"Duplicate Oracle agent name: {definition.name!r}.")
        definitions[definition.name] = definition
    if not definitions:
        raise ValueError(f"No Oracle agent definitions found in {directory}.")
    return definitions


def load_agent(
    name: str, agents_dir: Path | None = None
) -> OracleAgentDefinition:
    """Load a named specialist definition or raise a clear unknown-name error."""
    definitions = load_agents(agents_dir)
    try:
        return definitions[name]
    except KeyError as exc:
        available = ", ".join(sorted(definitions))
        raise KeyError(
            f"Unknown Oracle agent {name!r}. Available agents: {available}."
        ) from exc


__all__ = [
    "CODING_TOOLS",
    "FORBIDDEN_TOOLS",
    "OracleAgentDefinition",
    "load_agent",
    "load_agents",
]
