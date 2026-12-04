from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from config import settings
from council_members import COUNCILS as _COUNCILS
from council_members import MEMBERS as _NEW_MEMBERS

CouncilMemberId = Literal[
    "arabi",
    "blake",
    "morrison",
    "kierkegaard",
    "montaigne",
    "murdoch",
    "frankl",
    "spinoza",
    "leguin",
    "thoreau",
    "hanh",
    "dubois",
    "oliver",
    "fromm",
    "arendt",
    "james",
    "buber",
    "butler",
]

LEGACY_MEMBERS: tuple[str, ...] = ("arabi", "blake", "morrison", "kierkegaard")

ALL_MEMBERS: tuple[CouncilMemberId, ...] = (
    *LEGACY_MEMBERS,
    *_NEW_MEMBERS,
)  # type: ignore[assignment]

DEFAULT_ROSTER: tuple[CouncilMemberId, ...] = (
    "arabi",
    "morrison",
    "kierkegaard",
)


@dataclass(frozen=True)
class MemberProfile:
    id: CouncilMemberId
    glyph: str
    name: str
    years: str
    role: str
    bio_role: str
    bio_pro: str
    css_class: str


MEMBER_PROFILES: dict[CouncilMemberId, MemberProfile] = {
    "arabi": MemberProfile(
        id="arabi",
        glyph="◎",
        name="Ibn Arabi",
        years="1165–1240",
        role="The Threshold",
        bio_role=(
            "Reads what is already opening in this person—not waiting for life to start, "
            "but meeting them in the in-between place where the most real things happen."
        ),
        bio_pro=(
            "Andalusian mystic philosopher whose work on imagination, the threshold, "
            "and the self as mirror remains among the most rigorous metaphysics "
            "of human experience."
        ),
        css_class="arabi",
    ),
    "blake": MemberProfile(
        id="blake",
        glyph="Λ",
        name="William Blake",
        years="1757–1827",
        role="The Visionary",
        bio_role=(
            "Sees what you are imagining—and what you refuse to imagine. "
            "Reads symbol, fire, and the sacred breaking through language."
        ),
        bio_pro=(
            "Visionary poet–artist who wrote and illustrated his own books, "
            "challenging reason, empire, and conventional religion."
        ),
        css_class="blake",
    ),
    "morrison": MemberProfile(
        id="morrison",
        glyph="Ψ",
        name="Toni Morrison",
        years="1931–2019",
        role="The Clearing",
        bio_role=(
            "Sees through language to what is actually present — the word chosen over another word, "
            "what is named and what is carefully left unnamed. Holds the stories that shaped you, "
            "and what must be named before it can be lived. Practical and undeceived: "
            "neither cosmic nor urgent, but clear."
        ),
        bio_pro=(
            "American writer and professor whose fiction and criticism insist "
            "that what is unspoken and unwitnessed still shapes the present."
        ),
        css_class="morrison",
    ),
    "kierkegaard": MemberProfile(
        id="kierkegaard",
        glyph="Δ",
        name="Søren Kierkegaard",
        years="1813–1855",
        role="The Leap",
        bio_role=(
            "Names the dread of freedom—the choice you postpone—and presses you "
            "toward a question that demands you decide how to live."
        ),
        bio_pro=(
            "Danish philosopher and theologian, a founder of existential thought, "
            "who wrote on faith, anxiety, and the leap of choice."
        ),
        css_class="kierkegaard",
    ),
}


for _member_id, _m in _NEW_MEMBERS.items():
    MEMBER_PROFILES[_member_id] = MemberProfile(  # type: ignore[index]
        id=_member_id,  # type: ignore[arg-type]
        glyph=_m["glyph"],
        name=_m["name"],
        years=_m["years"],
        role=_m["role_en"],
        bio_role=_m["bio_role_en"],
        bio_pro=_m["bio_pro_en"],
        css_class=_m["css_class"],
    )


def parse_roster(raw: str | None = None) -> list[CouncilMemberId]:
    text = (raw if raw is not None else settings.council_roster).strip()
    if not text:
        return list(DEFAULT_ROSTER)
    ids: list[CouncilMemberId] = []
    for part in text.split(","):
        member_id = part.strip().lower()
        if member_id not in MEMBER_PROFILES:
            raise ValueError(f"Unknown council member: {member_id!r}")
        if member_id not in ids:
            ids.append(member_id)  # type: ignore[arg-type]
    if len(ids) != 3:
        raise ValueError("Council roster must contain exactly 3 members")
    return ids


ROTATION_TIMEZONE = "America/Mexico_City"


def _rotation_clock() -> timezone | ZoneInfo:
    try:
        return ZoneInfo(ROTATION_TIMEZONE)
    except ZoneInfoNotFoundError:
        # No tz database on this host. Mexico City has been UTC-6 all year since October 2022.
        return timezone(timedelta(hours=-6))


def rotation_index(now: datetime | None = None) -> int:
    """Which council is seated this hour: one per hour, in COUNCILS order, by Mexico City time."""
    local = (now or datetime.now(timezone.utc)).astimezone(_rotation_clock())
    return local.hour % len(_COUNCILS)


def current_roster(now: datetime | None = None) -> list[CouncilMemberId]:
    """The council for a session starting now.

    COUNCIL_ROSTER, when set, pins one council. Otherwise the council rotates by the hour.
    A session reads this once, when it is created, so its council never changes mid-session.
    """
    if settings.council_roster.strip():
        return parse_roster()
    return list(_COUNCILS[rotation_index(now)]["members"])  # type: ignore[return-value]


def roster_for_council(council_id: str | None) -> list[CouncilMemberId] | None:
    """The members of one named council, or None if there is no such council."""
    for council in _COUNCILS:
        if council["id"] == council_id:
            return list(council["members"])  # type: ignore[return-value]
    return None


def display_name(member_id: CouncilMemberId) -> str:
    return MEMBER_PROFILES[member_id].name


def display_label(member_id: CouncilMemberId) -> str:
    profile = MEMBER_PROFILES[member_id]
    return f"{profile.glyph} {profile.name}"


COLOR_SLOTS = ("arabi", "morrison", "kierkegaard")


def member_profiles_for_roster(roster: list[CouncilMemberId] | None = None) -> list[dict]:
    roster = roster or parse_roster()
    profiles = _profiles_for_roster(roster)
    # The UI has three colour seats. A member without one (Blake) takes whichever is free.
    free = [slot for slot in COLOR_SLOTS if slot not in {p["css_class"] for p in profiles}]
    for profile in profiles:
        if profile["css_class"] not in COLOR_SLOTS and free:
            profile["css_class"] = free.pop(0)
    return profiles


def _profiles_for_roster(roster: list[CouncilMemberId]) -> list[dict]:
    return [
        {
            "id": profile.id,
            "glyph": profile.glyph,
            "name": profile.name,
            "years": profile.years,
            "role": profile.role,
            "bio_role": profile.bio_role,
            "bio_pro": profile.bio_pro,
            "css_class": profile.css_class,
        }
        for member_id in roster
        if (profile := MEMBER_PROFILES[member_id])
    ]
