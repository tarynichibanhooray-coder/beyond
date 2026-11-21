from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from pydantic import ValidationError

from agents._client import create_json_message, get_anthropic_client, parse_json_response
from agents.arabi_agent import ArabiAgent
from agents.delta_agent import DeltaAgent
from agents.lambda_agent import LambdaAgent
from agents.member_agent import MemberAgent
from agents.psi_agent import PsiAgent
from agents.roster import MEMBER_PROFILES, CouncilMemberId, display_label, display_name, parse_roster
from council_members import MEMBERS as NEW_MEMBERS
from council_members import chair_for
from prompt_training.member_prompts import council_decide_system
from config import settings
from utils.locale import apply_locale_system, normalize_locale
from utils.observation_limits import DISPLAY_FIELDS, clamp_reflection_display
from models import (
    ConversationLine,
    CouncilDecision,
    CouncilTurnResult,
    TurnContext,
)

AGENT_CLASSES = {
    "arabi": ArabiAgent,
    "blake": LambdaAgent,
    "morrison": PsiAgent,
    "kierkegaard": DeltaAgent,
}


def _mock_decide(ctx: TurnContext, conversation: list[ConversationLine], roster: list[CouncilMemberId]) -> CouncilDecision:
    chosen = roster[abs(hash(ctx.transcript)) % len(roster)]
    if normalize_locale(ctx.locale) == "es":
        questions = {
            "arabi": "¿Y si este umbral en el que estás no está antes de tu vida, sino en el lugar donde tu búsqueda se hace visible?",
            "blake": "¿Qué imagen sigue volviendo a ti cuando dejas de forzar una respuesta?",
            "morrison": "¿Qué palabra usaste ahora mismo — y qué está realmente presente en ella?",
            "kierkegaard": "¿Qué comenzarías si confiaras en que convertirte en ti mismo está permitido?",
        }
    else:
        questions = {
            "arabi": "What if this threshold you stand in is not before your life—but the place where your searching becomes visible?",
            "blake": "What image keeps returning when you stop forcing an answer?",
            "morrison": "What word did you just use — and what is actually present in it?",
            "kierkegaard": "What would you begin if you trusted that becoming yourself is allowed?",
        }
    question = questions.get(chosen)
    if question is None:
        question = NEW_MEMBERS[chosen]["examples"][0]["question"]
    return CouncilDecision(
        chosen_asker=chosen,
        next_question=question,
    )


def parse_council_decision(
    text: str,
    roster: list[CouncilMemberId],
    fallback: CouncilDecision,
) -> CouncilDecision:
    try:
        decision = parse_json_response(text, CouncilDecision)
    except (ValueError, ValidationError):
        return fallback
    if decision.chosen_asker not in roster:
        decision = decision.model_copy(update={"chosen_asker": roster[0]})
    if not decision.next_question.strip():
        return fallback
    return decision


def make_chair(roster: list[CouncilMemberId]):
    """The agent that writes this council's final question (its chair)."""
    chair_id = chair_for(roster)
    if chair_id in NEW_MEMBERS:
        return MemberAgent(chair_id, roster)
    return AGENT_CLASSES[chair_id](roster)


class AgentCouncil:
    def __init__(self, roster: list[CouncilMemberId] | None = None) -> None:
        self.roster = roster or parse_roster()
        self._agents = {
            member_id: (
                AGENT_CLASSES[member_id](self.roster)
                if member_id in AGENT_CLASSES
                else MemberAgent(member_id, self.roster)
            )
            for member_id in self.roster
        }
        self._decide_system = council_decide_system(self.roster)
        self.display_names = {member_id: display_name(member_id) for member_id in self.roster}
        self.display_labels = {member_id: display_label(member_id) for member_id in self.roster}

    async def run_turn(
        self,
        ctx: TurnContext,
        history_snippet: str,
    ) -> CouncilTurnResult:
        result: CouncilTurnResult | None = None
        async for event in self.run_turn_events(ctx, history_snippet):
            if event["type"] == "complete":
                result = event["result"]
        if result is None:
            raise RuntimeError("Turn ended without a result")
        return result

    async def run_turn_events(
        self,
        ctx: TurnContext,
        history_snippet: str,
    ) -> AsyncIterator[dict[str, Any]]:
        yield {"type": "phase", "phase": "reflect"}

        reflect_tasks = {
            member_id: self._agents[member_id].reflect(ctx) for member_id in self.roster
        }
        reflect_results = await asyncio.gather(*reflect_tasks.values())
        reflections = {
            member_id: clamp_reflection_display(member_id, result.model_dump())
            for member_id, result in zip(reflect_tasks.keys(), reflect_results, strict=True)
        }
        payload = {"type": "reflections", **{f"{k}_reflection": v for k, v in reflections.items()}}
        # Also expose generic map for future UI
        payload["reflections"] = reflections
        yield payload

        yield {"type": "phase", "phase": "deliberate", "label": "The council speaks…"}

        conversation: list[ConversationLine] = []
        reflection_models = dict(zip(reflect_tasks.keys(), reflect_results, strict=True))

        for speaker in self.roster:
            yield {
                "type": "phase",
                "phase": "speak",
                "speaker": speaker,
                "label": f"{self.display_names[speaker]} speaks…",
            }
            reflections_for_speak = {
                member_id: reflection_models[member_id].model_dump()
                for member_id in self.roster
            }
            line = await self._agents[speaker].speak(
                ctx,
                reflections_for_speak,
                conversation,
            )
            conversation.append(ConversationLine(speaker=speaker, text=line))
            yield {
                "type": "speak",
                "speaker": speaker,
                "text": line,
                "conversation": [c.model_dump() for c in conversation],
            }

        yield {"type": "phase", "phase": "decide", "label": "Formulating your next question…"}

        decision = await self._decide(
            ctx, reflections, conversation, history_snippet
        )

        result = CouncilTurnResult(
            reflections=reflections,
            conversation=conversation,
            decision=decision,
        )
        yield {"type": "complete", "result": result.model_dump()}

    async def _decide(
        self,
        ctx: TurnContext,
        reflections: dict[str, dict],
        conversation: list[ConversationLine],
        history_snippet: str,
    ) -> CouncilDecision:
        client = get_anthropic_client()
        if client is None:
            return await asyncio.to_thread(_mock_decide, ctx, conversation, self.roster)

        payload = json.dumps(
            {
                "asked": ctx.question,
                "answered": ctx.transcript,
                "locale": normalize_locale(ctx.locale),
                "askers": self.roster,
                "notes": {
                    member_id: (reflection.get(DISPLAY_FIELDS[member_id]) or "")
                    if member_id in DISPLAY_FIELDS
                    else reflection
                    for member_id, reflection in reflections.items()
                },
                "spoken": [
                    {"who": line.speaker, "said": line.text} for line in conversation
                ],
                "earlier": history_snippet,
            },
            ensure_ascii=False,
        )

        def _call() -> CouncilDecision:
            raw = create_json_message(
                client,
                label="council.decide",
                model=settings.anthropic_model,
                max_tokens=540,
                system=apply_locale_system(self._decide_system, ctx.locale),
                messages=[{"role": "user", "content": payload}],
            )
            return parse_council_decision(
                raw,
                self.roster,
                _mock_decide(ctx, conversation, self.roster),
            )

        return await asyncio.to_thread(_call)


# Backward-compatible exports for app layer
DISPLAY_NAMES = {member_id: display_name(member_id) for member_id in MEMBER_PROFILES}
