"""Rodada completa com as três APIs simuladas, sem IA e sem Notion."""

import httpx
import respx

from app import worker
from app.sources.base import Company
from tests.conftest import TODAY, fixture


@respx.mock
def test_full_run_dry(monkeypatch, tmp_path):
    monkeypatch.setattr(worker, "STATE_DIR", tmp_path)
    monkeypatch.setattr(worker, "load_companies", lambda: [
        Company("Exemplo GH", "greenhouse", "exemplo", "verificado", 1),
        Company("Exemplo Lever", "lever", "exemplo", "verificado", 1),
        Company("Exemplo Ashby", "ashby", "exemplo", "verificado", 1),
        Company("Fantasma", "greenhouse", "naoexiste", "a_confirmar", 3),
    ])
    monkeypatch.delenv("NOTION_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    worker.settings.cache_clear()

    class FixedDate:
        @staticmethod
        def now(tz=None):
            from datetime import datetime
            return datetime(TODAY.year, TODAY.month, TODAY.day, 7, 40, tzinfo=tz)

    monkeypatch.setattr(worker, "datetime", FixedDate)
    respx.get("https://boards-api.greenhouse.io/v1/boards/exemplo/jobs").mock(
        return_value=httpx.Response(200, json=fixture("greenhouse_jobs.json")))
    respx.get("https://boards-api.greenhouse.io/v1/boards/naoexiste/jobs").mock(return_value=httpx.Response(404))
    respx.get("https://boards-api.eu.greenhouse.io/v1/boards/naoexiste/jobs").mock(return_value=httpx.Response(404))
    respx.get("https://api.lever.co/v0/postings/exemplo").mock(
        return_value=httpx.Response(200, json=fixture("lever_postings.json")))
    respx.get("https://api.ashbyhq.com/posting-api/job-board/exemplo").mock(
        return_value=httpx.Response(200, json=fixture("ashby_board.json")))

    report = worker.run(dry_run=True, no_ai=True)

    titles = {s.job.title for s in report.selected}
    assert report.companies_ok == 3 and len(report.boards_not_found) == 1
    assert report.fetched == 8
    # Ficam: estágio de IA (remoto), estágio em produto (Lever) e estágio híbrido em Goiânia (Ashby)
    assert titles == {"Pessoa Estagiária de Inteligência Artificial e Inovação", "Estágio em Produto", "AI Deployment Intern"}
    assert report.written == 0  # ensaio
    assert (tmp_path / "last_run.md").exists()
    for reason in ("nível acima do alvo", "área fora do foco", "publicada há 98 dias"):
        assert any(k.startswith(reason.split(" (")[0]) for k in report.discarded), reason
