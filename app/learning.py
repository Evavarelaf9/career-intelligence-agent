"""Fase 4: aprender com as decisões dela no Notion.

Regras simples e explicáveis, que ela consegue conferir no relatório:
- empresa recusada 2 ou mais vezes (e nunca aprovada), ou recusada com motivo sobre a empresa: -10;
- palavra do cargo que aparece em 2 ou mais recusas e em nenhuma aprovação: -5 cada;
- palavra do cargo que aparece em 2 ou mais aprovações e em nenhuma recusa: +3 cada;
- modalidade (presencial ou híbrido) recusada 2 ou mais vezes por motivo de local: -5.
O ajuste total fica entre -15 e +5.

A Compatibilidade NÃO muda: ela mede o encaixe com os requisitos. O ajuste só entra na
"prioridade", que decide se a vaga é registrada e em que ordem aparece no relatório.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from app.models import Job, Modalidade
from app.text import fold

RECUSADA = {"Recusada por mim"}
APROVADA = {"Aprovada por mim", "Currículo em revisão", "Candidatura enviada", "Em processo", "Contratada"}

MIN_VEZES = 2
PENALIDADE_EMPRESA = -10
PENALIDADE_TERMO = -5
BONUS_TERMO = 3
PENALIDADE_MODALIDADE = -5
AJUSTE_MIN, AJUSTE_MAX = -15, 5

# Palavras que não dizem nada sobre o gosto dela (nível, conectivos, ruído de título).
_VAZIAS = {
    "estagio", "estagiario", "estagiaria", "intern", "internship", "junior", "trainee", "assistente", "associate",
    "programa", "para", "com", "and", "the", "for", "dos", "das", "de", "da", "do", "em", "na", "no", "e", "a", "o",
    "pessoa", "vaga", "brasil", "brazil", "remoto", "remote", "hibrido", "2026", "2027", "2028", "area", "time",
}

# Temas do motivo da recusa, só para o relatório e para a regra de modalidade.
TEMAS = {
    "local ou modalidade": ["presencial", "hibrido", "mudanca", "mudar", "longe", "cidade", "local", "deslocamento"],
    "bolsa ou salário": ["bolsa", "salario", "remuneracao", "valor", "paga"],
    "nível ou experiência": ["senior", "pleno", "experiencia", "nivel", "avancado"],
    "inglês": ["ingles", "english", "fluente"],
    "carga horária": ["carga", "horas", "horario", "jornada"],
    "empresa": ["empresa", "cultura", "reputacao", "avaliacoes"],
    "área ou atividades": ["area", "atividade", "interesse", "suporte", "vendas", "foco"],
}
_MODALIDADE_NOTION = {"Presencial": Modalidade.presencial, "Híbrido": Modalidade.hibrido}


def termos(titulo: str) -> set[str]:
    palavras = "".join(c if c.isalnum() else " " for c in fold(titulo)).split()
    return {p for p in palavras if len(p) >= 4 and p not in _VAZIAS and not p.isdigit()}


def temas(motivo: str) -> list[str]:
    texto = fold(motivo)
    return [tema for tema, chaves in TEMAS.items() if any(k in texto for k in chaves)]


@dataclass
class Preferencias:
    recusadas: int = 0
    aprovadas: int = 0
    empresas: dict[str, str] = field(default_factory=dict)  # empresa (fold) -> motivo legível
    termos_ruins: set[str] = field(default_factory=set)
    termos_bons: set[str] = field(default_factory=set)
    modalidades_ruins: set[Modalidade] = field(default_factory=set)
    temas: Counter = field(default_factory=Counter)

    def vazia(self) -> bool:
        return not (self.empresas or self.termos_ruins or self.termos_bons or self.modalidades_ruins)

    def ajuste(self, job: Job) -> tuple[int, list[str]]:
        total, motivos = 0, []
        emp = self.empresas.get(fold(job.company))
        if emp:
            total += PENALIDADE_EMPRESA
            motivos.append(f"{PENALIDADE_EMPRESA} ({emp})")
        t = termos(job.title)
        for termo in sorted(t & self.termos_ruins):
            total += PENALIDADE_TERMO
            motivos.append(f"{PENALIDADE_TERMO} (\"{termo}\" aparece em vagas que você recusou)")
        for termo in sorted(t & self.termos_bons):
            total += BONUS_TERMO
            motivos.append(f"+{BONUS_TERMO} (\"{termo}\" aparece em vagas que você aprovou)")
        if job.modalidade in self.modalidades_ruins:
            total += PENALIDADE_MODALIDADE
            motivos.append(f"{PENALIDADE_MODALIDADE} (você recusou vagas {job.modalidade.value}s por causa do local)")
        return max(AJUSTE_MIN, min(AJUSTE_MAX, total)), motivos

    def resumo(self) -> list[str]:
        if not self.recusadas and not self.aprovadas:
            return ["Ainda não há vagas recusadas ou aprovadas no Notion; nada a aprender por enquanto."]
        linhas = [f"Decisões lidas: {self.recusadas} recusada(s), {self.aprovadas} aprovada(s) ou em andamento."]
        if self.temas:
            linhas.append("Motivos de recusa mais comuns: " + ", ".join(f"{t} ({n})" for t, n in self.temas.most_common(4)) + ".")
        for motivo in sorted(self.empresas.values()):
            linhas.append(f"Empresa com prioridade menor: {motivo}.")
        if self.termos_ruins:
            linhas.append("Palavras de cargo com prioridade menor: " + ", ".join(sorted(self.termos_ruins)) + ".")
        if self.termos_bons:
            linhas.append("Palavras de cargo com prioridade maior: " + ", ".join(sorted(self.termos_bons)) + ".")
        if self.modalidades_ruins:
            linhas.append("Modalidade com prioridade menor: " + ", ".join(sorted(m.value for m in self.modalidades_ruins)) + ".")
        if self.vazia():
            linhas.append(f"Ainda sem padrão repetido (cada regra precisa de {MIN_VEZES} decisões parecidas).")
        return linhas


def aprender(rows) -> Preferencias:
    """`rows`: linhas do Notion com title, company, status, motivo e modalidade (ExistingRow)."""
    pref = Preferencias()
    recusa_empresa: Counter = Counter()
    aprova_empresa: Counter = Counter()
    nome_empresa: dict[str, str] = {}
    ruins: Counter = Counter()
    bons: Counter = Counter()
    modalidade_local: Counter = Counter()

    for row in rows:
        chave = fold(row.company)
        if row.status in RECUSADA:
            pref.recusadas += 1
            nome_empresa.setdefault(chave, row.company)
            recusa_empresa[chave] += 1
            ruins.update(termos(row.title))
            ts = temas(row.motivo)
            pref.temas.update(ts)
            if "empresa" in ts:
                pref.empresas[chave] = f"você recusou uma vaga da {row.company} por motivo da empresa"
            if "local ou modalidade" in ts and row.modalidade in _MODALIDADE_NOTION:
                modalidade_local[_MODALIDADE_NOTION[row.modalidade]] += 1
        elif row.status in APROVADA:
            pref.aprovadas += 1
            aprova_empresa[chave] += 1
            bons.update(termos(row.title))

    for chave, n in recusa_empresa.items():
        if n >= MIN_VEZES and not aprova_empresa[chave]:
            pref.empresas[chave] = f"você recusou {n} vagas da {nome_empresa[chave]}"
    pref.termos_ruins = {t for t, n in ruins.items() if n >= MIN_VEZES and not bons[t]}
    pref.termos_bons = {t for t, n in bons.items() if n >= MIN_VEZES and not ruins[t]}
    pref.modalidades_ruins = {m for m, n in modalidade_local.items() if n >= MIN_VEZES}
    return pref
