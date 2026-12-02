"""Select human-readable output language without forwarding request text to the model."""

from typing import Literal

OutputLanguage = Literal["en", "vi"]


def preferred_output_language(header: str | None) -> OutputLanguage | None:
    best: OutputLanguage | None = None
    best_quality = 0.0
    for preference in (header or "").split(","):
        tag, separator, weight = preference.strip().lower().partition(";")
        language = tag.strip().split("-", 1)[0]
        if language != "en" and language != "vi":
            continue
        try:
            quality = (
                float(weight.strip()[2:]) if separator and weight.strip().startswith("q=") else 1.0
            )
        except ValueError:
            continue
        if best_quality < quality <= 1:
            best, best_quality = language, quality
    return best


def localized_prompt(prompt: str, language: OutputLanguage | None) -> str:
    if language is None:
        return prompt
    name = "Vietnamese" if language == "vi" else "English"
    return (
        f"{prompt}\n\nWrite human-readable prose in {name}, including summaries, findings, "
        "recommended checks, limitations, and missing information. Apply this during repairs too. "
        "Keep quotations, transcription, enum values, fact keys, and identifiers verbatim."
    )
