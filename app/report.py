"""Resumo da rodada: Markdown (resumo do GitHub Actions) e HTML (e-mail)."""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from app.models import Job
from app.scoring.formula import Score


def safe_url(url: str) -> str:
    """Só http/https. Fecha o XSS de links `javascript:` que existia no MVP."""
    try:
        return url if urlsplit(url).scheme in ("http", "https") else ""
    except ValueError:
        return ""


@dataclass
class Selected:
    job: Job
    score: Score
    resumo: str
    flags: list[str] = field(default_factory=list)
    ajuste: int = 0  # Fase 4: ajuste de prioridade pelas decisões dela (não muda a nota)

    @property
    def prioridade(self) -> float:
        return self.score.total + self.ajuste


@dataclass
class RunReport:
    started: str
    evaluator: str
    companies_ok: int = 0
    companies_failed: list[str] = field(default_factory=list)
    boards_not_found: list[str] = field(default_factory=list)
    fetched: int = 0
    duplicates: int = 0
    discarded: dict[str, int] = field(default_factory=dict)
    evaluated: int = 0
    selected: list[Selected] = field(default_factory=list)
    below_threshold: int = 0
    near: list[Selected] = field(default_factory=list)  # avaliadas abaixo do corte, para calibrar
    written: int = 0
    closed_marked: int = 0
    errors: list[str] = field(default_factory=list)
    dry_run: bool = False
    aprendizado: list[str] = field(default_factory=list)

    def discard(self, reason: str) -> None:
        key = reason.split("(")[0].strip()
        self.discarded[key] = self.discarded.get(key, 0) + 1

    def ordered(self) -> list[Selected]:
        return sorted(self.selected, key=lambda s: s.prioridade, reverse=True)

    def markdown(self) -> str:
        lines = [
            f"## Busca de vagas — {self.started}",
            "",
            f"- Avaliador: **{self.evaluator}**{' (ensaio, nada gravado)' if self.dry_run else ''}",
            f"- Empresas consultadas: {self.companies_ok} ok, {len(self.companies_failed)} com erro, "
            f"{len(self.boards_not_found)} quadros não encontrados",
            f"- Vagas lidas: {self.fetched} · já conhecidas: {self.duplicates} · avaliadas: {self.evaluated}",
            f"- Registradas no Notion: {self.written} · abaixo da nota mínima: {self.below_threshold} · "
            f"marcadas como encerradas: {self.closed_marked}",
        ]
        if self.discarded:
            lines += ["", "**Descartes por motivo:** " + "; ".join(f"{k}: {v}" for k, v in sorted(self.discarded.items()))]
        if self.boards_not_found:
            lines += ["", "**Quadros não encontrados (corrija em config/companies.yaml):** " + ", ".join(self.boards_not_found)]
        if self.companies_failed or self.errors:
            lines += ["", "**Erros:**"] + [f"- {e}" for e in self.companies_failed + self.errors]
        if self.selected:
            lines += ["", "| Nota | Ajuste | Classe | Cargo | Empresa | Modalidade |", "| --- | --- | --- | --- | --- | --- |"]
            for s in self.ordered():
                title = s.job.title.replace("|", "/")
                link = safe_url(s.job.url)
                cell = f"[{title}]({link})" if link else title
                lines.append(f"| {s.score.total:g} | {s.ajuste:+d} | {s.score.classe} | {cell} | "
                             f"{s.job.company} | {s.job.modalidade.value} |")
        else:
            lines += ["", "Nenhuma vaga nova acima da nota mínima hoje."]
        if self.aprendizado:
            lines += ["", "**Aprendizado com suas decisões no Notion:**"] + [f"- {x}" for x in self.aprendizado]
        if self.near:
            top = sorted(self.near, key=lambda s: s.prioridade, reverse=True)[:8]
            lines += ["", "**Quase lá (abaixo do corte, só para conferência):**"]
            for s in top:
                extra = f" ({s.ajuste:+d})" if s.ajuste else ""
                lines.append(f"- {s.score.total:g}{extra} · {s.job.title} · {s.job.company} · {s.job.modalidade.value}")
        return "\n".join(lines)

    def html(self) -> str:
        esc = html.escape
        cards = []
        for s in self.ordered():
            link = safe_url(s.job.url)
            title = esc(s.job.title)
            title_html = f'<a href="{esc(link, quote=True)}">{title}</a>' if link else title
            flags = f"<br><small>Atenção: {esc('; '.join(s.flags))}</small>" if s.flags else ""
            cards.append(
                f"<li style='margin-bottom:14px'><b>{s.score.total:g}% · {esc(s.score.classe)}</b> — {title_html}"
                f"<br>{esc(s.job.company)} · {esc(s.job.location or 'local não informado')} · {esc(s.job.modalidade.value)}"
                f"<br>{esc(s.resumo)}{flags}</li>"
            )
        body = "<ul>" + "".join(cards) + "</ul>" if cards else "<p>Nenhuma vaga nova acima da nota mínima hoje.</p>"
        problems = ""
        if self.boards_not_found or self.companies_failed or self.errors:
            items = [f"Quadro não encontrado: {b}" for b in self.boards_not_found] + self.companies_failed + self.errors
            problems = "<h3>Problemas</h3><ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"
        return (
            f"<h2>Vagas novas — {esc(self.started)}</h2>"
            f"<p>{self.written} registradas no Notion · {self.evaluated} avaliadas · {self.fetched} lidas. "
            f"Avaliador: {esc(self.evaluator)}.</p>{body}{problems}"
        )
