"""Gravação no banco do Notion "Assistente de Carreira — Vagas e Candidaturas".

API oficial, versão 2025-09-03 (data sources):
- POST /v1/data_sources/{id}/query   -> lê o histórico (paginado por start_cursor)
- POST /v1/pages                     -> cria uma linha com parent.data_source_id
- PATCH /v1/pages/{id}               -> muda o Status (ex.: "Vaga encerrada")
Os nomes de propriedade abaixo são os do banco criado em 08/12/2026.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import httpx

from app.models import Job, Modalidade, Nivel
from app.scoring.formula import Score
from app.scoring.schema import Avaliacao

API = "https://api.notion.com/v1"
TEXT_LIMIT = 1900  # limite do Notion é 2000 caracteres por bloco de texto

AREA_TAGS = {
    "produto_ia": ["Produto", "IA e automação"],
    "engenharia_dados": ["Engenharia de software", "Dados"],
    "ti_geral": ["Análise de sistemas"],
    "suporte": [],
    "outra": [],
}
TIPO = {Nivel.estagio: "Estágio", Nivel.trainee: "Trainee", Nivel.junior: "Júnior"}
MODALIDADE = {Modalidade.remoto: "Remoto", Modalidade.hibrido: "Híbrido", Modalidade.presencial: "Presencial"}


@dataclass
class ExistingRow:
    page_id: str
    title: str
    company: str
    url: str
    status: str
    motivo: str = ""
    modalidade: str = ""


def _plain(prop: dict | None) -> str:
    if not prop:
        return ""
    kind = prop.get("type")
    if kind in ("title", "rich_text"):
        return "".join(t.get("plain_text", "") for t in prop.get(kind) or [])
    if kind == "url":
        return prop.get("url") or ""
    if kind in ("status", "select"):
        return (prop.get(kind) or {}).get("name", "")
    return ""


def _text(value: str) -> dict:
    return {"rich_text": [{"type": "text", "text": {"content": value[:TEXT_LIMIT]}}]} if value else {"rich_text": []}


def observations(job: Job, av: Avaliacao, sc: Score, flags: list[str], evidence_based: bool,
                 ajuste: list[str] | None = None) -> str:
    atende = [r.texto for r in av.requisitos if r.veredito == "atende"]
    parcial = [r.texto for r in av.requisitos if r.veredito == "parcial"]
    falta = [r.texto for r in av.requisitos if r.veredito in ("nao_atende", "sem_informacao") and r.tipo == "obrigatorio"]
    lines = [av.resumo.strip()]
    if atende:
        lines.append("Atende: " + "; ".join(atende))
    if parcial:
        lines.append("Parcial: " + "; ".join(parcial))
    if falta:
        lines.append("Falta ou sem informação: " + "; ".join(falta))
    if flags:
        lines.append("Atenção: " + "; ".join(flags))
    partes = ", ".join(f"{k} {v:g}" for k, v in sc.partes.items())
    lines.append(f"Nota por critério: {partes}.")
    if ajuste:
        lines.append("Prioridade ajustada pelas suas decisões (a Compatibilidade não muda): " + "; ".join(ajuste) + ".")
    if not evidence_based:
        lines.append("AGUARDA AVALIAÇÃO DO CLAUDE: nota heurística, requisitos ainda não analisados.")
    lines.append("Registrada pelo worker automático.")
    return "\n".join(lines)


def page_properties(job: Job, av: Avaliacao, sc: Score, flags: list[str], evidence_based: bool, today: date,
                    ajuste: list[str] | None = None) -> dict:
    props: dict = {
        "Cargo": {"title": [{"type": "text", "text": {"content": job.title[:TEXT_LIMIT]}}]},
        "Empresa": _text(job.company),
        "Link": {"url": job.url or None},
        "Compatibilidade": {"number": sc.total},
        "Classificação": {"select": {"name": sc.classe}},
        "Status": {"status": {"name": "Nova"}},
        "Localização": _text(job.location),
        "Faixa salarial": _text(job.salary or "Não divulgada"),
        "Plataforma": {"select": {"name": "Site da empresa"}},
        "Apresentada em": {"date": {"start": today.isoformat()}},
        "Observações e próximos passos": _text(observations(job, av, sc, flags, evidence_based, ajuste)),
        "Tipo de contratação": {"select": {"name": TIPO.get(job.nivel, "Outro")}},
    }
    if job.modalidade in MODALIDADE:
        props["Modalidade"] = {"select": {"name": MODALIDADE[job.modalidade]}}
    tags = AREA_TAGS.get(av.area, [])
    if tags:
        props["Área"] = {"multi_select": [{"name": t} for t in tags]}
    if job.published:
        props["Publicada em"] = {"date": {"start": job.published.isoformat()}}
    return props


class NotionStore:
    def __init__(self, token: str, data_source_id: str, version: str, timeout: float = 30.0,
                 client: httpx.Client | None = None):
        self.data_source_id = data_source_id
        self.client = client or httpx.Client(timeout=timeout)
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Notion-Version": version,
            "Content-Type": "application/json",
        }

    def _req(self, method: str, path: str, json: dict | None = None) -> dict:
        resp = self.client.request(method, f"{API}{path}", headers=self.headers, json=json)
        if resp.status_code >= 400:
            raise RuntimeError(f"Notion {method} {path} -> {resp.status_code}: {resp.text[:300]}")
        return resp.json()

    def existing(self) -> list[ExistingRow]:
        rows: list[ExistingRow] = []
        cursor: str | None = None
        while True:
            body: dict = {"page_size": 100}
            if cursor:
                body["start_cursor"] = cursor
            data = self._req("POST", f"/data_sources/{self.data_source_id}/query", body)
            for page in data.get("results", []):
                p = page.get("properties", {})
                rows.append(ExistingRow(
                    page_id=page["id"], title=_plain(p.get("Cargo")), company=_plain(p.get("Empresa")),
                    url=_plain(p.get("Link")), status=_plain(p.get("Status")),
                    motivo=_plain(p.get("Motivo da recusa")), modalidade=_plain(p.get("Modalidade")),
                ))
            if not data.get("has_more"):
                return rows
            cursor = data.get("next_cursor")

    def create(self, properties: dict) -> str:
        body = {"parent": {"type": "data_source_id", "data_source_id": self.data_source_id}, "properties": properties}
        return self._req("POST", "/pages", body)["id"]

    def get_row(self, page_id: str) -> ExistingRow:
        page = self._req("GET", f"/pages/{page_id}")
        p = page.get("properties", {})
        return ExistingRow(page_id=page["id"], title=_plain(p.get("Cargo")), company=_plain(p.get("Empresa")),
                           url=_plain(p.get("Link")), status=_plain(p.get("Status")))

    def mark_resume_ready(self, page_id: str, resume_name: str) -> None:
        self._req("PATCH", f"/pages/{page_id}", {"properties": {
            "Status": {"status": {"name": "Currículo em revisão"}},
            "Currículo utilizado": _text(resume_name),
        }})

    def set_status(self, page_id: str, status: str) -> None:
        self._req("PATCH", f"/pages/{page_id}", {"properties": {"Status": {"status": {"name": status}}}})
