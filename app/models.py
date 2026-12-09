"""Tipos compartilhados do pipeline."""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field


class Nivel(StrEnum):
    estagio = "estagio"
    trainee = "trainee"
    junior = "junior"
    pleno_ou_acima = "pleno_ou_acima"
    desconhecido = "desconhecido"


class Modalidade(StrEnum):
    remoto = "remoto"
    hibrido = "hibrido"
    presencial = "presencial"
    desconhecida = "desconhecida"


class Job(BaseModel):
    """Vaga normalizada, independente do ATS de origem."""

    source: str  # greenhouse | lever | ashby
    company: str
    board: str
    external_id: str
    title: str
    url: str
    location: str = ""
    modalidade: Modalidade = Modalidade.desconhecida
    nivel: Nivel = Nivel.desconhecido
    description: str = ""
    published: date | None = None
    deadline: date | None = None
    salary: str = ""

    @property
    def key(self) -> str:
        from app.pipeline.dedup import fingerprint

        return fingerprint(self.company, self.title, self.location)


class FilterDecision(BaseModel):
    keep: bool
    reasons: list[str] = Field(default_factory=list)  # motivos de descarte
    flags: list[str] = Field(default_factory=list)  # avisos que não eliminam
