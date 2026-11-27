"""Парсинг слов вида бр[а]ла."""

from __future__ import annotations

import re
from dataclasses import dataclass

VOWELS = set("аеиоуыэюяёАЕИОУЫЭЮЯЁ")
LINE_RE = re.compile(r"^([^\[\]]*)\[(.)\]([^\[\]]*)$", re.UNICODE)


@dataclass(frozen=True)
class ParsedWord:
    text: str
    stress_index: int
    raw: str


class ParseError(ValueError):
    pass


def parse_raw(raw: str) -> ParsedWord:
    trimmed = raw.strip()
    if not trimmed:
        raise ParseError("Пустая строка")
    if trimmed.startswith("#"):
        raise ParseError("Это комментарий")

    match = LINE_RE.fullmatch(trimmed)
    if not match:
        raise ParseError("Нужен формат бр[а]ла — ровно одна ударная гласная в скобках")

    before, stressed, after = match.groups()
    if stressed not in VOWELS:
        raise ParseError(f"В скобках должна быть гласная, а не «{stressed}»")

    text = before + stressed + after
    if not text:
        raise ParseError("Слово пустое")

    return ParsedWord(text=text.lower(), stress_index=len(before), raw=trimmed)


def is_vowel(ch: str) -> bool:
    return ch in VOWELS
