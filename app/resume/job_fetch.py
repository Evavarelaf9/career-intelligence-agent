"""Lê uma vaga a partir do link: APIs públicas para Greenhouse, Lever e Ashby; HTML para o resto."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

import httpx

from app.models import Job
from app.sources.ashby import AshbyConnector
from app.sources.base import Company
from app.sources.greenhouse import GreenhouseConnector
from app.sources.lever import LeverConnector
from app.text import html_to_text

_GH = re.compile(r"(?:job-boards|boards)\.greenhouse\.io/([^/]+)/jobs/(\d+)")
_LEVER = re.compile(r"jobs\.lever\.co/([^/]+)/([0-9a-f-]{8,})")
_ASHBY = re.compile(r"jobs\.ashbyhq\.com/([^/]+)/([0-9a-f-]{8,})")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def fetch_job(url: str, client: httpx.Client, company: str = "", title: str = "") -> Job:
    if m := _GH.search(url):
        board, jid = m.groups()
        data = client.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{jid}").raise_for_status().json()
        return GreenhouseConnector.to_job(Company(company or board, "greenhouse", board), data)
    if m := _LEVER.search(url):
        board, pid = m.groups()
        data = client.get(f"https://api.lever.co/v0/postings/{board}/{pid}").raise_for_status().json()
        return LeverConnector.to_job(Company(company or board, "lever", board), data)
    if m := _ASHBY.search(url):
        board, jid = m.groups()
        data = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{board}").raise_for_status().json()
        for item in data.get("jobs", []):
            if str(item.get("id", "")).startswith(jid) or jid in str(item.get("jobUrl", "")):
                return AshbyConnector.to_job(Company(company or board, "ashby", board), item)
        raise LookupError("Vaga não encontrada no quadro do Ashby (pode ter sido encerrada).")
    # Qualquer outro site (Gupy, página de carreira da empresa): texto da página pública.
    resp = client.get(url).raise_for_status()
    html = resp.text
    page_title = html_to_text(m.group(1)) if (m := _TITLE.search(html)) else ""
    return Job(
        source="web", company=company or urlsplit(url).netloc, board="", external_id=url,
        title=title or page_title or "Vaga", url=url, description=html_to_text(html)[:20000],
    )


def job_from_text(text: str, company: str, title: str, url: str = "") -> Job:
    """Para quando o site bloqueia leitura automática: a descrição colada num arquivo."""
    return Job(source="texto", company=company, board="", external_id=url or title, title=title, url=url, description=text)
