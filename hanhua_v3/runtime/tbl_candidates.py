# -*- coding: utf-8 -*-
"""Shared TBL candidate-text detection helpers.

These functions were duplicated verbatim across ``install_hanhua.py`` and
``scan.py``.  They judge whether a printable byte run found inside
``tbl0.pak`` / ``tbl1.pak`` looks like human-readable text worth translating.

``scan.py`` extends :func:`tbl_accepted_candidate_text` with an extra
``tbl_item_description_candidate_text`` rule; it imports the building blocks
from here and defines its own wrapper.
"""

from __future__ import annotations

import re


__all__ = [
    "TBL_ATTRIBUTE_WORDS",
    "TBL_COMPOUND_WORD_RE",
    "TBL_FORCE_KEYWORDS",
    "TBL_SMALL_WORDS",
    "TBL_TEXT_RE",
    "TBL_UTF16_EXTRA_CHARS",
    "is_tbl_utf16_candidate_char",
    "iter_utf16le_printable_runs",
    "normalize_tbl_candidate_text",
    "tbl_accepted_candidate_text",
    "tbl_candidate_text",
    "tbl_candidate_word",
    "tbl_forced_candidate_text",
    "tbl_property_candidate_text",
    "tbl_shadow_sentence_candidate_text",
]

TBL_SMALL_WORDS = frozenset({"a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "with"})
TBL_TEXT_RE = re.compile(r"[\[(A-Za-z0-9][A-Za-z0-9' \[\]()%°.,:/+&!?-]{3,}[A-Za-z0-9)\]%°.!?]")
TBL_COMPOUND_WORD_RE = re.compile(r"(?:[A-Z][a-z]{2,}){2,}")
TBL_ATTRIBUTE_WORDS = frozenset({"Elegant", "Funny", "Honest", "Strange", "Wild"})
TBL_UTF16_EXTRA_CHARS = frozenset("°[]")
TBL_FORCE_KEYWORDS = (
    "Recipe",
    "Black Dragon",
    "(Martial)",
    "(Spiritualist)",
    "(Warrior)",
    "(Dragon)",
    "(Might)",
    "(Wonder)",
    "(Namek Warrior)",
    "(Dragon Clan)",
    "(Might Majin)",
    "(Wonder Majin)",
    "Martial Artist",
    "Spiritualist",
    "Warrior",
    "Dragon Clan",
    "Might Majin",
    "Wonder Majin",
    "Namek Warrior",
)


def tbl_candidate_word(word: str) -> bool:
    letters = word.replace("'", "")
    if not letters.isalpha():
        return False
    if len(letters) > 2 and not any(ch in "aeiouyAEIOUY" for ch in letters):
        return False
    if letters.lower() in TBL_SMALL_WORDS:
        return True
    if letters.isupper():
        return len(letters) <= 4
    return letters[0].isupper() and letters[1:].islower()


def tbl_candidate_text(text: str) -> bool:
    text = text.strip()
    if not text:
        return False
    if not TBL_TEXT_RE.fullmatch(text):
        return False

    has_parenthetical_variant = re.search(r"\([A-Za-z0-9' .+-]+\)", text) is not None
    validation_text = re.sub(r"\([A-Za-z0-9' .+-]+\)", " ", text)
    validation_text = re.sub(r"\[[A-Za-z0-9' .+%-]+\]", " ", validation_text)
    validation_text = re.sub(r"%[0-9]*[A-Za-z]", " ", validation_text)
    validation_text = validation_text.replace("%%", " ")
    validation_text = re.sub(r"[0-9°.,:/+&!?%-]+", " ", validation_text)
    words = [part for part in validation_text.split() if part]
    if not words:
        return False
    if len(words) >= 2:
        return all(tbl_candidate_word(word) for word in words)

    if has_parenthetical_variant and len(words[0]) >= 3:
        return tbl_candidate_word(words[0])

    return len(words[0]) >= 6 and (tbl_candidate_word(words[0]) or TBL_COMPOUND_WORD_RE.fullmatch(words[0]) is not None)


def tbl_property_candidate_text(text: str) -> bool:
    text = text.strip()
    if not text:
        return False
    if text in TBL_ATTRIBUTE_WORDS:
        return True
    if not (text[0].isalpha() or text[0] == ","):
        return False
    lower = text.lower()
    return "element" in lower and ("attack" in lower or "defense" in lower)


def tbl_forced_candidate_text(text: str) -> bool:
    text = text.strip()
    if not text or len(text) > 96 or "\n" in text or "\r" in text:
        return False
    if text.startswith("((") or text[0].islower():
        return False
    if not (text[0].isalnum() or text[0] in "([]"):
        return False
    if re.match(r"^[a-z][0-9]", text):
        return False
    lower = text.lower()
    if "[metatag" in lower:
        return False
    if "50x" in lower or "divine" in lower or "hakai" in lower:
        return True
    return any(keyword in text for keyword in TBL_FORCE_KEYWORDS)


def tbl_shadow_sentence_candidate_text(text: str) -> bool:
    text = text.strip()
    if not text or len(text) > 160 or "\n" in text or "\r" in text:
        return False
    if not TBL_TEXT_RE.fullmatch(text):
        return False
    if not text[0].isupper() or text.startswith("(("):
        return False
    if not text.endswith((".", "!", "?")):
        return False
    lower = text.lower()
    if "[metatag" in lower:
        return False
    if "shadow sovereign" not in lower and "shadowsovereign" not in lower:
        return False
    words = re.findall(r"[A-Za-z]+", text)
    if len(words) < 6:
        return False
    for word in words:
        letters = word.replace("'", "")
        if len(letters) > 24:
            return False
        if len(letters) > 2 and not any(ch in "aeiouyAEIOUY" for ch in letters):
            return False
    return True


def tbl_accepted_candidate_text(text: str) -> bool:
    """Base acceptance rule used by install_hanhua.

    scan.py defines an extended version that also accepts
    ``tbl_item_description_candidate_text``.
    """
    return (
        tbl_candidate_text(text)
        or tbl_property_candidate_text(text)
        or tbl_forced_candidate_text(text)
        or tbl_shadow_sentence_candidate_text(text)
    )


def normalize_tbl_candidate_text(text: str, strip_length_prefix: bool = False) -> tuple[str, int]:
    text = text.strip("\x00")
    leading_trimmed = text.lstrip()
    leading_shift = len(text) - len(leading_trimmed)
    text = leading_trimmed.rstrip()
    if not text:
        return "", 0
    if strip_length_prefix and len(text) > 1:
        prefix_len = ord(text[0])
        if prefix_len == len(text) - 1:
            candidate = text[1:]
            candidate_trimmed = candidate.lstrip()
            extra_shift = len(candidate) - len(candidate_trimmed)
            stripped = candidate_trimmed.rstrip()
            if tbl_accepted_candidate_text(stripped):
                return stripped, leading_shift + 1 + extra_shift
    if tbl_accepted_candidate_text(text):
        return text, leading_shift
    for char_shift in range(1, min(4, len(text))):
        candidate = text[char_shift:]
        candidate_trimmed = candidate.lstrip()
        extra_shift = len(candidate) - len(candidate_trimmed)
        stripped = candidate_trimmed.rstrip()
        if tbl_accepted_candidate_text(stripped):
            return stripped, leading_shift + char_shift + extra_shift
    return text, leading_shift


def is_tbl_utf16_candidate_char(ch: str) -> bool:
    code = ord(ch)
    return 0x20 <= code <= 0x7E or ch in TBL_UTF16_EXTRA_CHARS


def iter_utf16le_printable_runs(data: bytes, min_chars: int = 4):
    for alignment in (0, 1):
        run_start: int | None = None
        run_chars: list[str] = []
        pos = alignment
        while pos + 1 < len(data):
            ch = chr(data[pos] | (data[pos + 1] << 8))
            if is_tbl_utf16_candidate_char(ch):
                if run_start is None:
                    run_start = pos
                run_chars.append(ch)
            else:
                if run_start is not None and len(run_chars) >= min_chars:
                    yield run_start, "".join(run_chars)
                run_start = None
                run_chars = []
            pos += 2
        if run_start is not None and len(run_chars) >= min_chars:
            yield run_start, "".join(run_chars)
