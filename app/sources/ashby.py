"""Ashby Public Job Posting API (pública, sem autenticação).

GET https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true
Campos usados: jobs[].{id, title, location, secondaryLocations, workplaceType,
employmentType, descriptionPlain, publishedAt, jobUrl, isListed,
address.postalAddress, compensation.compensationTierSummary}.
"""

from __future__ import annotations

from app.models import Job
from app.pipeline.normalize import infer_modalidade, infer_nivel
from app.sources.base import Company, Connector, get_json, parse_date
from app.text import html_to_text

BASE = "https://api.ashbyhq.com/posting-api/job-board"


class AshbyConnector(Connector):
    ats = "ashby"

    def fetch(self, company: Company) -> list[Job]:
        data = get_json(self.client, f"{BASE}/{company.board}", includeCompensation="true")
        jobs = data.get("jobs", []) if isinstance(data, dict) else []
        return [self.to_job(company, item) for item in jobs if item.get("isListed", True)]

    @staticmethod
    def to_job(company: Company, item: dict) -> Job:
        places = [item.get("location") or ""]
        places += [s.get("location", "") for s in item.get("secondaryLocations") or []]
        addr = ((item.get("address") or {}).get("postalAddress") or {})
        country = addr.get("addressCountry")
        location = ", ".join(p for p in places if p)
        if country and country not in location:
            location = f"{location} ({country})" if location else country

        description = item.get("descriptionPlain") or html_to_text(item.get("descriptionHtml"))
        title = (item.get("title") or "").strip()
        comp = (item.get("compensation") or {}).get("compensationTierSummary") or ""
        return Job(
            source="ashby",
            company=company.name,
            board=company.board,
            external_id=str(item.get("id") or item.get("jobUrl")),
            title=title,
            url=item.get("jobUrl", ""),
            location=location,
            modalidade=infer_modalidade(location, hint=item.get("workplaceType"), description=description),
            nivel=infer_nivel(title, hint=item.get("employmentType")),
            description=description,
            published=parse_date(item.get("publishedAt")),
            salary=comp,
        )
