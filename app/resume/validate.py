"""Validador anti-invenção do currículo adaptado.

Cada texto gerado precisa citar fatos válidos do perfil. Além disso, todo número e
toda tecnologia que aparecem no texto precisam aparecer nos fatos citados ou nas
linhas do currículo-base que citam esses fatos. O que não passa é removido e
listado no relatório, e a seção volta para o texto do currículo-base.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.resume.schema import Competencia, CurriculoAdaptado, Entrada, Linha, Resposta
from app.text import has_term

NON_EVIDENCE = {"interesse", "evento", "em_andamento"}

# Tecnologias e ferramentas que costumam aparecer em vagas. Se uma delas surgir num
# texto sem estar nos fatos citados, o texto é recusado.
TECH_TERMS = [
    "python", "java", "javascript", "typescript", "node.js", "nodejs", "react", "angular", "vue", "next.js",
    "c#", ".net", "c++", "golang", "rust", "kotlin", "swift", "php", "ruby", "scala",
    "sql", "mysql", "postgresql", "postgres", "mongodb", "redis", "oracle", "sql server", "supabase", "firebase",
    "prisma", "jwt", "graphql", "docker", "kubernetes", "terraform", "linux",
    "aws", "azure", "gcp", "google cloud", "vercel", "github actions", "jenkins", "git", "jira", "confluence",
    "figma", "miro", "notion", "power bi", "tableau", "excel", "looker", "metabase",
    "n8n", "zapier", "power automate", "copilot studio", "langchain", "rag", "llm", "openai", "claude",
    "lovable", "hugging face", "tensorflow", "pytorch", "scikit-learn", "pandas", "spark", "airflow", "dbt",
    "scrum", "kanban", "okr", "okrs", "pmp", "itil", "cobit", "vitest", "jest", "cypress", "selenium",
    "pwa", "ux", "ui", "uml", "bpmn",
]
_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def _numbers(text: str) -> set[str]:
    return {n.replace(",", ".") for n in _NUM.findall(text)}


@dataclass
class Report:
    removidos: list[str] = field(default_factory=list)
    restaurados: list[str] = field(default_factory=list)

    def note(self, where: str, texto: str, motivo: str) -> None:
        self.removidos.append(f"{where}: \"{texto[:90]}\" ({motivo})")


class Validator:
    def __init__(self, profile: dict[str, Any], base: dict[str, Any]):
        self.facts = {str(f["id"]): f for f in profile.get("fatos") or []}
        self.base = base
        self.base_lines = list(_iter_base_lines(base))

    def _allowed_text(self, ids: list[str]) -> str:
        parts = [self.facts[i].get("texto", "") for i in ids if i in self.facts]
        parts += [b.texto for b in self.base_lines if set(b.fatos) & set(ids)]
        return " ".join(parts)

    def check(self, line: Linha, allow_in_progress: bool = False) -> str | None:
        """Devolve o motivo da recusa, ou None se a linha passa."""
        if not line.texto.strip():
            return "texto vazio"
        ids = [i for i in line.fatos if i in self.facts]
        blocked = NON_EVIDENCE - ({"em_andamento"} if allow_in_progress else set())
        ids = [i for i in ids if self.facts[i].get("tipo") not in blocked]
        if not ids:
            return "sem fato válido citado"
        allowed = self._allowed_text(ids)
        extra = _numbers(line.texto) - _numbers(allowed)
        if extra:
            return f"número sem fato: {', '.join(sorted(extra))}"
        for term in TECH_TERMS:
            if has_term(line.texto, term) and not has_term(allowed, term):
                return f"tecnologia sem fato: {term}"
        return None


def _iter_base_lines(base: dict[str, Any]):
    yield Linha(**base["titulo"])
    yield Linha(**base["resumo"])
    for group in ("experiencia", "projetos"):
        for entry in base.get(group, []):
            for item in entry["itens"]:
                yield Linha(**item)
    for c in base.get("certificacoes", []):
        yield Linha(texto=c["texto"], fatos=c["fatos"])
    for c in base.get("competencias", []):
        yield Linha(texto=c["texto"], fatos=c["fatos"])
    if base.get("em_andamento"):
        yield Linha(**base["em_andamento"])


def base_as_tailored(base: dict[str, Any], idioma: str = "pt") -> CurriculoAdaptado:
    """O currículo-base no formato da versão adaptada (usado sem IA e como reserva)."""
    return CurriculoAdaptado(
        idioma=idioma,  # type: ignore[arg-type]
        titulo=Linha(**base["titulo"]),
        resumo=Linha(**base["resumo"]),
        experiencia=[Entrada(id=e["id"], itens=[Linha(**i) for i in e["itens"]]) for e in base["experiencia"]],
        projetos=[Entrada(id=e["id"], itens=[Linha(**i) for i in e["itens"]]) for e in base["projetos"]],
        certificacoes=[Linha(texto=c["texto"], fatos=c["fatos"]) for c in base["certificacoes"] if c.get("padrao", True)],
        competencias=[Competencia(rotulo=c["rotulo"], texto=c["texto"], fatos=c["fatos"])
                      for c in base["competencias"] if c.get("padrao", True)],
    )


def validate(cv: CurriculoAdaptado, profile: dict[str, Any], base: dict[str, Any]) -> tuple[CurriculoAdaptado, Report]:
    v = Validator(profile, base)
    fallback = base_as_tailored(base, cv.idioma)
    rep = Report()

    def line_or_base(where: str, line: Linha, base_line: Linha) -> Linha:
        reason = v.check(line)
        if reason:
            rep.note(where, line.texto, reason)
            rep.restaurados.append(where)
            return base_line
        return line

    titulo = line_or_base("título", cv.titulo, fallback.titulo)
    resumo = line_or_base("resumo", cv.resumo, fallback.resumo)

    def entries(group: str, got: list[Entrada], base_entries: list[Entrada]) -> list[Entrada]:
        by_id = {e.id: e for e in base_entries}
        out: list[Entrada] = []
        for entry in got:
            if entry.id not in by_id:
                rep.note(group, entry.id, "id que não existe no currículo-base")
                continue
            items = []
            for item in entry.itens:
                reason = v.check(item)
                if reason:
                    rep.note(f"{group}/{entry.id}", item.texto, reason)
                else:
                    items.append(item)
            if not items:
                rep.restaurados.append(f"{group}/{entry.id}")
                items = by_id[entry.id].itens
            out.append(Entrada(id=entry.id, itens=items))
        seen = {e.id for e in out}
        out += [e for e in base_entries if e.id not in seen]  # nada some do currículo
        return out

    experiencia = entries("experiência", cv.experiencia, fallback.experiencia)
    projetos = entries("projetos", cv.projetos, fallback.projetos)

    certs = []
    for c in cv.certificacoes:
        reason = v.check(c)
        if reason:
            rep.note("certificações", c.texto, reason)
        else:
            certs.append(c)
    if not certs:
        certs = fallback.certificacoes
        rep.restaurados.append("certificações")
    if not any("SFC" in c.texto for c in certs):  # a certificação principal nunca sai
        certs = [fallback.certificacoes[0], *certs]

    comps = []
    for c in cv.competencias:
        reason = v.check(Linha(texto=c.texto, fatos=c.fatos))
        if reason:
            rep.note(f"competências/{c.rotulo}", c.texto, reason)
        else:
            comps.append(c)
    if not comps:
        comps = fallback.competencias
        rep.restaurados.append("competências")

    carta = []
    for p in cv.carta:
        reason = v.check(p)
        if reason:
            rep.note("carta", p.texto, reason)
        else:
            carta.append(p)

    respostas = []
    for r in cv.respostas:
        reason = v.check(Linha(texto=r.resposta, fatos=r.fatos))
        if reason:
            rep.note(f"resposta \"{r.pergunta[:40]}\"", r.resposta, reason)
        else:
            respostas.append(Resposta(pergunta=r.pergunta, resposta=r.resposta, fatos=r.fatos))

    clean = cv.model_copy(update={
        "titulo": titulo, "resumo": resumo, "experiencia": experiencia, "projetos": projetos,
        "certificacoes": certs[:6], "competencias": comps, "carta": carta, "respostas": respostas,
    })
    return clean, rep
