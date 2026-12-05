import json
import re
from types import SimpleNamespace
from typing import get_args

import pytest

TRIOS = {
    "examined_life": "montaigne,murdoch,frankl",
    "freedom": "spinoza,thoreau,leguin",
    "consciousness": "hanh,dubois,oliver",
    "experience": "buber,james,butler",
}


def _sentences(text):
    return len(re.findall(r"[.!?](?:\s|$)", text))


def test_member_id_literals_match_roster():
    from agents.roster import ALL_MEMBERS, MEMBER_PROFILES, CouncilMemberId
    from models import AskerName

    assert set(get_args(CouncilMemberId)) == set(get_args(AskerName)) == set(ALL_MEMBERS)
    assert set(MEMBER_PROFILES) == set(ALL_MEMBERS)


def test_member_data_meets_the_sheet_rules():
    from agents.roster import MEMBER_PROFILES
    from council_members import MEMBERS

    assert len(MEMBERS) == 14
    # Every council reuses the original three symbols by seat; no new ones.
    seat_glyph = {"arabi": "◎", "morrison": "Ψ", "kierkegaard": "Δ"}
    assert {p.glyph for p in MEMBER_PROFILES.values()} == {*seat_glyph.values(), "Λ"}
    for member_id, m in MEMBERS.items():
        assert MEMBER_PROFILES[member_id].glyph == seat_glyph[m["css_class"]], member_id
    for member_id, m in MEMBERS.items():
        assert len(m["examples"]) == 3, member_id
        assert len(m["notes"]) == 2, member_id
        assert m["css_class"] in {"arabi", "morrison", "kierkegaard"}, member_id
        for ex in m["examples"]:
            obs = ex["observation"]
            assert len(obs.split()) <= 40, (member_id, obs)
            assert _sentences(obs) <= 2, (member_id, obs)
            assert not re.search(r"\b(you|your|he|she|himself|herself)\b", obs, re.I), (member_id, obs)
            assert ex["question"].strip().endswith("?"), (member_id, ex["question"])


def test_new_members_have_spanish_profiles():
    from utils.locale import COUNCIL_PROFILE_I18N
    from council_members import MEMBERS

    for member_id in MEMBERS:
        es = COUNCIL_PROFILE_I18N["es"][member_id]
        assert es["role"] and es["bio_role"] and es["bio_pro"]
    assert COUNCIL_PROFILE_I18N["es"]["montaigne"]["role"] == "El Ensayista"


@pytest.mark.parametrize("roster", TRIOS.values())
def test_trio_prefix_describes_only_its_members(roster):
    from agents.roster import MEMBER_PROFILES, parse_roster
    from prompt_training.system_blocks import cached_system_base

    ids = parse_roster(roster)
    base = cached_system_base(ids)
    lower = base.lower()
    for member_id in ids:
        assert MEMBER_PROFILES[member_id].name.upper() in base
    assert "ibn arabi" not in lower
    assert "follow courtesy" not in lower
    assert lower.count("someone said") >= 9
    assert lower.count("never reuse") >= 6
    assert "council tensions" in lower
    assert "they/them" in lower or "gender" in lower


@pytest.mark.parametrize("roster", TRIOS.values())
def test_every_pair_in_a_trio_has_a_tension(roster):
    from agents.roster import parse_roster
    from council_members import PAIR_TENSIONS

    a, b, c = parse_roster(roster)
    for pair in ({a, b}, {a, c}, {b, c}):
        assert frozenset(pair) in PAIR_TENSIONS, pair


def test_decide_prompt_for_new_roster_keeps_the_contract():
    from agents.roster import parse_roster
    from prompt_training.member_prompts import council_decide_system
    from prompt_training.prompts import COUNCIL_DECIDE

    text = " ".join(b["text"] for b in council_decide_system(parse_roster("montaigne,murdoch,frankl"))).lower()
    assert "privately" not in text
    assert "json function" in text
    assert "take them at their word" in text
    assert "never copy a sample" in text
    assert "never copy an example" in text
    assert text.count("someone said") >= 9
    assert '"chosen_asker":"montaigne"' in text.replace(" ", "")
    assert "arabi" not in text.split("match asker")[1].split("the question must")[0]
    # the original council keeps its existing prompt untouched
    assert council_decide_system(["arabi", "morrison", "kierkegaard"]) is COUNCIL_DECIDE


def test_original_council_prefix_is_unchanged():
    from agents.roster import parse_roster
    from prompt_training.core import COUNCIL_FRAME, COUNCIL_TENSIONS
    from prompt_training.system_blocks import cached_system_base

    base = cached_system_base(parse_roster("arabi,morrison,kierkegaard"))
    assert base.startswith(COUNCIL_FRAME)
    assert base.endswith(COUNCIL_TENSIONS)


@pytest.mark.asyncio
@pytest.mark.parametrize("roster", [*TRIOS.values(), "fromm,arendt,blake"])
async def test_new_trio_runs_a_full_mock_session(monkeypatch, roster):
    from config import settings
    from session import SessionManager
    from utils.observation_limits import DISPLAY_FIELDS

    monkeypatch.setattr(settings, "council_roster", roster)
    ids = roster.split(",")
    sm = SessionManager()
    sm.start_session()
    for _ in range(3):
        result = await sm.run_turn("What brought you here?", "I came because I needed quiet.", [])
        assert result.decision.chosen_asker in ids
        assert result.decision.next_question
        assert list(result.reflections) == ids
        assert [line.speaker for line in result.conversation] == ids
        for member_id, reflection in result.reflections.items():
            assert reflection[DISPLAY_FIELDS[member_id]]
            assert 0 <= reflection["color_intensity"] <= 100
    final = await sm.end_session()
    assert final.final_question


def test_api_serves_new_council_profiles_in_spanish(monkeypatch):
    from fastapi.testclient import TestClient

    import app as app_mod
    from config import settings

    monkeypatch.setattr(settings, "council_roster", "montaigne,murdoch,frankl")
    client = TestClient(app_mod.app)
    data = client.get("/api/council", headers={"Accept-Language": "es"}).json()
    assert data["roster"] == ["montaigne", "murdoch", "frankl"]
    assert [m["role"] for m in data["members"]] == [
        "El Ensayista",
        "Filósofa de la atención",
        "Psiquiatra existencial",
    ]
    assert [m["css_class"] for m in data["members"]] == ["arabi", "morrison", "kierkegaard"]

    start = client.post("/api/session/start", headers={"Accept-Language": "en"}).json()
    assert start["council_roster"] == ["montaigne", "murdoch", "frankl"]
    turn = client.post(
        f"/api/session/{start['session_id']}/answer",
        json={"transcript": "I am testing the new council."},
    ).json()
    assert turn["chosen_asker"] in {"montaigne", "murdoch", "frankl"}
    assert set(turn["reflections"]) == {"montaigne", "murdoch", "frankl"}


@pytest.mark.asyncio
async def test_live_path_with_a_stub_client(monkeypatch):
    """Exercise the real (non-mock) code path with a fake SDK client."""
    import agents._speak as speak_mod
    import agents.council as council_mod
    import agents.member_agent as member_mod
    from agents.council import AgentCouncil
    from agents.roster import parse_roster
    from models import TurnContext

    calls = []

    class FakeMessages:
        def create(self, **kwargs):
            calls.append(kwargs)
            assert "temperature" not in kwargs
            system = kwargs["system"]
            assert isinstance(system, list) and system[0].get("cache_control")
            tail = " ".join(block["text"] for block in system[1:])
            full = " ".join(block["text"] for block in system)
            if "chosen_asker" in full:
                body = {"chosen_asker": "murdoch", "next_question": "Who do you want to see more clearly?"}
            elif '"line"' in tail:
                body = {"line": "I want to stay with the word they chose."}
            else:
                body = {
                    "read": "They said quiet. Quiet is the word they trusted.",
                    "note_one": "A small true detail.",
                    "note_two": "Two things, both true.",
                    "color_intensity": 64,
                }
            return SimpleNamespace(
                stop_reason="end_turn",
                content=[SimpleNamespace(text=json.dumps(body))],
                usage=SimpleNamespace(
                    input_tokens=1,
                    output_tokens=1,
                    cache_creation_input_tokens=0,
                    cache_read_input_tokens=0,
                ),
            )

    fake = SimpleNamespace(messages=FakeMessages())
    for mod in (speak_mod, council_mod, member_mod):
        monkeypatch.setattr(mod, "get_anthropic_client", lambda: fake)

    council = AgentCouncil(parse_roster("montaigne,murdoch,frankl"))
    result = await council.run_turn(
        TurnContext(question="What brought you here?", transcript="I came for quiet."),
        "[]",
    )
    assert result["decision"]["chosen_asker"] == "murdoch"
    assert result["reflections"]["montaigne"]["read"].startswith("They said quiet")
    assert [line["speaker"] for line in result["conversation"]] == ["montaigne", "murdoch", "frankl"]
    assert len(calls) == 3 + 3 + 1  # reflect x3, speak x3, decide x1


@pytest.mark.asyncio
async def test_member_reflection_falls_back_on_bad_json(monkeypatch):
    import agents.member_agent as member_mod
    from agents.member_agent import MemberAgent
    from models import TurnContext

    class FakeMessages:
        def create(self, **kwargs):
            return SimpleNamespace(
                stop_reason="end_turn",
                content=[SimpleNamespace(text="I will think about this first.")],
                usage=SimpleNamespace(
                    input_tokens=1,
                    output_tokens=1,
                    cache_creation_input_tokens=0,
                    cache_read_input_tokens=0,
                ),
            )

    monkeypatch.setattr(member_mod, "get_anthropic_client", lambda: SimpleNamespace(messages=FakeMessages()))
    agent = MemberAgent("oliver", ["hanh", "dubois", "oliver"])
    reflection = await agent.reflect(TurnContext(question="q", transcript="a"))
    assert reflection.read and 0 <= reflection.color_intensity <= 100


def _stub_client(captured):
    class FakeMessages:
        def create(self, **kwargs):
            captured.append(kwargs)
            system = kwargs["system"]
            full = " ".join(b["text"] for b in system) if isinstance(system, list) else system
            if "final_question" in full:
                body = {"final_question": "What do you want to carry out of this room?", "reasoning": "r"}
            elif "chosen_asker" in full:
                body = {"chosen_asker": "arendt", "next_question": "Who disagrees with you?"}
            elif '"line"' in full:
                body = {"line": "I am listening."}
            elif "vision_read" in full:
                body = {
                    "vision_read": "They said quiet.",
                    "symbols": ["a lamp"],
                    "blocked_imagination": "None.",
                    "color_intensity": 40,
                }
            else:
                body = {"read": "They said quiet.", "note_one": "a", "note_two": "b", "color_intensity": 50}
            return SimpleNamespace(
                stop_reason="end_turn",
                content=[SimpleNamespace(text=json.dumps(body))],
                usage=SimpleNamespace(
                    input_tokens=1,
                    output_tokens=1,
                    cache_creation_input_tokens=0,
                    cache_read_input_tokens=0,
                ),
            )

    return SimpleNamespace(messages=FakeMessages())


def test_every_council_has_a_chair_who_sits_on_it():
    from agents.roster import parse_roster
    from council_members import COUNCILS, chair_for

    assert len(COUNCILS) == 6
    for council in COUNCILS:
        assert len(council["members"]) == 3
        assert council["chair"] in council["members"]
        parse_roster(",".join(council["members"]))  # every member id is valid
        assert chair_for(council["members"]) == council["chair"]
        assert chair_for(reversed(council["members"])) == council["chair"]
    assert chair_for(["arabi", "morrison", "kierkegaard"]) == "kierkegaard"
    assert chair_for(["arabi", "montaigne", "frankl"]) == "kierkegaard"  # no council: default chair


def test_members_are_unique_across_councils_except_blake_backup():
    from council_members import COUNCILS

    seats = [m for council in COUNCILS for m in council["members"]]
    assert len(seats) == len(set(seats))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "roster,chair_name",
    [
        ("arabi,morrison,kierkegaard", "Kierkegaard"),
        ("montaigne,murdoch,frankl", "Michel de Montaigne"),
        ("spinoza,thoreau,leguin", "Baruch Spinoza"),
        ("hanh,dubois,oliver", "W. E. B. Du Bois"),
        ("fromm,arendt,blake", "Hannah Arendt"),
        ("buber,james,butler", "William James"),
    ],
)
async def test_final_question_is_written_by_the_chair(monkeypatch, roster, chair_name):
    import agents.delta_agent as delta_mod
    import agents.member_agent as member_mod
    from config import settings
    from session import SessionManager

    captured = []
    fake = _stub_client(captured)
    monkeypatch.setattr(delta_mod, "get_anthropic_client", lambda: fake)
    monkeypatch.setattr(member_mod, "get_anthropic_client", lambda: fake)
    monkeypatch.setattr(settings, "council_roster", roster)

    sm = SessionManager()
    sm.start_session()
    final = await sm.end_session()
    assert final.final_question
    assert len(captured) == 1
    system = captured[0]["system"]
    tail = " ".join(b["text"] for b in system[1:])
    assert f"You are {chair_name}." in tail
    assert "this time before" in tail  # the title-echo rule travels with every chair


def test_council_iv_seats_blake_with_fromm_and_arendt():
    from agents.roster import member_profiles_for_roster, parse_roster
    from prompt_training.system_blocks import cached_system_base

    roster = parse_roster("fromm,arendt,blake")
    base = cached_system_base(roster)
    assert "WILLIAM BLAKE" in base.upper() and "ERICH FROMM" in base
    assert "ibn arabi" not in base.lower()
    assert "Blake trusts the live image" in base
    classes = [p["css_class"] for p in member_profiles_for_roster(roster)]
    assert sorted(classes) == ["arabi", "kierkegaard", "morrison"]


@pytest.mark.asyncio
async def test_original_agents_describe_the_council_they_actually_sit_on(monkeypatch):
    import agents.lambda_agent as lambda_mod
    from agents.lambda_agent import LambdaAgent
    from models import TurnContext

    captured = []
    monkeypatch.setattr(lambda_mod, "get_anthropic_client", lambda: _stub_client(captured))
    await LambdaAgent(["fromm", "arendt", "blake"]).reflect(TurnContext(question="q", transcript="a"))
    prefix = captured[0]["system"][0]["text"]
    assert "ERICH FROMM" in prefix
    assert "Ibn Arabi" not in prefix

    captured.clear()
    await LambdaAgent().reflect(TurnContext(question="q", transcript="a"))
    assert "Ibn Arabi" in captured[0]["system"][0]["text"]  # unseated: original default, unchanged


# --- hourly rotation -------------------------------------------------------------------------

ROTATION_ORDER = [
    ("arabi", "morrison", "kierkegaard"),
    ("montaigne", "murdoch", "frankl"),
    ("spinoza", "thoreau", "leguin"),
    ("hanh", "dubois", "oliver"),
    ("fromm", "arendt", "blake"),
    ("buber", "james", "butler"),
]


def _mexico_city(hour, day=18):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    return datetime(2026, 11, day, hour, 30, tzinfo=ZoneInfo("America/Mexico_City"))


def test_council_rotates_one_per_hour_in_order_by_mexico_city_time(monkeypatch):
    from agents.roster import current_roster
    from config import settings

    monkeypatch.setattr(settings, "council_roster", "")
    for hour in range(24):
        assert tuple(current_roster(_mexico_city(hour))) == ROTATION_ORDER[hour % 6], hour
    # Same wall-clock hour on another day, and the hour boundary itself.
    assert tuple(current_roster(_mexico_city(7, day=19))) == ROTATION_ORDER[1]
    from datetime import datetime
    from zoneinfo import ZoneInfo

    on_the_hour = datetime(2026, 11, 18, 3, 0, 0, tzinfo=ZoneInfo("America/Mexico_City"))
    just_before = datetime(2026, 11, 18, 2, 59, 59, tzinfo=ZoneInfo("America/Mexico_City"))
    assert tuple(current_roster(on_the_hour)) == ROTATION_ORDER[3]
    assert tuple(current_roster(just_before)) == ROTATION_ORDER[2]


def test_rotation_uses_mexico_city_not_utc(monkeypatch):
    from datetime import datetime, timezone

    from agents.roster import current_roster
    from config import settings

    monkeypatch.setattr(settings, "council_roster", "")
    # 07:30 UTC is 01:30 in Mexico City (UTC-6): the second council, not the second-from-UTC one.
    assert tuple(current_roster(datetime(2026, 11, 18, 7, 30, tzinfo=timezone.utc))) == ROTATION_ORDER[1]


def test_rotation_falls_back_to_utc_minus_six_without_a_tz_database(monkeypatch):
    from datetime import datetime, timezone

    import agents.roster as roster_mod
    from config import settings

    def missing(_name):
        raise roster_mod.ZoneInfoNotFoundError("no tzdata")

    monkeypatch.setattr(settings, "council_roster", "")
    monkeypatch.setattr(roster_mod, "ZoneInfo", missing)
    assert tuple(roster_mod.current_roster(datetime(2026, 11, 18, 9, 30, tzinfo=timezone.utc))) == ROTATION_ORDER[3]


def test_pinned_roster_overrides_rotation(monkeypatch):
    from agents.roster import current_roster
    from config import settings

    monkeypatch.setattr(settings, "council_roster", "spinoza,thoreau,leguin")
    assert current_roster(_mexico_city(0)) == ["spinoza", "thoreau", "leguin"]


def test_session_keeps_its_council_when_the_hour_changes(monkeypatch):
    import session as session_mod
    from config import settings

    monkeypatch.setattr(settings, "council_roster", "")
    clock = {"hour": 1}
    monkeypatch.setattr(
        session_mod, "current_roster", lambda: list(ROTATION_ORDER[clock["hour"] % 6])
    )
    sm = session_mod.SessionManager()
    assert sm.council_roster == list(ROTATION_ORDER[1])
    clock["hour"] = 2
    assert sm.council_roster == list(ROTATION_ORDER[1])
    assert session_mod.SessionManager().council_roster == list(ROTATION_ORDER[2])


def test_start_response_reports_the_sessions_own_council(monkeypatch):
    from fastapi.testclient import TestClient

    import app as app_mod
    import session as session_mod
    from config import settings

    monkeypatch.setattr(settings, "council_roster", "")
    seated = iter([ROTATION_ORDER[3], ROTATION_ORDER[4]])
    monkeypatch.setattr(session_mod, "current_roster", lambda: list(next(seated)))
    monkeypatch.setattr(app_mod, "current_roster", lambda: list(ROTATION_ORDER[5]))
    client = TestClient(app_mod.app)
    start = client.post("/api/session/start", headers={"Accept-Language": "en"}).json()
    assert start["council_roster"] == list(ROTATION_ORDER[3])
    assert [m["id"] for m in start["council"]] == list(ROTATION_ORDER[3])


def test_spoken_lines_are_plain_and_capped():
    from agents._speak import tidy_spoken_line

    text = "Viktor says *learn* now. Second one. Third? Fourth sentence here. Fifth."
    assert tidy_spoken_line(text) == "Viktor says learn now. Second one. Third?"


def test_speak_prompt_names_others_by_surname():
    from prompt_training.member_prompts import speak_system

    text = speak_system("fromm", ["fromm", "arendt", "blake"])[-1]["text"]
    assert "(Arendt, Blake)" in text
