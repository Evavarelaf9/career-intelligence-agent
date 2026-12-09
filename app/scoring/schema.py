"""Formato estruturado que a IA devolve para cada vaga."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Veredito = Literal["atende", "parcial", "sem_informacao", "nao_atende"]
Area = Literal["produto_ia", "engenharia_dados", "ti_geral", "suporte", "outra"]


class Requisito(BaseModel):
    texto: str = Field(description="O requisito, resumido em até 15 palavras.")
    tipo: Literal["obrigatorio", "diferencial"]
    veredito: Veredito
    trecho_da_vaga: str = Field(description="Trecho curto da vaga (até 20 palavras) que define o requisito.")
    fatos_do_perfil: list[str] = Field(
        default_factory=list,
        description="Ids dos fatos do perfil (ex.: F1) que sustentam o veredito. Obrigatório para 'atende' e 'parcial'.",
    )


class Avaliacao(BaseModel):
    area: Area = Field(description=(
        "produto_ia = produto, PO/PM, IA aplicada, automação; engenharia_dados = software ou dados; "
        "ti_geral = TI corporativa/infra; suporte = atendimento/suporte técnico."
    ))
    responsabilidades: list[str] = Field(default_factory=list, description="Até 4 responsabilidades principais, curtas.")
    requisitos: list[Requisito] = Field(default_factory=list)
    sinais_de_aprendizado: list[str] = Field(
        default_factory=list,
        description="Evidências de programa estruturado, mentoria, trilha, possibilidade de efetivação. Só o que está escrito.",
    )
    anos_de_experiencia_exigidos: int | None = None
    resumo: str = Field(description="Uma ou duas frases dizendo por que a vaga combina ou não com o perfil.")
