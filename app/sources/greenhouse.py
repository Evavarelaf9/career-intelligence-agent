"""Greenhouse Job Board API (pública, sem autenticação).

GET https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true
Campos usados: id, title, absolute_url, location.name, updated_at, first_published,
content (HTML escapado), offices[].location.
"""

from __future__ import annotations

import httpx

from app.models import Job
from app.pipeline.normalize import infer_modalidade, infer_nivel
from app.sources.base import BoardNotFound, Company, Connector, get_json, parse_date
from app.text import html_to_text

BASE = "https://boards-api.greenhouse.io/v1/boards"
BASE_EU = "https://boards-api.eu.greenhouse.io/v1/boards"  # quadros hospedados na região europeia


class GreenhouseConnector(Connector):
    ats = "greenhouse"

    def fetch(self, company: Company) -> list[Job]:
        try:
            data = get_json(self.client, f"{BASE}/{company.board}/jobs", content="true")
        except BoardNotFound:
            try:
                data = get_json(self.client, f"{BASE_EU}/{company.board}/jobs", content="true")
            except httpx.HTTPError as exc:
                raise BoardNotFound(company.board) from exc
        return [self.to_job(company, item) for item in data.get("jobs", [])]

    @staticmethod
    def to_job(company: Company, item: dict) -> Job:
        location = (item.get("location") or {}).get("name") or ""
        offices = ", ".join(
            o.get("location") or o.get("name") or "" for o in item.get("offices") or []
        )
        if offices and offices not in location:
            location = f"{location} ({offices})" if location else offices
        description = html_to_text(item.get("content"))
        title = item.get("title", "").strip()
        return Job(
            source="greenhouse",
            company=company.name,
            board=company.board,
            external_id=str(item["id"]),
            title=title,
            url=item.get("absolute_url", ""),
            location=location,
            modalidade=infer_modalidade(location, description=description),
            nivel=infer_nivel(title),
            description=description,
            published=parse_date(item.get("first_published") or item.get("updated_at")),
            deadline=parse_date(item.get("application_deadline")),
        )
