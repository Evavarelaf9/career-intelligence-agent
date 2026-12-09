import json

import httpx
import respx

from app.models import Job, Modalidade, Nivel
from app.pipeline.dedup import Seen, canonical_url, fingerprint
from app.report import RunReport, Selected, safe_url
from app.scoring.formula import Score
from app.scoring.schema import Avaliacao, Requisito
from app.store.notion import ExistingRow, NotionStore, page_properties
from app.worker import mark_closed
from tests.conftest import TODAY


def test_canonical_url_strips_tracking():
    a = canonical_url("https://Job-Boards.greenhouse.io/zup/jobs/1/?gh_src=abc&utm_source=li#apply")
    assert a == "https://job-boards.greenhouse.io/zup/jobs/1"


def test_fingerprint_ignores_accents_gender_and_noise():
    assert fingerprint("Zup", "Pessoa Estagiária de IA (Remoto)", "Remoto") == fingerprint("ZUP", "Estagiário de IA", "remoto")
    assert fingerprint("Zup", "Estágio em Dados", "") != fingerprint("Zup", "Estágio em Produto", "")


def test_seen_matches_same_job_from_other_url():
    seen = Seen()
    seen.add("https://www.linkedin.com/jobs/view/1", "Enter", "Programa de Estágio 2027")
    assert seen.contains("https://jobs.ashbyhq.com/enter-ai/x", "Enter", "Programa de estágio 2027")


def test_safe_url_blocks_javascript():
    assert safe_url("javascript:alert(1)") == ""
    assert safe_url("https://ok.test/a") == "https://ok.test/a"


def test_report_html_escapes_content():
    job = Job(source="lever", company="<b>X</b>", board="x", external_id="1", title="<script>alert(1)</script>",
              url="javascript:alert(1)", modalidade=Modalidade.remoto, nivel=Nivel.estagio)
    r = RunReport(started="hoje", evaluator="teste")
    r.selected.append(Selected(job=job, score=Score(total=80, classe="Boa"), resumo="ok"))
    out = r.html()
    assert "<script>" not in out and "javascript:" not in out and "&lt;b&gt;" in out


def _job() -> Job:
    return Job(source="greenhouse", company="Zup", board="zup", external_id="1", title="Estágio em IA",
               url="https://job-boards.greenhouse.io/zup/jobs/1", location="Remoto",
               modalidade=Modalidade.remoto, nivel=Nivel.estagio, published=TODAY)


def test_page_properties_match_notion_schema():
    av = Avaliacao(area="produto_ia", resumo="Combina com IA aplicada.", requisitos=[
        Requisito(texto="Cursando Eng. de Software", tipo="obrigatorio", veredito="atende", trecho_da_vaga="x", fatos_do_perfil=["F1"]),
        Requisito(texto="Inglês avançado", tipo="obrigatorio", veredito="sem_informacao", trecho_da_vaga="x")])
    props = page_properties(_job(), av, Score(total=81.5, classe="Boa", partes={"nivel": 15}), ["modalidade não informada"], True, TODAY)
    assert props["Status"] == {"status": {"name": "Nova"}}
    assert props["Tipo de contratação"]["select"]["name"] == "Estágio"
    assert props["Modalidade"]["select"]["name"] == "Remoto"
    assert {t["name"] for t in props["Área"]["multi_select"]} == {"Produto", "IA e automação"}
    obs = props["Observações e próximos passos"]["rich_text"][0]["text"]["content"]
    assert "Atende: Cursando Eng. de Software" in obs and "Inglês avançado" in obs


@respx.mock
def test_notion_store_paginates_and_creates():
    route = respx.post("https://api.notion.com/v1/data_sources/ds/query").mock(side_effect=[
        httpx.Response(200, json={"results": [{"id": "p1", "properties": {
            "Cargo": {"type": "title", "title": [{"plain_text": "Estágio A"}]},
            "Empresa": {"type": "rich_text", "rich_text": [{"plain_text": "Zup"}]},
            "Link": {"type": "url", "url": "https://a.test"},
            "Status": {"type": "status", "status": {"name": "Nova"}}}}], "has_more": True, "next_cursor": "c2"}),
        httpx.Response(200, json={"results": [], "has_more": False, "next_cursor": None}),
    ])
    create = respx.post("https://api.notion.com/v1/pages").mock(return_value=httpx.Response(200, json={"id": "new"}))
    store = NotionStore("secret", "ds", "2025-09-03")
    rows = store.existing()
    assert [r.title for r in rows] == ["Estágio A"] and route.call_count == 2
    assert json.loads(route.calls[1].request.content)["start_cursor"] == "c2"
    assert store.create({"Cargo": {}}) == "new"
    sent = json.loads(create.calls[0].request.content)
    assert sent["parent"] == {"type": "data_source_id", "data_source_id": "ds"}
    assert create.calls[0].request.headers["Notion-Version"] == "2025-09-03"


def test_mark_closed_only_touches_same_site_rows():
    open_urls = {"zup": {"https://job-boards.greenhouse.io/zup/jobs/2"}}
    rows = [
        ExistingRow("gone", "Estágio velho", "Zup", "https://job-boards.greenhouse.io/zup/jobs/1", "Nova"),
        ExistingRow("still", "Estágio novo", "Zup", "https://job-boards.greenhouse.io/zup/jobs/2", "Nova"),
        ExistingRow("gupy", "Estágio Gupy", "Zup", "https://zup.gupy.io/jobs/9", "Nova"),
        ExistingRow("applied", "Estágio enviado", "Zup", "https://job-boards.greenhouse.io/zup/jobs/3", "Candidatura enviada"),
    ]
    r = RunReport(started="hoje", evaluator="t")
    mark_closed(rows, open_urls, None, r, dry_run=True)
    assert r.closed_marked == 1
