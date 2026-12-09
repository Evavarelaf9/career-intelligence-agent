"""Deduplicação: URL canônica + impressão digital (empresa, título, cidade)."""

from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.text import fold

_TRACKING = re.compile(r"^(utm_|gh_src|gh_jid|lever-|source|ref|src|trk|fbclid|gclid)", re.I)
_NOISE = re.compile(r"[\(\[\|].*?[\)\]\|]|[^a-z0-9 ]")
_FILLERS = {"pessoa", "a", "o", "de", "da", "do", "em", "para", "vaga", "remoto", "remote",
            "hibrido", "hybrid", "presencial"}


def canonical_url(url: str) -> str:
    """Remove parâmetros de rastreio, fragmento, barra final e diferença de caixa no host."""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query) if not _TRACKING.match(k)]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(query), ""))


def _norm_title(title: str) -> str:
    t = _NOISE.sub(" ", fold(title))
    t = re.sub(r"\bestagiari[oa]\b", "estagio", t)
    words = [w for w in t.split() if w not in _FILLERS]
    return " ".join(words)


def _city(location: str) -> str:
    loc = fold(location)
    return loc.split(",")[0].split("(")[0].strip()


def fingerprint(company: str, title: str, location: str = "") -> str:
    raw = f"{fold(company)}|{_norm_title(title)}|{_city(location)}"
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def loose_fingerprint(company: str, title: str) -> str:
    """Sem a cidade: usada contra o histórico do Notion, onde o local é texto livre."""
    raw = f"{fold(company)}|{_norm_title(title)}"
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


class Seen:
    """Conjunto de vagas já conhecidas (do Notion e desta própria rodada)."""

    def __init__(self) -> None:
        self.urls: set[str] = set()
        self.keys: set[str] = set()

    def add(self, url: str, company: str, title: str) -> None:
        if url:
            self.urls.add(canonical_url(url))
        if company and title:
            self.keys.add(loose_fingerprint(company, title))

    def contains(self, url: str, company: str, title: str) -> bool:
        return canonical_url(url) in self.urls or loose_fingerprint(company, title) in self.keys
