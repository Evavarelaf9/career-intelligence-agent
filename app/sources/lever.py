"""Lever Postings API (pública, sem autenticação).

GET https://api.lever.co/v0/postings/{board}?mode=json
Campos usados: id, text, hostedUrl, categories.{location,commitment,allLocations},
country, workplaceType, descriptionPlain, lists[{text, content}], additionalPlain,
salaryRange, createdAt (não documentado; usado só se existir).
"""

from __future__ import annotations

import httpx

from app.models import Job
from app.pipeline.normalize import infer_modalidade, infer_nivel
from app.sources.base import BoardNotFound, Company, Connector, get_json, parse_date
from app.text import html_to_text

BASE = "https://api.lever.co/v0/postings"
BASE_EU = "https://api.eu.lever.co/v0/postings"  # contas hospedadas na região europeia do Lever


class LeverConnector(Connector):
    ats = "lever"

    def fetch(self, company: Company) -> list[Job]:
        try:
            data = get_json(self.client, f"{BASE}/{company.board}", mode="json")
        except BoardNotFound:
            try:
                data = get_json(self.client, f"{BASE_EU}/{company.board}", mode="json")
            except httpx.HTTPError as exc:
                raise BoardNotFound(company.board) from exc
        return [self.to_job(company, item) for item in data or []]

    @staticmethod
    def to_job(company: Company, item: dict) -> Job:
        cats = item.get("categories") or {}
        locations = cats.get("allLocations") or [cats.get("location") or ""]
        location = ", ".join(x for x in locations if x)
        if item.get("country") and item["country"] not in location:
            location = f"{location} ({item['country']})" if location else item["country"]

        parts = [item.get("descriptionPlain") or html_to_text(item.get("description"))]
        for block in item.get("lists") or []:
            parts.append(f"{block.get('text', '')}\n{html_to_text(block.get('content'))}")
        parts.append(item.get("additionalPlain") or "")
        description = "\n\n".join(p.strip() for p in parts if p and p.strip())

        salary = ""
        rng = item.get("salaryRange") or {}
        if rng.get("min") or rng.get("max"):
            salary = f"{rng.get('currency', '')} {rng.get('min', '?')}–{rng.get('max', '?')} / {rng.get('interval', '')}".strip()

        title = (item.get("text") or "").strip()
        return Job(
            source="lever",
            company=company.name,
            board=company.board,
            external_id=str(item["id"]),
            title=title,
            url=item.get("hostedUrl", ""),
            location=location,
            modalidade=infer_modalidade(location, hint=item.get("workplaceType"), description=description),
            nivel=infer_nivel(title, hint=cats.get("commitment")),
            description=description,
            published=parse_date(item.get("createdAt")),
            salary=salary,
        )
