"""Rodada diária: coleta → dedup → filtros → avaliação → nota → Notion → resumo.

Uso:
    python -m app.worker              # rodada normal
    python -m app.worker --dry-run    # não grava no Notion nem manda e-mail
    python -m app.worker --no-ai      # usa o avaliador heurístico
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from app.config import STATE_DIR, Settings, load_yaml, settings
from app.emailer import send_report
from app.learning import aprender
from app.models import Job
from app.pipeline import filters
from app.pipeline.dedup import Seen, canonical_url
from app.report import RunReport, Selected
from app.scoring.evaluator import AnthropicEvaluator, Evaluator, HeuristicEvaluator, make_evaluator
from app.scoring.formula import score
from app.sources import CONNECTORS, BoardNotFound, Company, load_companies, make_client
from app.store.notion import ExistingRow, NotionStore, page_properties
from app.text import fold

log = logging.getLogger("worker")


def collect(companies: list[Company], cfg: Settings, report: RunReport) -> tuple[list[Job], dict[str, set[str]]]:
    """Busca as vagas de cada empresa. Devolve as vagas e, por empresa, as URLs abertas."""
    jobs: list[Job] = []
    open_urls: dict[str, set[str]] = {}
    with make_client(cfg.http_timeout) as client:
        for company in companies:
            connector = CONNECTORS[company.ats](client)
            try:
                found = connector.fetch(company)
            except BoardNotFound:
                report.boards_not_found.append(f"{company.name} ({company.ats}/{company.board})")
                continue
            except Exception as exc:  # rede, JSON inválido, limite de acesso
                report.companies_failed.append(f"{company.name}: {type(exc).__name__}: {str(exc)[:160]}")
                continue
            report.companies_ok += 1
            open_urls[fold(company.name)] = {canonical_url(j.url) for j in found}
            jobs.extend(found)
    report.fetched = len(jobs)
    return jobs, open_urls


def mark_closed(rows: list[ExistingRow], open_urls: dict[str, set[str]], store: NotionStore | None,
                report: RunReport, dry_run: bool) -> None:
    """Vaga 'Nova' de uma empresa monitorada que sumiu do ATS = encerrada.

    Só vale para linhas cujo link é do mesmo site que as vagas abertas da empresa,
    para não fechar por engano uma vaga da mesma empresa vinda de outra fonte (ex.: Gupy).
    """
    for row in rows:
        if row.status != "Nova" or not row.url:
            continue
        urls = open_urls.get(fold(row.company))
        if urls is None:  # empresa não monitorada ou consulta falhou hoje
            continue
        hosts = {urlsplit(u).netloc for u in urls}
        if urlsplit(canonical_url(row.url)).netloc not in hosts:
            continue
        if canonical_url(row.url) not in urls:
            report.closed_marked += 1
            if store and not dry_run:
                store.set_status(row.page_id, "Vaga encerrada")


def priority(job: Job, companies: dict[str, Company]) -> tuple:
    comp = companies.get(job.company)
    published = job.published.toordinal() if job.published else 0
    return (comp.prioridade if comp else 3, -published)


def run(dry_run: bool = False, no_ai: bool = False) -> RunReport:
    cfg = settings()
    tz = ZoneInfo(cfg.timezone)
    today = datetime.now(tz).date()
    rules = load_yaml("scoring.yaml")
    profile = load_yaml("profile.yaml")
    companies = load_companies()
    by_name = {c.name: c for c in companies}

    evaluator: Evaluator = HeuristicEvaluator() if no_ai else make_evaluator(
        cfg.anthropic_api_key, cfg.anthropic_model, STATE_DIR / "ai_cache.json")
    model_name = cfg.anthropic_model if evaluator.name == "anthropic" else ""
    report = RunReport(started=datetime.now(tz).strftime("%d/%m/%Y %H:%M"),
                       evaluator=evaluator.name + (f" ({model_name})" if model_name else ""),
                       dry_run=dry_run)

    store: NotionStore | None = None
    seen = Seen()
    rows: list[ExistingRow] = []
    if cfg.notion_token:
        store = NotionStore(cfg.notion_token, cfg.notion_data_source_id, cfg.notion_version)
        rows = store.existing()
        for row in rows:
            seen.add(row.url, row.company, row.title)
    else:
        report.errors.append("NOTION_TOKEN ausente: nada será gravado no Notion.")

    prefs = aprender(rows)
    report.aprendizado = prefs.resumo()

    jobs, open_urls = collect(companies, cfg, report)
    mark_closed(rows, open_urls, store, report, dry_run)

    candidates: list[tuple[Job, list[str]]] = []
    for job in jobs:
        if seen.contains(job.url, job.company, job.title):
            report.duplicates += 1
            continue
        seen.add(job.url, job.company, job.title)  # evita duplicata dentro da própria rodada
        decision = filters.evaluate(job, rules, profile, today)
        if not decision.keep:
            for reason in decision.reasons:
                report.discard(reason)
            continue
        candidates.append((job, decision.flags))

    candidates.sort(key=lambda c: priority(c[0], by_name))
    if len(candidates) > cfg.max_ai_evaluations:
        report.errors.append(f"{len(candidates) - cfg.max_ai_evaluations} vagas ficaram para amanhã (limite de avaliações por dia).")
        candidates = candidates[: cfg.max_ai_evaluations]

    threshold = rules["nota_minima_para_registrar"] if evaluator.evidence_based else rules["nota_minima_heuristica"]
    for job, flags in candidates:
        try:
            av = evaluator.evaluate(job, profile)
        except Exception as exc:
            report.errors.append(f"Avaliação falhou em {job.company} / {job.title}: {type(exc).__name__}: {str(exc)[:160]}")
            continue
        report.evaluated += 1
        sc = score(job, av, rules, today)
        ajuste, por_que = prefs.ajuste(job)
        item = Selected(job=job, score=sc, resumo=av.resumo, flags=flags, ajuste=ajuste)
        if item.prioridade < threshold:
            report.below_threshold += 1
            report.near.append(item)
            continue
        report.selected.append(item)
        if store and not dry_run:
            try:
                store.create(page_properties(job, av, sc, flags, evaluator.evidence_based, today, por_que))
                report.written += 1
            except Exception as exc:
                report.errors.append(f"Notion recusou {job.title}: {str(exc)[:200]}")

    if isinstance(evaluator, AnthropicEvaluator):
        evaluator.save_cache()
    finish(report, cfg, dry_run)
    return report


def finish(report: RunReport, cfg: Settings, dry_run: bool) -> None:
    md = report.markdown()
    print(md)
    STATE_DIR.mkdir(exist_ok=True)
    (STATE_DIR / "last_run.md").write_text(md, encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(md + "\n")
    if not dry_run and report.selected:
        try:
            send_report(cfg, f"{len(report.selected)} vaga(s) nova(s) — Career Intelligence Agent", md, report.html())
        except Exception as exc:
            report.errors.append(f"E-mail não enviado: {exc}")
    (STATE_DIR / "last_run.json").write_text(json.dumps({
        "started": report.started, "written": report.written, "evaluated": report.evaluated,
        "fetched": report.fetched, "errors": report.errors, "companies_failed": report.companies_failed,
        "boards_not_found": report.boards_not_found,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Busca diária de vagas")
    parser.add_argument("--dry-run", action="store_true", help="não grava no Notion nem envia e-mail")
    parser.add_argument("--no-ai", action="store_true", help="usa o avaliador heurístico, sem chamar a IA")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        report = run(dry_run=args.dry_run, no_ai=args.no_ai)
    except Exception as exc:
        print(f"Falha geral na rodada: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    # Falha se nenhuma empresa respondeu: o GitHub avisa por e-mail quando um workflow falha.
    if report.companies_ok == 0:
        print("Nenhuma empresa respondeu: verifique a rede e config/companies.yaml.", file=sys.stderr)
        return 1
    if any(e.startswith("Notion recusou") for e in report.errors):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
