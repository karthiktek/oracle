"""Tests for Oracle trigger routing and trigger validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from openjarvis.oracle import router
from openjarvis.oracle.loader import (
    OracleAgentDefinition,
    load_agent,
    load_agents,
)


def _definition(name: str, triggers: tuple[str, ...]) -> OracleAgentDefinition:
    return OracleAgentDefinition(
        name=name,
        description=f"{name} specialist",
        system_prompt="Use {project_root}.",
        tools=("file_read",),
        triggers=triggers,
        max_turns=1,
    )


@pytest.mark.parametrize(
    "text",
    [
        "Please ask the CODING AGENT.",
        "Check the latest git changes.",
        "Review my changed files and commits.",
        "Look at your source code.",
    ],
)
def test_coding_triggers_match_case_insensitive_words_and_phrases(text: str):
    assert router.choose_agent(text) == "coding"


@pytest.mark.parametrize(
    "text",
    ["digital transformation", "commitment", "coding agentic", "unrelated question"],
)
def test_triggers_do_not_match_substrings_or_unrelated_text(text: str):
    assert router.choose_agent(text) is None


def test_multiple_matching_agents_are_ambiguous(monkeypatch):
    monkeypatch.setattr(
        router,
        "load_agents",
        lambda: {
            "coding": _definition("coding", ("git",)),
            "docs": _definition("docs", ("documentation",)),
        },
    )

    assert router.choose_agent("Check git and documentation.") is None


def _write_agent(path: Path, triggers: list[str]) -> None:
    path.write_text(
        "\n".join(
            [
                'name = "demo"',
                'description = "Demo specialist."',
                'system_prompt = "Use {project_root}."',
                'tools = ["file_read"]',
                "max_turns = 1",
                f"triggers = {json.dumps(triggers)}",
            ]
        ),
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "triggers",
    [[], ["Git"], ["git", "git"], [" "], ["git", "GIT"]],
)
def test_loader_rejects_empty_non_lowercase_or_duplicate_triggers(
    tmp_path: Path,
    triggers: list[str],
):
    _write_agent(tmp_path / "demo.toml", triggers)

    with pytest.raises(ValueError, match="triggers"):
        load_agents(tmp_path)


def test_coding_agent_loads_configured_triggers():
    definition = load_agent("coding")

    assert definition.triggers == (
        "coding agent",
        "git",
        "commit",
        "commits",
        "unsaved",
        "changed files",
        "uncommitted",
        "your code",
        "your source code",
        "your project",
    )
