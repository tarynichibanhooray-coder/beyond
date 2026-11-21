"""Anthropic prompt caching — shared static prefix for all council calls."""

from __future__ import annotations

from agents.roster import LEGACY_MEMBERS, CouncilMemberId, parse_roster
from prompt_training.core import (
    ARABI_HUNGER,
    BLAKE_HUNGER,
    COUNCIL_FRAME,
    COUNCIL_TENSIONS,
    KIERKEGAARD_HUNGER,
    MORRISON_HUNGER,
)
from prompt_training.member_text import hunger_block, tensions_text, triangulation_line

HUNGER_BY_MEMBER: dict[str, str] = {
    "arabi": ARABI_HUNGER,
    "blake": BLAKE_HUNGER,
    "morrison": MORRISON_HUNGER,
    "kierkegaard": KIERKEGAARD_HUNGER,
}

_TRIANGULATION_START = "Triangulation at this threshold"
_TRIANGULATION_END = "Whatever the participant gives first"


def _frame_for(roster: list[CouncilMemberId]) -> str:
    """COUNCIL_FRAME with the triangulation list rewritten for this roster."""
    head, _, rest = COUNCIL_FRAME.partition(_TRIANGULATION_START)
    _, _, tail = rest.partition(_TRIANGULATION_END)
    lines = "\n".join(triangulation_line(member_id) for member_id in roster)
    return (
        f"{head}Triangulation at this threshold (active roster may rotate):\n"
        f"{lines}\n\n{_TRIANGULATION_END}{tail}"
    )


def _hunger_for(member_id: str) -> str:
    return HUNGER_BY_MEMBER.get(member_id) or hunger_block(member_id)


def cached_system_base(roster: list[CouncilMemberId] | None = None) -> str:
    roster = roster or parse_roster()
    if all(member_id in LEGACY_MEMBERS for member_id in roster):
        hungers = "\n".join(HUNGER_BY_MEMBER[member_id] for member_id in roster)
        return f"{COUNCIL_FRAME}\n{hungers}\n{COUNCIL_TENSIONS}"
    hungers = "\n".join(_hunger_for(member_id) for member_id in roster)
    return f"{_frame_for(roster)}\n{hungers}\n{tensions_text(list(roster))}"


# Default roster prefix (used when build_system() called without explicit roster).
CACHED_SYSTEM_BASE = cached_system_base()


def rebase_system(system: list[dict], roster: list[CouncilMemberId] | None) -> list[dict]:
    """Same call-specific tail, with the shared prefix rebuilt for the roster actually seated.

    The original four agents' prompts are built once at import for the default roster; this lets
    them sit on any council without describing the wrong colleagues.
    """
    if not roster or not isinstance(system, list) or not system:
        return system
    first = {**system[0], "text": cached_system_base(roster)}
    return [first, *system[1:]]


def build_system(suffix: str, roster: list[CouncilMemberId] | None = None) -> list[dict]:
    """System blocks: cached static prefix + uncached call-specific tail."""
    base = cached_system_base(roster) if roster else CACHED_SYSTEM_BASE
    return [
        {
            "type": "text",
            "text": base,
            "cache_control": {"type": "ephemeral"},
        },
        {
            "type": "text",
            "text": suffix.strip(),
        },
    ]
