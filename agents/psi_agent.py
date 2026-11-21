from __future__ import annotations

import asyncio
import json

from pydantic import ValidationError

from agents._client import create_message, get_anthropic_client, parse_json_response
from agents._reflect_coerce import coerce_psi_reflect
from agents._speak import call_speak, speak_user_block
from prompt_training.prompts import MORRISON_SPEAK, PSI_REFLECT
from config import settings
from prompt_training.system_blocks import rebase_system
from utils.locale import apply_locale_system, normalize_locale
from models import (
    ConversationLine,
    KierkegaardReflection,
    LambdaOutput,
    PsiOutput,
    TurnContext,
)


def _mock_reflect(ctx: TurnContext) -> PsiOutput:
    if normalize_locale(ctx.locale) == "es":
        return PsiOutput(
            witness_read="Sus palabras se sostienen solas; no piden ser descifradas.",
            carried_story="Lo que cargan es suyo para nombrar, no nuestro para adivinar.",
            color_intensity=70,
        )
    return PsiOutput(
        witness_read="Their words stand on their own; nothing here is asking to be decoded.",
        carried_story="What they carry is theirs to name, not ours to guess.",
        color_intensity=70,
    )


def _mock_speak(
    ctx: TurnContext,
    conversation: list[ConversationLine],
) -> str:
    if normalize_locale(ctx.locale) == "es":
        if len(conversation) == 1:
            prior = conversation[0].speaker
            if prior == "arabi":
                return (
                    "Arabi, los ampliarías hacia el umbral—pero están sobre lo que "
                    "su gente cargó. No lo trasciendes; lo integras, o los dejas huérfanos."
                )
            return (
                "Blake, quemarías el pasado para ver—pero están sobre lo que su gente "
                "cargó. No lo trasciendes; lo integras, o los dejas huérfanos."
            )
        return "Lo que dijeron tiene ancestros. Nómbralos antes de pedirles que salten."
    if len(conversation) == 1:
        prior = conversation[0].speaker
        if prior == "arabi":
            return (
                "Arabi, you would widen them into the threshold—but they stand on what "
                "their people carried. You do not transcend that; you integrate it, or you leave them orphaned."
            )
        return (
            "Blake, you would burn the past to see—but they stand on what their people "
            "carried. You do not transcend that; you integrate it, or you leave them orphaned."
        )
    return "What they said has ancestors. Name them before you ask them to leap."


class PsiAgent:
    member_id = "morrison"

    def __init__(self, roster: list | None = None) -> None:
        self._roster = roster

    async def reflect(self, ctx: TurnContext) -> PsiOutput:
        client = get_anthropic_client()
        if client is None:
            return await asyncio.to_thread(_mock_reflect, ctx)

        def _call() -> PsiOutput:
            msg = create_message(
                client,
                label="morrison.reflect",
                model=settings.anthropic_model,
                max_tokens=350,
                system=apply_locale_system(rebase_system(PSI_REFLECT, self._roster), ctx.locale),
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
                return parse_json_response(msg.content[0].text, PsiOutput)
            except (ValueError, ValidationError):
                return PsiOutput.model_validate(coerce_psi_reflect({}))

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
            return call_speak(rebase_system(MORRISON_SPEAK, self._roster), user, label="morrison.speak", max_tokens=350, locale=ctx.locale)

        return await asyncio.to_thread(_call)
