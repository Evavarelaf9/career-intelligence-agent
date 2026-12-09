"""Deduz nível e modalidade a partir do título, do local e da descrição."""

from __future__ import annotations

from app.models import Modalidade, Nivel
from app.text import any_term, fold

ESTAGIO = ["estagio", "estagiario", "estagiaria", "intern", "internship", "estudante"]
TRAINEE = ["trainee", "jovem profissional"]
JUNIOR = ["junior", "jr", "entry level", "entry-level", "assistente", "associate"]
ACIMA = ["senior", "sr", "pleno", "especialista", "staff", "principal", "lead", "lider",
         "head", "diretor", "director", "coordenador", "gerente", "iii", "ii", "master", "expert", "mid", "mid-level",
         "arquiteto", "arquiteta", "architect"]

REMOTO = ["remoto", "remote", "home office", "anywhere", "100% remoto", "teletrabalho"]
HIBRIDO = ["hibrido", "hybrid"]
PRESENCIAL = ["presencial", "on-site", "onsite", "on site", "in-office"]


def infer_nivel(title: str, hint: str | None = None) -> Nivel:
    """`hint` vem do ATS quando existe (ex.: employmentType=Intern no Ashby)."""
    if hint and fold(hint) in {"intern", "internship", "estagio"}:
        return Nivel.estagio
    if any_term(title, ESTAGIO):
        return Nivel.estagio
    if any_term(title, TRAINEE):
        return Nivel.trainee
    if any_term(title, ACIMA):
        return Nivel.pleno_ou_acima
    if any_term(title, JUNIOR):
        return Nivel.junior
    return Nivel.desconhecido


def infer_modalidade(location: str, hint: str | None = None, description: str = "") -> Modalidade:
    """Prioriza o campo estruturado do ATS; cai para o local e, por último, a descrição."""
    if hint:
        h = fold(hint).replace("_", "-")
        if h in {"remote"}:
            return Modalidade.remoto
        if h in {"hybrid"}:
            return Modalidade.hibrido
        if h in {"on-site", "onsite"}:
            return Modalidade.presencial
    for text in (location, description[:1500]):
        if any_term(text, HIBRIDO):
            return Modalidade.hibrido
        if any_term(text, REMOTO):
            return Modalidade.remoto
        if any_term(text, PRESENCIAL):
            return Modalidade.presencial
    return Modalidade.desconhecida
