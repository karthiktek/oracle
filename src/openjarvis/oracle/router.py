"""Route user messages to a single matching Oracle specialist."""

from __future__ import annotations

import re

from openjarvis.oracle.loader import load_agents


def choose_agent(text: str) -> str | None:
    """Return the sole specialist with a whole-word or phrase trigger match."""
    if not isinstance(text, str) or not text:
        return None

    matches = {
        name
        for name, definition in load_agents().items()
        if any(
            re.search(
                rf"(?<!\w){re.escape(trigger)}(?!\w)",
                text,
                re.IGNORECASE,
            )
            is not None
            for trigger in definition.triggers
        )
    }
    if len(matches) != 1:
        return None
    return next(iter(matches))


__all__ = ["choose_agent"]
