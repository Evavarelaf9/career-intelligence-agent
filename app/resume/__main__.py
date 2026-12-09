"""Currículo adaptado para uma vaga.

Uso:
    python -m app.resume --url https://job-boards.greenhouse.io/zupinnovation/jobs/123
    python -m app.resume --notion-page <id ou link da linha no Notion>
    python -m app.resume --text-file vaga.txt --company "Gaudium" --title "Estágio em Automação"
Opções: --lang auto|pt|en · --out pasta · --no-ai (gera o currículo-base, sem adaptar)

Gera em out/<empresa>-<cargo>/: curriculo.docx, curriculo.pdf (se houver LibreOffice) e kit.md.
Nada é enviado a ninguém. Com --notion-page, a linha da vaga passa para "Currículo em revisão".
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from app.config import ROOT, load_yaml, settings
from app.resume.job_fetch import fetch_job, job_from_text
from app.resume.render import Contact, kit_markdown, render_docx, render_fitted
from app.resume.validate import base_as_tailored, validate
from app.sources import make_client
from app.text import fold

_EN = {"the", "and", "with", "you", "experience", "requirements", "skills", "team", "will", "our", "for"}
_PT = {"de", "com", "para", "você", "experiência", "requisitos", "conhecimento", "equipe", "nossa", "vaga", "em"}


def detect_lang(text: str) -> str:
    words = re.findall(r"[a-zà-ú]+", text.lower()[:6000])
    en = sum(w in _EN for w in words)
    pt = sum(w in _PT for w in words)
    return "en" if en > pt * 1.5 else "pt"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")[:50] or "vaga"


def notion_page_id(value: str) -> str:
    m = re.search(r"([0-9a-f]{32}|[0-9a-f-]{36})(?:\?|$)", value.replace("-", "") if len(value) > 36 else value)
    raw = m.group(1) if m else value
    return raw.replace("-", "")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Currículo adaptado para uma vaga")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--url")
    src.add_argument("--notion-page")
    src.add_argument("--text-file")
    ap.add_argument("--company", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--lang", choices=["auto", "pt", "en"], default="auto")
    ap.add_argument("--out", default=str(ROOT / "out"))
    ap.add_argument("--no-ai", action="store_true")
    args = ap.parse_args(argv)

    cfg = settings()
    profile = load_yaml("profile.yaml")
    base = load_yaml("resume_base.yaml")
    store = None
    page_id = None

    with make_client(cfg.http_timeout) as client:
        if args.notion_page:
            if not cfg.notion_token:
                print("NOTION_TOKEN ausente: não dá para ler a vaga no Notion.", file=sys.stderr)
                return 1
            from app.store.notion import NotionStore

            store = NotionStore(cfg.notion_token, cfg.notion_data_source_id, cfg.notion_version)
            page_id = notion_page_id(args.notion_page)
            row = store.get_row(page_id)
            if not row.url:
                print("A linha do Notion não tem Link da vaga.", file=sys.stderr)
                return 1
            job = fetch_job(row.url, client, company=row.company, title=row.title)
        elif args.url:
            job = fetch_job(args.url, client, company=args.company, title=args.title)
        else:
            text = Path(args.text_file).read_text(encoding="utf-8")
            job = job_from_text(text, args.company or "Empresa", args.title or "Vaga")

    lang = detect_lang(job.description) if args.lang == "auto" else args.lang
    removed: list[str] = []
    tailor = None
    if not args.no_ai:
        from app.resume.tailor import GitHubTailor, Tailor

        if cfg.anthropic_api_key:
            tailor = Tailor(cfg.anthropic_api_key, cfg.anthropic_model)
        elif cfg.github_token:
            tailor = GitHubTailor(cfg.github_token, cfg.github_model)
        else:
            print("Sem IA configurada (ANTHROPIC_API_KEY ou GITHUB_TOKEN): gerando o currículo-base.")
    cv = base_as_tailored(base, "pt")
    if tailor:
        try:
            cv, report = validate(tailor.tailor(job, profile, base, lang), profile, base)
            removed = report.removidos
        except Exception as exc:  # limite gratuito, resposta inválida: entrega o currículo-base
            print(f"Adaptação pela IA falhou ({type(exc).__name__}: {str(exc)[:200]}). Gerando o currículo-base.")
            removed = [f"adaptação pela IA não concluída: {str(exc)[:160]}"]

    folder = Path(args.out) / f"{slug(job.company)}-{slug(job.title)}"
    stamp = datetime.now().strftime("%Y-%m-%d")
    name = f"Curriculo Eva Julia Varela - {job.company[:30]} - {stamp}".replace("/", "-")
    contact = Contact(os.getenv("RESUME_PHONE", ""), os.getenv("RESUME_EMAIL", ""), os.getenv("RESUME_LINKEDIN", ""))
    try:
        docx_path, pdf_path, cut = render_fitted(cv, base, contact, folder / f"{name}.docx")
    except Exception as exc:  # sem PDF, o DOCX continua valendo
        print(f"PDF não gerado: {exc}", file=sys.stderr)
        docx_path, pdf_path, cut = render_docx(cv, base, contact, folder / f"{name}.docx"), None, []
    if cut:
        removed = removed + [f"cortado para caber em uma página: {c}" for c in cut]
    (folder / "kit.md").write_text(kit_markdown(cv, job.title, job.company, job.url, removed), encoding="utf-8")

    if store and page_id:
        store.mark_resume_ready(page_id, docx_path.name)

    print(f"Currículo: {docx_path}")
    print(f"PDF: {pdf_path or 'não gerado (LibreOffice ausente)'}")
    print(f"Kit: {folder / 'kit.md'}")
    print(f"Textos removidos pelo validador: {len(removed)}")
    for r in removed:
        print(f"  - {r}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write((folder / "kit.md").read_text(encoding="utf-8") + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
