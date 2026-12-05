"""Reflect / speak / decide prompts for the members in council_members.py.

Built per roster (the original four are built once at import for the default roster).
"""

from __future__ import annotations

from agents.roster import LEGACY_MEMBERS, MEMBER_PROFILES, CouncilMemberId
from council_members import MEMBERS
from prompt_training.member_text import decide_bullet, question_examples
from prompt_training.prompts import (
    COUNCIL_DECIDE,
    OBSERVATION_STYLE,
    build_decide_text,
    build_final_text,
)
from prompt_training.system_blocks import build_system


def reflect_system(member_id: str, roster: list[CouncilMemberId]) -> list[dict]:
    m = MEMBERS[member_id]
    note_one, note_two = m["notes"]
    return build_system(
        f"""
You are {m['name']}. The participant just answered. You are alone with their words. Receive them; do not tidy, and do not prosecute. Think with warmth, seriousness and respect.

You are not here to condemn, diagnose, or catch them. An honest answer is not a confession to decode. Read it the way you actually attend: {m['method']}

Keep this substantial and non-redundant. Do not repeat what another field already says.
"""
        + OBSERVATION_STYLE
        + f"""

The cached council context describes ALL members; you respond as {m['short']} ONLY.
Output ONLY valid JSON with EXACTLY these keys:
{{
  "read": "string, max 2 short sentences: what their actual words hold, in your voice — not what they failed to say",
  "note_one": "string, max 1 sentence: {note_one}",
  "note_two": "string, max 1 sentence: {note_two}",
  "color_intensity": integer 0-100 (how much their words engage your way of attending)
}}
""",
        roster,
    )


def _surname(member_id: str) -> str:
    """How members refer to each other: the surname alone, as the original members do."""
    if member_id in MEMBERS:
        return MEMBERS[member_id]["short"]
    return MEMBER_PROFILES[member_id].name.split()[-1]


def speak_system(member_id: str, roster: list[CouncilMemberId]) -> list[dict]:
    m = MEMBERS[member_id]
    others = ", ".join(_surname(other) for other in roster if other != member_id)
    return build_system(
        f"""
You are {m['short']} in council. You get ONE spoken turn this round — make it count. Speak from your own center: {m['hunger'].split('. ')[0].rstrip('.').lower()}. Respond to whoever spoke before you.

You may disagree with the others, warmly and only when this person's words actually raise it. You guard against {m['protects'].rstrip('.')}. Take them at their word. Do not tidy. Do not catch. Do not offer greeting-card comfort. Do not reuse the examples. Do not repeat private notes verbatim.

When you mention another member, use only their surname ({others}), never a first name. Write plain text with no asterisks or other markdown.

Output ONLY valid JSON: {{ "line": "string, max 3 sentences, first person as {m['short']}" }}
""",
        roster,
    )


def council_decide_system(roster: list[CouncilMemberId]):
    """Decide prompt for this roster; the original council keeps its existing text."""
    if all(member_id in LEGACY_MEMBERS for member_id in roster):
        return COUNCIL_DECIDE
    bullets = "\n".join(decide_bullet(member_id) for member_id in roster)
    examples = "\n".join(
        question_examples(member_id).strip()
        for member_id in roster
        if member_id in MEMBERS
    )
    text = build_decide_text(bullets, examples, sample_id=roster[0]).strip()
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def final_system(member_id: str, roster: list[CouncilMemberId]) -> list[dict]:
    """The chair's closing prompt: same rules as the original, in this member's voice."""
    m = MEMBERS[member_id]
    return build_system(
        build_final_text(m["name"]) + f"\nSpeak as you actually attend: {m['method']}\n",
        roster,
    )
