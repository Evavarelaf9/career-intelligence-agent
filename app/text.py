"""Utilidades de texto: HTML para texto, normalização sem acentos, busca por palavra inteira."""

from __future__ import annotations

import html
import re
import unicodedata

_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"</?(p|div|br|li|ul|ol|h[1-6]|tr)[^>]*>", re.I)
_SPACES = re.compile(r"[ \t\r\f\v]+")
_LINES = re.compile(r"\n{3,}")


def html_to_text(raw: str | None) -> str:
    """Converte HTML (inclusive HTML escapado, como o do Greenhouse) em texto simples."""
    if not raw:
        return ""
    text = html.unescape(raw)
    if "&lt;" in text or "&gt;" in text:  # escapado duas vezes
        text = html.unescape(text)
    text = _BLOCK.sub("\n", text)
    text = _TAG.sub("", text)
    text = html.unescape(text)
    text = _SPACES.sub(" ", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    return _LINES.sub("\n\n", text).strip()


def fold(text: str | None) -> str:
    """Minúsculas, sem acentos, espaços simples."""
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    no_marks = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", no_marks.lower()).strip()


def has_term(text: str, term: str) -> bool:
    """Procura `term` como palavra(s) inteira(s) em `text`, ignorando acentos e caixa."""
    pattern = r"(?<![a-z0-9])" + re.escape(fold(term)) + r"(?![a-z0-9])"
    return re.search(pattern, fold(text)) is not None


def any_term(text: str, terms: list[str]) -> str | None:
    for term in terms:
        if has_term(text, term):
            return term
    return None
