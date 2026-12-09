"""Gera o currículo em DOCX (uma coluna, sem foto, legível por ATS) e converte para PDF."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.resume.schema import CurriculoAdaptado

ACCENT = RGBColor(0x1F, 0x3A, 0x68)
GREY = RGBColor(0x44, 0x44, 0x44)
FONT = "Arial"

LABELS = {
    "pt": {"resumo": "Resumo", "experiencia": "Experiência", "projetos": "Projetos", "formacao": "Formação",
           "certificacoes": "Certificações e cursos", "competencias": "Competências", "andamento": "Em andamento: "},
    "en": {"resumo": "Summary", "experiencia": "Experience", "projetos": "Projects", "formacao": "Education",
           "certificacoes": "Certifications", "competencias": "Skills", "andamento": "In progress: "},
}
EN_WORDS = {"atual": "present", "presencial": "on-site", "Projeto pessoal": "Personal project",
            "Projeto Integrador": "Capstone project", "equipe de 4 pessoas": "team of 4",
            "Bacharelado em Engenharia de Software": "B.Sc. in Software Engineering", "Estagiária de TI": "IT Intern",
            "fev": "Feb", "abr": "Apr", "mai": "May", "ago": "Aug", "set": "Sep", "out": "Oct", "dez": "Dec"}


def _en(text: str, lang: str) -> str:
    if lang != "en":
        return text
    for pt, en in EN_WORDS.items():
        text = text.replace(pt, en)
    return text


@dataclass
class Contact:
    phone: str = ""
    email: str = ""
    linkedin: str = ""


def _run(par, text: str, size: float = 10.5, bold: bool = False, italic: bool = False, color: RGBColor | None = None):
    r = par.add_run(text)
    r.font.name = FONT
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    r.font.size = Pt(size)
    r.bold = bold
    r.italic = italic
    if color is not None:
        r.font.color.rgb = color
    return r


def _spacing(par, before: float = 0, after: float = 2):
    pf = par.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.05


def _bottom_border(par):
    ppr = par._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in {"w:val": "single", "w:sz": "6", "w:space": "1", "w:color": "1F3A68"}.items():
        bottom.set(qn(k), v)
    borders.append(bottom)
    ppr.append(borders)


class Writer:
    def __init__(self, lang: str):
        self.doc = Document()
        self.lang = lang
        sec = self.doc.sections[0]
        sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
        for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
            setattr(sec, side, Cm(1.8))
        self.width = sec.page_width - sec.left_margin - sec.right_margin
        normal = self.doc.styles["Normal"]
        normal.font.name = FONT
        normal.font.size = Pt(10.5)

    def section(self, key: str):
        p = self.doc.add_paragraph()
        _run(p, LABELS[self.lang][key].upper(), size=11, bold=True, color=ACCENT)
        _spacing(p, before=6, after=2)
        p.paragraph_format.keep_with_next = True
        _bottom_border(p)

    def entry(self, left: str, right: str, sub: str = ""):
        p = self.doc.add_paragraph()
        p.paragraph_format.tab_stops.add_tab_stop(self.width, WD_TAB_ALIGNMENT.RIGHT)
        _run(p, _en(left, self.lang), bold=True)
        _run(p, "\t" + _en(right, self.lang), color=GREY)
        _spacing(p, before=5, after=1)
        p.paragraph_format.keep_with_next = True
        if sub:
            s = self.doc.add_paragraph()
            _run(s, _en(sub, self.lang), italic=True, color=GREY)
            _spacing(s, after=2)
            s.paragraph_format.keep_with_next = True

    def bullet(self, text: str, label: str = ""):
        p = self.doc.add_paragraph(style="List Bullet")
        if label:
            _run(p, label, bold=True)
        _run(p, text)
        _spacing(p, after=1)

    def para(self, text: str, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
        p = self.doc.add_paragraph()
        _run(p, text)
        p.alignment = align
        _spacing(p, after=2)


def render_docx(cv: CurriculoAdaptado, base: dict[str, Any], contact: Contact, path: Path) -> Path:
    w = Writer(cv.idioma)
    head = w.doc.add_paragraph()
    _run(head, base["nome"].upper(), size=18, bold=True, color=ACCENT)
    head.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _spacing(head, after=2)

    title = w.doc.add_paragraph()
    _run(title, cv.titulo.texto, size=11)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _spacing(title, after=2)

    contacts = [base["cidade"], contact.phone, contact.email, contact.linkedin, base.get("site", "")]
    line = w.doc.add_paragraph()
    _run(line, "  ·  ".join(c for c in contacts if c), size=10)
    line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _spacing(line, after=4)

    w.section("resumo")
    w.para(cv.resumo.texto)

    base_exp = {e["id"]: e for e in base["experiencia"]}
    w.section("experiencia")
    for entry in cv.experiencia:
        b = base_exp[entry.id]
        w.entry(f"{b['cargo']} — {b['organizacao']}", b["periodo"], b.get("detalhe", ""))
        for item in entry.itens:
            w.bullet(item.texto)

    base_proj = {e["id"]: e for e in base["projetos"]}
    w.section("projetos")
    for entry in cv.projetos:
        b = base_proj[entry.id]
        w.entry(b["nome"], b["periodo"], b.get("detalhe", ""))
        for item in entry.itens:
            w.bullet(item.texto)

    w.section("formacao")
    for f in base["formacao"]:
        w.entry(f"{f['curso']} — {f['instituicao']}", f["periodo"])

    w.section("certificacoes")
    for c in cv.certificacoes:
        w.bullet(c.texto)
    if base.get("em_andamento"):
        w.bullet(base["em_andamento"]["texto"], label=LABELS[cv.idioma]["andamento"])

    w.section("competencias")
    for c in cv.competencias:
        w.bullet(c.texto, label=f"{c.rotulo}: ")

    w.doc.core_properties.author = base["nome"]
    w.doc.core_properties.title = f"Currículo — {base['nome']}"
    path.parent.mkdir(parents=True, exist_ok=True)
    w.doc.save(path)
    return path


def pdf_pages(pdf: Path) -> int:
    data = pdf.read_bytes()
    return max(1, data.count(b"/Type /Page") - data.count(b"/Type /Pages"))


def render_fitted(cv: CurriculoAdaptado, base: dict[str, Any], contact: Contact, path: Path) -> tuple[Path, Path | None, list[str]]:
    """Gera DOCX e PDF; se passar de uma página, corta certificações do fim (nunca a primeira)."""
    cut: list[str] = []
    while True:
        docx_path = render_docx(cv, base, contact, path)
        pdf = to_pdf(docx_path)
        if pdf is None or pdf_pages(pdf) <= 1 or len(cv.certificacoes) <= 2:
            return docx_path, pdf, cut
        cut.append(cv.certificacoes[-1].texto)
        cv = cv.model_copy(update={"certificacoes": cv.certificacoes[:-1]})


def to_pdf(docx_path: Path) -> Path | None:
    """Converte com o LibreOffice, se estiver instalado. Sem ele, devolve None."""
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        return None
    subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", str(docx_path.parent), str(docx_path)],
                   check=True, capture_output=True, timeout=180)
    pdf = docx_path.with_suffix(".pdf")
    return pdf if pdf.exists() else None


def kit_markdown(cv: CurriculoAdaptado, job_title: str, company: str, url: str, removed: list[str]) -> str:
    out = [f"# Kit de candidatura — {job_title} · {company}", "", f"Vaga: {url}", ""]
    if cv.palavras_chave_cobertas:
        out += ["## Palavras-chave da vaga cobertas", ", ".join(cv.palavras_chave_cobertas), ""]
    if cv.palavras_chave_ausentes:
        out += ["## Palavras-chave sem fato no seu perfil", ", ".join(cv.palavras_chave_ausentes), ""]
    if cv.perguntas_para_ela:
        out += ["## Perguntas para você (podem melhorar o currículo)"] + [f"- {q}" for q in cv.perguntas_para_ela] + [""]
    if cv.carta:
        out += ["## Carta de apresentação (rascunho)"] + [p.texto + "\n" for p in cv.carta]
    if cv.respostas:
        out += ["## Respostas para o formulário (rascunhos)"]
        for r in cv.respostas:
            out += [f"**{r.pergunta}**", "", r.resposta, ""]
    out += ["## Validação"]
    out += (["Tudo o que a IA escreveu foi conferido contra os fatos do perfil. Removido por falta de fato:"]
            + [f"- {r}" for r in removed]) if removed else ["Nenhum texto precisou ser removido: tudo tem fato no perfil."]
    out += ["", "Revise antes de enviar. Nada foi enviado a ninguém."]
    return "\n".join(out)
