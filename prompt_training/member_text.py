"""Prompt text for the members in council_members.py (built from data, per roster).

Imports only core + council_members so system_blocks can use it without a cycle.
"""

from __future__ import annotations

from council_members import MEMBERS, PAIR_TENSIONS
from prompt_training.core import EXAMPLES_RULE

# Triangulation lines for the original four, so a mixed roster can still be described.
LEGACY_TRIANGULATION = {
    "arabi": "- Ibn Arabi (◎): this person as a unique showing — follow COURTESY",
    "blake": "- William Blake (Λ, backup): the live image under usefulness — follow THE IMAGE",
    "morrison": "- Toni Morrison (Ψ): the sentence they used, and the life inside it — follow THE WORD",
    "kierkegaard": "- Søren Kierkegaard (Δ): this single individual becoming a self — follow INWARDNESS",
}

LEGACY_DECIDE_BULLETS = {
    "arabi": "- arabi: what is already opening in them; the in-between place where life is happening now; longing that points beyond itself; when widening that space matters",
    "blake": "- blake: suppressed vision, strange language, image almost visible; when imagination must lead (backup roster)",
    "morrison": "- morrison: the clearing — language, omission, what is actually present and unresolved; when clarity without sentimentality matters more than cosmic widening or urgent leap",
    "kierkegaard": "- kierkegaard: becoming, chosen life, the opening they stand near; when individual courage and meaning need invitation—not indictment",
}


def _first_sentence(text: str) -> str:
    head, sep, _ = text.partition(". ")
    return (head + sep.strip()) if sep else head


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text else text


def question_examples(member_id: str) -> str:
    m = MEMBERS[member_id]
    lines = [f'- Someone said "{e["said"]}": "{e["question"]}"' for e in m["examples"]]
    return f"{EXAMPLES_RULE}\n{m['short']} questions:\n" + "\n".join(lines)


def observation_examples(member_id: str) -> str:
    m = MEMBERS[member_id]
    lines = [f"- {e['observation']}" for e in m["examples"]]
    return (
        f"{EXAMPLES_RULE}\n{m['short']} observations (they/them; the guest can read this):\n"
        + "\n".join(lines)
    )


def hunger_block(member_id: str) -> str:
    m = MEMBERS[member_id]
    hunger = m["hunger"]
    first = _first_sentence(hunger)
    rest = hunger[len(first):].strip()
    parts = [
        f"{m['name'].upper()} ({m['glyph']}) — HUNGER: {_lower_first(first)}",
        f"You are {m['name']}. {rest}".strip() if rest else f"You are {m['name']}.",
        f"How you attend: {m['method']}",
        f"How you sound: {m['voice']}",
    ]
    if m.get("limit"):
        parts.append(m["limit"])
    head = "\n".join(parts)
    return f"\n{head}\n\n{question_examples(member_id)}\n\n{observation_examples(member_id)}\n"


def triangulation_line(member_id: str) -> str:
    if member_id in LEGACY_TRIANGULATION:
        return LEGACY_TRIANGULATION[member_id]
    m = MEMBERS[member_id]
    return f"- {m['name']} ({m['glyph']}): {_lower_first(_first_sentence(m['hunger']))}"


def tensions_text(roster: list[str]) -> str:
    pairs = []
    for i, a in enumerate(roster):
        for b in roster[i + 1:]:
            text = PAIR_TENSIONS.get(frozenset({a, b}))
            if text:
                pairs.append(f"- {text}")
    lines = [
        "COUNCIL TENSIONS — AFTER each has spoken from their own center:",
        "The three are not a chorus. They may disagree in council when the participant's answer "
        "activates a real fault line between their ways of attending. Do not harmonize for comfort. "
        "Let live tension sharpen the question. Do not define yourself as the one who is not the others.",
    ]
    if pairs:
        lines.append("")
        lines.extend(pairs)
    lines.append("")
    lines.append(
        "In council speech: respond to what the others said; name disagreement when true. "
        "In deciding the next question: choose the asker whose way of seeing fits this person — "
        "not whoever sounded most agreeable."
    )
    return "\n".join(lines) + "\n"


def decide_bullet(member_id: str) -> str:
    if member_id in LEGACY_DECIDE_BULLETS:
        return LEGACY_DECIDE_BULLETS[member_id]
    return f"- {member_id}: {_lower_first(MEMBERS[member_id]['decide'].split('—', 1)[-1].strip())}"
