"""Estrutura do currículo-base e da versão adaptada que a IA devolve."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Linha(BaseModel):
    texto: str
    fatos: list[str] = Field(default_factory=list, description="Ids dos fatos do perfil que sustentam este texto.")


class Entrada(BaseModel):
    id: str = Field(description="Id da experiência ou do projeto no currículo-base (ex.: folhear).")
    itens: list[Linha]


class Competencia(BaseModel):
    rotulo: str
    texto: str
    fatos: list[str] = Field(default_factory=list)


class Resposta(BaseModel):
    pergunta: str
    resposta: str
    fatos: list[str] = Field(default_factory=list)


class CurriculoAdaptado(BaseModel):
    idioma: Literal["pt", "en"] = Field(description="Idioma da vaga: pt ou en.")
    titulo: Linha
    resumo: Linha
    experiencia: list[Entrada] = Field(description="Mesmos ids do currículo-base; itens reescritos ou reordenados.")
    projetos: list[Entrada] = Field(description="Projetos do currículo-base em ordem de relevância para a vaga.")
    certificacoes: list[Linha] = Field(description="Certificações do currículo-base, as mais relevantes primeiro (até 5).")
    competencias: list[Competencia]
    palavras_chave_cobertas: list[str] = Field(default_factory=list, description="Palavras-chave da vaga que o currículo cobre com fatos.")
    palavras_chave_ausentes: list[str] = Field(default_factory=list, description="Palavras-chave importantes da vaga sem fato no perfil.")
    perguntas_para_ela: list[str] = Field(
        default_factory=list,
        description="Informações que faltam e que ela pode ter (ex.: 'Você já usou SQL em algum projeto?').",
    )
    carta: list[Linha] = Field(default_factory=list, description="Carta de apresentação curta: 2 ou 3 parágrafos, cada um com seus fatos.")
    respostas: list[Resposta] = Field(
        default_factory=list,
        description="Rascunhos para perguntas comuns de formulário: por que esta empresa, por que esta vaga, um projeto de que se orgulha.",
    )
