"""Literal evidence provenance shared by extraction and historical exact tracing."""

import re


def literal_reference_present(reference: str, text: str | None) -> bool:
    """Require exact casing and a complete token; never turn XA-017Y into A-017."""
    return bool(
        reference and text and re.search(r"(?<![\w-])" + re.escape(reference) + r"(?![\w-])", text)
    )
