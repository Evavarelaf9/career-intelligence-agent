"""Contrato comum dos conectores de ATS."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

import httpx

from app.models import Job

USER_AGENT = "CareerIntelligenceAgent/0.2 (uso pessoal; contato no README do projeto)"


class BoardNotFound(Exception):
    """O identificador do quadro não existe nesse ATS (404)."""


@dataclass
class Company:
    name: str
    ats: str
    board: str
    status: str = "a_confirmar"
    prioridade: int = 2


def parse_date(value: object) -> date | None:
    """Aceita ISO 8601 (com ou sem fuso) ou milissegundos desde a época."""
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000).date()
        text = str(value).replace("Z", "+00:00")
        return datetime.fromisoformat(text).date()
    except (ValueError, OSError):
        return None


def get_json(client: httpx.Client, url: str, **params: object) -> object:
    resp = client.get(url, params=params or None)
    if resp.status_code == 404:
        raise BoardNotFound(url)
    resp.raise_for_status()
    return resp.json()


class Connector:
    ats: str = ""

    def __init__(self, client: httpx.Client):
        self.client = client

    def fetch(self, company: Company) -> list[Job]:  # pragma: no cover - interface
        raise NotImplementedError
