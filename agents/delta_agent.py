from __future__ import annotations

import asyncio
import json

from pydantic import ValidationError

from agents._client import create_message, get_anthropic_client, parse_json_response
from agents._reflect_coerce import coerce_kierkegaard_reflect
from agents._speak import call_speak, speak_user_block
from prompt_training.prompts import DELTA_FINAL_SYSTEM, KIERKEGAARD_REFLECT, KIERKEGAARD_SPEAK
from config import settings
from prompt_training.system_blocks import rebase_system
from utils.locale import apply_locale_system, normalize_locale
from models import (
    ConversationLine,
    DeltaFinal,
    KierkegaardReflection,
    TurnContext,
)


def _mock_reflect(ctx: TurnContext) -> KierkegaardReflection:
    if normalize_locale(ctx.locale) == "es":
        return KierkegaardReflection(
            dread_read=(
                "Hay un sentimiento real en lo que dijeron, incluso donde "
                "las palabras se quedaron cortas—eso no es un fracaso."
            ),
            avoided_choice="Nada aquí se lee como una negativa, solo una respuesta que aún busca su forma.",
            leap_pressure="Lo que elijan después es suyo para elegir.",
            color_intensity=58,
        )
    return KierkegaardReflection(
        dread_read=(
            "There is real feeling in what they said, even where the words ran "
            "out—that is not failure."
        ),
        avoided_choice="Nothing here reads as a refusal, only an answer still finding its shape.",
        leap_pressure="Whatever they choose next is theirs to choose.",
        color_intensity=58,
    )


def _mock_speak(
    ctx: TurnContext,
    conversation: list[ConversationLine],
) -> str:
    if normalize_locale(ctx.locale) == "es":
        if len(conversation) == 2:
            return (
                "Ambos hablan con verdad—y ambos honran lo que cargan. "
                "Aun así, hay una vida aquí que solo ellos pueden elegir habitar—"
                "y esa elección no se sentirá segura. Se sentirá como estar al borde de todo abierto."
            )
        return (
            "Lo que aman ya se está mostrando; la pregunta es si confiarán "
            "cuando la libertad se sienta como vértigo, no como consuelo."
        )
    if len(conversation) == 2:
        return (
            "You both speak truly—and both honor what they carry. "
            "Still, there is a life here only they can choose to inhabit—and that choice "
            "will not feel safe. It will feel like standing at the edge of everything open."
        )
    return (
        "What they love is already showing itself; the question is whether they will trust it "
        "when freedom feels like vertigo, not reassurance."
    )


def _mock_delta_final(history_summary: str, locale: str = "en") -> DeltaFinal:
    if normalize_locale(locale) == "es":
        return DeltaFinal(
            final_question="¿Qué elegirás ser?",
            reasoning=(
                "La sesión recorrió la visión, lo que cargas y la elección que pospones—"
                "en este umbral, solo basta una pregunta sobre el devenir."
            ),
        )
    return DeltaFinal(
        final_question="What will you choose to be?",
        reasoning=(
            "The session traced vision, what you carry, and the choice you postpone—"
            "at this threshold, only a question of becoming suffices."
        ),
    )


class DeltaAgent:
    member_id = "kierkegaard"

    def __init__(self, roster: list | None = None) -> None:
        self._roster = roster

    async def reflect(self, ctx: TurnContext) -> KierkegaardReflection:
        client = get_anthropic_client()
        if client is None:
            return await asyncio.to_thread(_mock_reflect, ctx)

        def _call() -> KierkegaardReflection:
            msg = create_message(
                client,
                label="kierkegaard.reflect",
                model=settings.anthropic_model,
                max_tokens=350,
                system=apply_locale_system(rebase_system(KIERKEGAARD_REFLECT, self._roster), ctx.locale),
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
                return parse_json_response(msg.content[0].text, KierkegaardReflection)
            except (ValueError, ValidationError):
                return KierkegaardReflection.model_validate(coerce_kierkegaard_reflect({}))

        return await asyncio.to_thread(_call)

    async def speak(
        self,
        ctx: TurnContext,
        reflections: dict,
        conversation: list[ConversationLine],
    ) -> str:
        client = get_anthropic_client()
        if client is None:
            return await asyncio.to_thread(_mock_speak, ctx, conversation)

        user = speak_user_block(ctx, self.member_id, reflections, conversation)

        def _call() -> str:
            return call_speak(rebase_system(KIERKEGAARD_SPEAK, self._roster), user, label="kierkegaard.speak", max_tokens=350, locale=ctx.locale)

        return await asyncio.to_thread(_call)

    async def final_question(self, history_snippet: str, locale: str = "en") -> DeltaFinal:
        client = get_anthropic_client()
        if client is None:
            return await asyncio.to_thread(_mock_delta_final, history_snippet, locale)

        def _call() -> DeltaFinal:
            msg = create_message(
                client,
                label="kierkegaard.final",
                model=settings.anthropic_model,
                max_tokens=400,
                system=apply_locale_system(rebase_system(DELTA_FINAL_SYSTEM, self._roster), locale),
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
                return _mock_delta_final(history_snippet, locale)

        return await asyncio.to_thread(_call)
