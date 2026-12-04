from __future__ import annotations

import threading
from typing import Any, Literal

from council_members import MEMBERS as NEW_MEMBERS

Locale = Literal["en", "es"]

SPANISH_DIALOGUE_INSTRUCTION = """
The participant's browser is set to Spanish. Write ALL of your output in Spanish:
- every JSON string value (reflection fields, spoken lines, questions, reasoning)
- natural, literary Spanish—not stiff translation
- keep council member names as proper names (Ibn Arabi, Toni Morrison, Kierkegaard, etc.)
- questions must use plain everyday Spanish anyone can understand on first reading
- no untranslated jargon or specialized foreign terms
- the participant's gender is unknown: never él/ella for them; use esta persona, su, se, le, or tú/te
""".strip()

PARTICIPANT_THEY_INSTRUCTION = """
GENDER (hard rule): The participant's gender is unknown.
English: they/them/their only. Never he, she, him, her, his, himself, herself for the participant.
Spanish: never él or ella for the participant. Use esta persona, su, se, le, or tú/te when addressing them.
Do not infer gender from name, voice, or story. Historical he/she for named council members is allowed.
""".strip()

REPHRASE_SYSTEM: dict[Locale, str] = {
    "en": (
        "Rephrase the council's question so anyone can understand it. "
        "Use plain everyday English. No jargon, no untranslated foreign terms, "
        "no metaphysical vocabulary. One or two short sentences. "
        "The participant's gender is unknown: they/them/their only, never he or she. "
        "Output ONLY the rephrased question text, no quotes or preamble."
    ),
    "es": (
        "Reformula la pregunta del consejo para que cualquiera pueda entenderla. "
        "Usa un español cotidiano y claro. Sin jerga, sin términos extranjeros sin traducir, "
        "sin vocabulario metafísico. Una o dos frases cortas. "
        "El género de la persona participante es desconocido: nunca él ni ella; usa esta persona, su, se, le, o tú/te. "
        "Devuelve SOLO el texto de la pregunta reformulada, sin comillas ni preámbulo."
    ),
}

INITIAL_QUESTIONS: dict[Locale, tuple[str, ...]] = {
    "en": (
        "What brought you here?",
        "What feels most alive in your life right now?",
        "Where do you feel between one thing and another?",
        "What are you trying to understand about your life?",
        "What matters to you more than it used to?",
        "What has changed recently that you are still learning to live with?",
        "What feels unfinished in your life right now?",
        "What do you hope will remain true in your life, no matter what else changes?",
        "What has been occupying your thoughts lately?",
        "What part of your life needs your attention?",
        "What feels possible now that did not before?",
        "What have you begun to see differently lately?",
        "What did you once want that you no longer do?",
        "Where in your life do you feel most like yourself?",
        "What are you waiting for?",
        "What would you do with a day that belonged only to you?",
        "What has surprised you about yourself recently?",
        "What feels heavy in your life, and what feels light?",
        "When did something last move you, and what was it?",
        "What do you wish someone would ask you?",
        "What would you like to understand better about someone in your life?",
        "What is a question you have been living with?",
    ),
    "es": (
        "¿Qué te trajo aquí?",
        "¿Qué se siente más vivo en tu vida ahora mismo?",
        "¿Dónde te sientes entre una cosa y otra?",
        "¿Qué intentas comprender sobre tu vida?",
        "¿Qué te importa más que antes?",
        "¿Qué ha cambiado recientemente y todavía estás aprendiendo a vivir con ello?",
        "¿Qué se siente inconcluso en tu vida ahora mismo?",
        "¿Qué esperas que siga siendo verdad en tu vida, sin importar qué más cambie?",
        "¿Qué ha estado ocupando tus pensamientos últimamente?",
        "¿Qué parte de tu vida necesita tu atención?",
        "¿Qué se siente posible ahora que antes no?",
        "¿Qué has comenzado a ver de otra manera últimamente?",
        "¿Qué quisiste alguna vez y ya no quieres?",
        "¿En qué parte de tu vida te sientes más como tú?",
        "¿Qué estás esperando?",
        "¿Qué harías con un día que fuera solo tuyo?",
        "¿Qué te ha sorprendido de ti recientemente?",
        "¿Qué se siente pesado en tu vida y qué se siente ligero?",
        "¿Cuándo fue la última vez que algo te conmovió, y qué fue?",
        "¿Qué desearías que alguien te preguntara?",
        "¿Qué te gustaría entender mejor sobre alguien en tu vida?",
        "¿Qué pregunta has estado viviendo?",
    ),
}

_INITIAL_QUESTION_INDEX: dict[Locale, int] = {"en": 0, "es": 0}
_INITIAL_QUESTION_LOCK = threading.Lock()

COUNCIL_PROFILE_I18N: dict[Locale, dict[str, dict[str, str]]] = {
    "en": {
        "arabi": {
            "role": "The Threshold",
            "bio_role": (
                "Reads what is already opening in this person—not waiting for life to start, "
                "but meeting them in the in-between place where the most real things happen."
            ),
            "bio_pro": (
                "Andalusian mystic philosopher whose work on imagination, the threshold, "
                "and the self as mirror remains among the most rigorous metaphysics "
                "of human experience."
            ),
        },
        "morrison": {
            "role": "The Clearing",
            "bio_role": (
                "Sees through language to what is actually present — the word chosen over another word, "
                "what is named and what is carefully left unnamed. Holds the stories that shaped you, "
                "and what must be named before it can be lived. Practical and undeceived: "
                "neither cosmic nor urgent, but clear."
            ),
            "bio_pro": (
                "American writer and professor whose fiction and criticism insist "
                "that what is unspoken and unwitnessed still shapes the present."
            ),
        },
        "kierkegaard": {
            "role": "The Leap",
            "bio_role": (
                "Names the dread of freedom—the choice you postpone—and presses you "
                "toward a question that demands you decide how to live."
            ),
            "bio_pro": (
                "Danish philosopher and theologian, a founder of existential thought, "
                "who wrote on faith, anxiety, and the leap of choice."
            ),
        },
    },
    "es": {
        "arabi": {
            "role": "El Umbral",
            "bio_role": (
                "Lee lo que ya se abre en esta persona—no esperando a que la vida comience, "
                "sino encontrando a esta persona en el lugar intermedio donde ocurren las cosas más reales."
            ),
            "bio_pro": (
                "Filósofo místico andalusí cuya obra sobre la imaginación, el umbral "
                "y el yo como espejo sigue siendo una de las metafísicas más rigurosas "
                "de la experiencia humana."
            ),
        },
        "morrison": {
            "role": "El Claro",
            "bio_role": (
                "Ve a través del lenguaje lo que realmente está presente: la palabra elegida "
                "frente a otra, lo que se nombra y lo que se deja cuidadosamente sin nombrar. "
                "Sostiene las historias que te formaron y lo que debe nombrarse antes de poder vivirse. "
                "Práctica y sin ilusiones: ni cósmica ni urgente, pero clara."
            ),
            "bio_pro": (
                "Escritora y profesora estadounidense cuya ficción y crítica insisten "
                "en que lo no dicho y lo no presenciado sigue moldeando el presente."
            ),
        },
        "kierkegaard": {
            "role": "El Salto",
            "bio_role": (
                "Nombra el pavor de la libertad—la elección que pospones—y te empuja "
                "hacia una pregunta que exige decidir cómo vivir."
            ),
            "bio_pro": (
                "Filósofo y teólogo danés, fundador del pensamiento existencial, "
                "que escribió sobre la fe, la angustia y el salto de la elección."
            ),
        },
    },
}

for _member_id, _m in NEW_MEMBERS.items():
    COUNCIL_PROFILE_I18N["en"][_member_id] = {
        "role": _m["role_en"],
        "bio_role": _m["bio_role_en"],
        "bio_pro": _m["bio_pro_en"],
    }
    COUNCIL_PROFILE_I18N["es"][_member_id] = {
        "role": _m["role_es"],
        "bio_role": _m["bio_role_es"],
        "bio_pro": _m["bio_pro_es"],
    }

EXPORT_UI: dict[Locale, dict[str, str]] = {
    "en": {
        "page_title": "Before — session",
        "heading": "In This Time Before",
        "question": "Question",
        "observations": "Observations",
        "conversation": "Conversation",
        "asks_next": "asks next",
        "final_question": "Your final question",
        "footer": "Generated from In This Time Before",
        "council": "Council",
    },
    "es": {
        "page_title": "Before — sesión",
        "heading": "En este tiempo previo",
        "question": "Pregunta",
        "observations": "Observaciones",
        "conversation": "Conversación",
        "asks_next": "pregunta a continuación",
        "final_question": "Tu pregunta final",
        "footer": "Generado desde In This Time Before",
        "council": "Consejo",
    },
}


def resolve_locale(accept_language: str | None) -> Locale:
    if not accept_language:
        return "en"
    # Prefer Spanish if it appears anywhere in the browser's language settings.
    for part in accept_language.split(","):
        tag = part.split(";")[0].strip().lower()
        if tag.startswith("es"):
            return "es"
    for part in accept_language.split(","):
        tag = part.split(";")[0].strip().lower()
        if tag.startswith("en"):
            return "en"
    return "en"


def normalize_locale(locale: str | None) -> Locale:
    return "es" if locale and str(locale).lower().startswith("es") else "en"


def apply_locale_system(system: str | list[dict[str, Any]], locale: str | None) -> str | list[dict[str, Any]]:
    if normalize_locale(locale) != "es":
        return system
    if isinstance(system, str):
        return f"{system.rstrip()}\n\n{SPANISH_DIALOGUE_INSTRUCTION}"
    if isinstance(system, list):
        blocks = [dict(block) for block in system]
        last = blocks[-1]
        last["text"] = f"{last.get('text', '').rstrip()}\n\n{SPANISH_DIALOGUE_INSTRUCTION}"
        blocks[-1] = last
        return blocks
    return system


def initial_question(locale: Locale) -> str:
    questions = INITIAL_QUESTIONS[locale]
    with _INITIAL_QUESTION_LOCK:
        index = _INITIAL_QUESTION_INDEX[locale]
        _INITIAL_QUESTION_INDEX[locale] = (index + 1) % len(questions)
    return questions[index]


def export_ui(locale: Locale) -> dict[str, str]:
    return EXPORT_UI[locale]


def localize_member_profile(member: dict, locale: Locale) -> dict:
    patch = COUNCIL_PROFILE_I18N[locale].get(member["id"])
    if not patch:
        return member
    return {**member, **patch}


def localize_member_profiles(members: list[dict], locale: Locale) -> list[dict]:
    return [localize_member_profile(m, locale) for m in members]
