"""Registro dos conectores disponíveis."""

from __future__ import annotations

import httpx

from app.config import load_yaml
from app.sources.ashby import AshbyConnector
from app.sources.base import USER_AGENT, BoardNotFound, Company, Connector
from app.sources.greenhouse import GreenhouseConnector
from app.sources.lever import LeverConnector

CONNECTORS: dict[str, type[Connector]] = {
    "greenhouse": GreenhouseConnector,
    "lever": LeverConnector,
    "ashby": AshbyConnector,
}

__all__ = ["CONNECTORS", "BoardNotFound", "Company", "load_companies", "make_client"]


def load_companies() -> list[Company]:
    data = load_yaml("companies.yaml")
    out = []
    for row in data.get("companies", []):
        if row.get("ats") not in CONNECTORS or row.get("ativo") is False:
            continue
        out.append(Company(
            name=row["name"], ats=row["ats"], board=row["board"],
            status=row.get("status", "a_confirmar"), prioridade=int(row.get("prioridade", 2)),
        ))
    return out


def make_client(timeout: float) -> httpx.Client:
    return httpx.Client(timeout=timeout, follow_redirects=True,
                        headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
