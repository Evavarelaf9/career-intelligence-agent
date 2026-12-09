"""Conectores contra respostas no formato documentado de cada ATS."""

import httpx
import pytest
import respx

from app.models import Modalidade, Nivel
from app.sources import BoardNotFound
from app.sources.ashby import AshbyConnector
from app.sources.greenhouse import GreenhouseConnector
from app.sources.lever import LeverConnector
from tests.conftest import fixture


@respx.mock
def test_greenhouse_parses_escaped_html_and_fields(company):
    respx.get("https://boards-api.greenhouse.io/v1/boards/exemplo/jobs").mock(
        return_value=httpx.Response(200, json=fixture("greenhouse_jobs.json")))
    with httpx.Client() as client:
        jobs = GreenhouseConnector(client).fetch(company)
    first = jobs[0]
    assert len(jobs) == 5
    assert first.nivel == Nivel.estagio
    assert first.modalidade == Modalidade.remoto
    assert "<" not in first.description and "mentoria" in first.description
    assert first.published.isoformat() == "2026-12-01"
    assert jobs[1].nivel == Nivel.pleno_ou_acima
    assert jobs[3].modalidade == Modalidade.hibrido


@respx.mock
def test_greenhouse_404_is_board_not_found(company):
    respx.get("https://boards-api.greenhouse.io/v1/boards/exemplo/jobs").mock(return_value=httpx.Response(404))
    respx.get("https://boards-api.eu.greenhouse.io/v1/boards/exemplo/jobs").mock(return_value=httpx.Response(404))
    with httpx.Client() as client, pytest.raises(BoardNotFound):
        GreenhouseConnector(client).fetch(company)


@respx.mock
def test_greenhouse_falls_back_to_eu_region(company):
    respx.get("https://boards-api.greenhouse.io/v1/boards/exemplo/jobs").mock(return_value=httpx.Response(404))
    respx.get("https://boards-api.eu.greenhouse.io/v1/boards/exemplo/jobs").mock(
        return_value=httpx.Response(200, json=fixture("greenhouse_jobs.json")))
    with httpx.Client() as client:
        assert len(GreenhouseConnector(client).fetch(company)) == 5


@respx.mock
def test_lever_uses_structured_fields(company):
    respx.get("https://api.lever.co/v0/postings/exemplo").mock(
        return_value=httpx.Response(200, json=fixture("lever_postings.json")))
    with httpx.Client() as client:
        jobs = LeverConnector(client).fetch(company)
    assert jobs[0].nivel == Nivel.estagio  # commitment = Intern
    assert jobs[0].modalidade == Modalidade.remoto  # workplaceType
    assert "Inglês intermediário" in jobs[0].description
    assert jobs[0].published is not None
    assert jobs[1].modalidade == Modalidade.presencial
    assert "PT" in jobs[1].location


@respx.mock
def test_ashby_skips_unlisted_and_reads_employment_type(company):
    respx.get("https://api.ashbyhq.com/posting-api/job-board/exemplo").mock(
        return_value=httpx.Response(200, json=fixture("ashby_board.json")))
    with httpx.Client() as client:
        jobs = AshbyConnector(client).fetch(company)
    assert len(jobs) == 1
    assert jobs[0].nivel == Nivel.estagio
    assert jobs[0].modalidade == Modalidade.hibrido
    assert "Goiânia" in jobs[0].location
