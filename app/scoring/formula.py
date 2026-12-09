"""Nota final (Camada 3): fórmula fixa e transparente sobre a avaliação."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.models import Job, Modalidade, Nivel
from app.scoring.schema import Avaliacao
from app.text import any_term


@dataclass
class Score:
    total: float
    classe: str
    partes: dict[str, float] = field(default_factory=dict)  # pontos por critério


def _media(avaliacao: Avaliacao, tipo: str, valores: dict[str, float], vazio: float) -> float:
    reqs = [r for r in avaliacao.requisitos if r.tipo == tipo]
    if not reqs:
        return vazio
    return sum(valores[r.veredito] for r in reqs) / len(reqs)


def _nivel(job: Job, av: Avaliacao, regras: dict[str, float]) -> float:
    if job.nivel == Nivel.pleno_ou_acima:
        return 0.0
    base = {
        Nivel.estagio: regras["estagio"],
        Nivel.trainee: regras["trainee"],
        Nivel.junior: regras["junior"],
    }.get(job.nivel, regras["desconhecido"])
    if (av.anos_de_experiencia_exigidos or 0) >= 2:
        base = min(base, regras["junior_com_experiencia"])
    return base


def _modalidade(job: Job, regras: dict[str, float], cidades: list[str]) -> float:
    local = any_term(job.location, cidades) is not None
    if job.modalidade == Modalidade.remoto:
        return regras["remoto"]
    if job.modalidade == Modalidade.hibrido and local:
        return regras["hibrido_local"]
    if job.modalidade == Modalidade.presencial and local:
        return regras["presencial_local"]
    if job.modalidade == Modalidade.desconhecida:
        return regras["desconhecida"]
    return 0.0


def _aprendizado(av: Avaliacao) -> float:
    n = len(av.sinais_de_aprendizado)
    return 1.0 if n >= 2 else 0.6 if n == 1 else 0.3


def _recencia(job: Job, today: date) -> float:
    if job.deadline and job.deadline >= today:
        return 1.0
    if not job.published:
        return 0.5
    age = (today - job.published).days
    return 1.0 if age <= 7 else 0.6 if age <= 21 else 0.3


def classify(total: float, classes: dict[str, int]) -> str:
    if total >= classes["excelente"]:
        return "Excelente"
    if total >= classes["boa"]:
        return "Boa"
    if total >= classes["moderada"]:
        return "Moderada"
    return "Não priorizar"


def score(job: Job, av: Avaliacao, rules: dict[str, Any], today: date) -> Score:
    w = rules["pesos"]
    v = rules["vereditos"]
    fatores = {
        "obrigatorios": _media(av, "obrigatorio", v, vazio=0.5),
        "alinhamento": rules["alinhamento"][av.area],
        "nivel": _nivel(job, av, rules["nivel"]),
        "modalidade": _modalidade(job, rules["modalidade"], rules["filtros"]["cidades_aceitas"]),
        "aprendizado": _aprendizado(av),
        "diferenciais": _media(av, "diferencial", v, vazio=0.5),
        "recencia": _recencia(job, today),
    }
    partes = {k: round(fatores[k] * w[k], 1) for k in w}
    total = round(sum(partes.values()), 1)
    return Score(total=total, classe=classify(total, rules["classes"]), partes=partes)
