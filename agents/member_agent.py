"""One agent class for every member defined in council_members.py."""

from __future__ import annotations

import asyncio
import json

from pydantic import ValidationError

from agents._client import create_message, get_anthropic_client, parse_json_response
from agents._reflect_coerce import coerce_member_reflect
from agents._speak import call_speak, speak_user_block, tidy_spoken_line
from agents.roster import CouncilMemberId
from config import settings
from council_members import MEMBERS
from models import ConversationLine, DeltaFinal, MemberReflection, TurnContext
from prompt_training.member_prompts import final_system, reflect_system, speak_system
from utils.locale import apply_locale_system, normalize_locale


def _mock_reflect(member_id: str, ctx: TurnContext) -> MemberReflection:
    name = MEMBERS[member_id]["short"]
    if normalize_locale(ctx.locale) == "es":
        return MemberReflection(
            read=f"Sus palabras se sostienen solas; {name} las escucha tal como llegaron.",
            note_one="Lo que dijeron no necesita ser descifrado.",
            note_two="Lo que digan después es suyo para decirlo.",
            color_intensity=60,
        )
    return MemberReflection(
        read=f"Their words stand on their own; {name} is listening to them as they came.",
        note_one="What they said does not need decoding.",
        note_two="Whatever they say next is theirs to say.",
        color_intensity=60,
    )


def _mock_speak(member_id: str, ctx: TurnContext, conversation: list[ConversationLine]) -> str:
    name = MEMBERS[member_id]["short"]
    if normalize_locale(ctx.locale) == "es":
        return f"Soy {name}, y quiero quedarme un momento más con las palabras que esta persona eligió."
    return f"I am {name}, and I want to stay a little longer with the words this person chose."


def _mock_final(locale: str) -> DeltaFinal:
    if normalize_locale(locale) == "es":
        return DeltaFinal(
            final_question="¿Qué quieres llevarte contigo al salir de esta sala?",
            reasoning="La sesión siguió sus palabras; una última pregunta deja la puerta abierta.",
        )
    return DeltaFinal(
        final_question="What do you want to carry with you out of this room?",
        reasoning="The session stayed with their own words; one last question leaves the door open.",
    )


class MemberAgent:
    def __init__(self, member_id: str, roster: list[CouncilMemberId]) -> None:
        if member_id not in MEMBERS:
            raise ValueError(f"No member data for {member_id!r}")
        self.member_id = member_id
        self._roster = list(roster)
        self._reflect_system = reflect_system(member_id, self._roster)
        self._speak_system = speak_system(member_id, self._roster)
        self._final_system = final_system(member_id, self._roster)

    async def reflect(self, ctx: TurnContext) -> MemberReflection:
        client = get_anthropic_client()
        if client is None:
            return await asyncio.to_thread(_mock_reflect, self.member_id, ctx)

        def _call() -> MemberReflection:
            msg = create_message(
                client,
                label=f"{self.member_id}.reflect",
                model=settings.anthropic_model,
                max_tokens=350,
                system=apply_locale_system(self._reflect_system, ctx.locale),
                messages=[
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "question": ctx.question,
                                "transcript": ctx.transcript,
                                "locale": normalize_locale(ctx.locale),
                            },
                            ensure_ascii=False,
                        ),
                    },
                ],
            )
            try:
                return parse_json_response(msg.content[0].text, MemberReflection)
            except (ValueError, ValidationError):
                return MemberReflection.model_validate(coerce_member_reflect({}))

        return await asyncio.to_thread(_call)

    async def speak(
        self,
        ctx: TurnContext,
        reflections: dict,
        conversation: list[ConversationLine],
    ) -> str:
        client = get_anthropic_client()
        if client is None:
            return await asyncio.to_thread(_mock_speak, self.member_id, ctx, conversation)

        user = speak_user_block(ctx, self.member_id, reflections, conversation)

        def _call() -> str:
            return tidy_spoken_line(
                call_speak(
                    self._speak_system,
                    user,
                    label=f"{self.member_id}.speak",
                    max_tokens=350,
                    locale=ctx.locale,
                )
            )

        return await asyncio.to_thread(_call)

    async def final_question(self, history_snippet: str, locale: str = "en") -> DeltaFinal:
        """Closing question, used when this member chairs the council."""
        client = get_anthropic_client()
        if client is None:
            return await asyncio.to_thread(_mock_final, locale)

        def _call() -> DeltaFinal:
            msg = create_message(
                client,
                label=f"{self.member_id}.final",
                model=settings.anthropic_model,
                max_tokens=400,
                system=apply_locale_system(self._final_system, locale),
                messages=[
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "full_session": history_snippet,
                                "locale": normalize_locale(locale),
                            },
                            ensure_ascii=False,
                        ),
                    },
                ],
            )
            try:
                return parse_json_response(msg.content[0].text, DeltaFinal)
            except (ValueError, ValidationError):
                return _mock_final(locale)

        return await asyncio.to_thread(_call)
