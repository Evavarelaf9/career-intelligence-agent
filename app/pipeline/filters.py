"""Filtros eliminatórios (Camada 1). Rodam antes da IA e registram o motivo de cada descarte."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.models import FilterDecision, Job, Modalidade, Nivel
from app.text import any_term, fold

_MESES = {"jan": 1, "fev": 2, "feb": 2, "mar": 3, "abr": 4, "apr": 4, "mai": 5, "may": 5,
          "jun": 6, "jul": 7, "ago": 8, "aug": 8, "set": 9, "sep": 9, "out": 10, "oct": 10,
          "nov": 11, "dez": 12, "dec": 12}

# "3 anos de experiência", "2+ anos", "mínimo de 2 anos", "3 years of experience"
_ANOS = re.compile(
    r"(?:minimo de |pelo menos |at least )?(\d{1,2})\s*\+?\s*(?:anos?|years?)\s+(?:de\s+|of\s+)?"
    r"(?:experiencia|experience|atuacao|vivencia)"
)

# Marcações de senioridade que alguns ATS põem na descrição: "#MidSenior" (CI&T), "#LI-Senior", "#Pleno".
_TAG_SENIOR = re.compile(r"#\s*(?:li-)?(?:mid-?senior|senior|pleno|especialista|director|executive)\b")


def seniority_tag(text: str) -> str | None:
    m = _TAG_SENIOR.search(fold(text))
    return m.group(0).replace(" ", "") if m else None


# "formatura entre jul/2027 e dez/2028", "conclusão prevista de 06/2027 a 12/2028",
# "formação entre o 1º semestre de 2028 e o 1º semestre de 2029"
_SEM = r"(?:(\d)\s*o?\s*semestre\s+de\s+)?"
_MES = r"(?:(\d{1,2}|[a-z]{3})[a-z]*\s*(?:/|de|-)?\s*)?"
_JANELA = re.compile(
    r"(?:formatura|formacao|conclusao|graduacao|graduation|formar)[^.\n]{0,60}?"
    r"(?:entre|de|from|between)\s+(?:o\s+)?" + _SEM + _MES + r"(20\d\d)\s*"
    r"(?:e|a|ate|and|to|-)\s+(?:o\s+)?" + _SEM + _MES + r"(20\d\d)"
)


def _mes(token: str | None, semestre: str | None, fim: bool) -> int:
    if semestre:
        return (6 if semestre == "1" else 12) if fim else (1 if semestre == "1" else 7)
    if not token:
        return 12 if fim else 1
    if token.isdigit():
        return max(1, min(12, int(token)))
    return _MESES.get(token[:3], 12 if fim else 1)


def graduation_window(text: str) -> tuple[date, date] | None:
    m = _JANELA.search(fold(text))
    if not m:
        return None
    s1, m1, y1, s2, m2, y2 = m.groups()
    start = date(int(y1), _mes(m1, s1, fim=False), 1)
    end = date(int(y2), _mes(m2, s2, fim=True), 1)
    return (start, end) if start <= end else None


_EMPRESA = re.compile(r"(empresa|companhia|mercado|historia|trajetoria|fundad|tradicao|atuando|presente|lider|company)")


def years_required(text: str) -> int | None:
    """Anos de experiência pedidos à pessoa candidata.

    Ignora números acima de 15 e frases sobre a empresa ("mais de 30 anos de experiência no mercado").
    """
    folded = fold(text)
    found = []
    for m in _ANOS.finditer(folded):
        n = int(m.group(1))
        context = folded[max(0, m.start() - 60): m.end() + 40]
        if n <= 15 and not _EMPRESA.search(context):
            found.append(n)
    return min(found) if found else None


def _parse_ym(value: str) -> date | None:
    try:
        y, m = value.split("-")[:2]
        return date(int(y), int(m), 1)
    except (ValueError, AttributeError):
        return None


def evaluate(job: Job, rules: dict[str, Any], profile: dict[str, Any], today: date) -> FilterDecision:
    reasons: list[str] = []
    flags: list[str] = []
    f = rules["filtros"]

    # Área: o título precisa tocar em pelo menos um tema de interesse.
    if not any_term(job.title, f["termos_de_area"]):
        reasons.append("área fora do foco (título sem termo de interesse)")

    # Nível
    excluded = any_term(job.title, f["niveis_excluidos"])
    if job.nivel == Nivel.pleno_ou_acima or excluded:
        reasons.append(f"nível acima do alvo ({excluded or job.nivel.value})")
    elif job.nivel not in (Nivel.estagio, Nivel.trainee) and (tag := seniority_tag(job.description)):
        reasons.append(f"nível acima do alvo (marcação {tag} na descrição)")
    anos = years_required(job.description)
    if anos is not None and anos > f["anos_experiencia_maximo"]:
        reasons.append(f"exige {anos} anos de experiência")
    elif anos:
        flags.append(f"pede {anos} ano(s) de experiência")

    # Local e modalidade
    loc = fold(job.location)
    local_ok = any_term(job.location, f["cidades_aceitas"]) is not None
    if job.modalidade == Modalidade.remoto:
        paises = f.get("paises_remoto") or []
        generic = any_term(job.location, ["remote", "remoto", "anywhere", "worldwide"])
        outside = loc and paises and not any_term(job.location, paises) and not generic
        if outside and "brasil" not in fold(job.description) and "brazil" not in fold(job.description):
            reasons.append(f"remoto restrito a outro país ({job.location})")
    elif job.modalidade in (Modalidade.hibrido, Modalidade.presencial):
        if not local_ok:
            reasons.append(f"{job.modalidade.value} fora da região ({job.location or 'local não informado'})")
    else:
        flags.append("modalidade não informada")

    # Idade
    ref = job.published
    if ref and (today - ref).days > f["idade_maxima_dias"] and not (job.deadline and job.deadline >= today):
        reasons.append(f"publicada há {(today - ref).days} dias")
    if job.deadline and job.deadline < today:
        reasons.append(f"prazo encerrado em {job.deadline.isoformat()}")

    # Janela de formatura
    window = graduation_window(job.description)
    grad = _parse_ym(str((profile.get("formacao") or {}).get("previsao_formatura") or ""))
    if window:
        if grad is None:
            flags.append(f"exige formatura entre {window[0]:%m/%Y} e {window[1]:%m/%Y}; previsão não informada")
        elif not (window[0] <= grad <= window[1]):
            reasons.append(f"formatura fora da janela {window[0]:%m/%Y}–{window[1]:%m/%Y}")

    return FilterDecision(keep=not reasons, reasons=reasons, flags=flags)
