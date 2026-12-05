from __future__ import annotations

import json
from typing import Any

import re

from pydantic import BaseModel, ValidationError

from utils.locale import apply_locale_system, normalize_locale

from agents._client import (
    create_message,
    extract_json_block,
    get_anthropic_client,
    parse_json_response,
)
from config import settings
from utils.question_limits import limit_question_sentences
from models import ConversationLine, TurnContext


class SpeakLine(BaseModel):
    line: str


FALLBACK_SPEAK_LINE = {
    "en": "I am listening, and what you said matters.",
    "es": "Te estoy escuchando, y lo que dijiste importa.",
}


def parse_speak_line(text: str, locale: str = "en") -> str:
    try:
        return parse_json_response(text, SpeakLine).line.strip()
    except (ValueError, ValidationError):
        line = extract_json_block(text).strip()
        if line:
            return line
        return FALLBACK_SPEAK_LINE.get(normalize_locale(locale), FALLBACK_SPEAK_LINE["en"])


def tidy_spoken_line(text: str, max_sentences: int = 3) -> str:
    """Plain text, at most max_sentences: no markdown emphasis, as with the original members."""
    cleaned = re.sub(r"\*+|`+", "", text or "")
    cleaned = re.sub(r"(?<!\w)_+(.+?)_+(?!\w)", r"\1", cleaned)
    cleaned = re.sub(r"(?m)^\s*#+\s*", "", cleaned)
    return limit_question_sentences(cleaned, max_sentences)


def _reflections_payload(
    speaker: str,
    reflections: dict[str, Any],
) -> dict[str, Any]:
    others = {k: v for k, v in reflections.items() if k != speaker}
    return {
        "your_reflection": reflections[speaker],
        "others_reflections": others,
    }


def speak_user_block(
    ctx: TurnContext,
    speaker: str,
    reflections: dict[str, Any],
    conversation: list[ConversationLine],
) -> str:
    return json.dumps(
        {
            "question": ctx.question,
            "participant_answer": ctx.transcript,
            "locale": normalize_locale(ctx.locale),
            **_reflections_payload(speaker, reflections),
            "conversation_so_far": [c.model_dump() for c in conversation],
        },
        ensure_ascii=False,
    )


def call_speak(
    system: str | list,
    user_content: str,
    *,
    label: str = "council.speak",
    max_tokens: int = 180,
    locale: str = "en",
) -> str:
    client = get_anthropic_client()
    if client is None:
        raise RuntimeError("mock should not call call_speak")
    msg = create_message(
        client,
        label=label,
        model=settings.anthropic_model,
        max_tokens=max_tokens,
        system=apply_locale_system(system, locale),
        messages=[{"role": "user", "content": user_content}],
    )
    text = msg.content[0].text
    return parse_speak_line(text, locale)
