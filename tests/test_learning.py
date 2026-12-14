from app.learning import AJUSTE_MAX, AJUSTE_MIN, aprender, temas, termos
from app.models import Job, Modalidade, Nivel
from app.report import RunReport, Selected
from app.scoring.formula import Score
from app.store.notion import ExistingRow, observations
from tests.conftest import TODAY


def row(title, company, status, motivo="", modalidade="Remoto"):
    return ExistingRow(page_id="p", title=title, company=company, url="", status=status, motivo=motivo, modalidade=modalidade)


def job(title="Estágio em Produto", company="Nova Empresa", modalidade=Modalidade.remoto) -> Job:
    return Job(source="lever", company=company, board="b", external_id="1", title=title, url="https://x.test/1",
               location="Remoto", modalidade=modalidade, nivel=Nivel.estagio, description="", published=TODAY)


def test_sem_decisoes_nao_ajusta_nada():
    pref = aprender([row("Estágio em Suporte", "Zup", "Nova"), row("Estágio Dados", "Zup", "Vaga encerrada")])
    assert pref.vazia() and pref.ajuste(job()) == (0, [])
    assert "nada a aprender" in pref.resumo()[0]


def test_uma_recusa_so_nao_vira_regra():
    pref = aprender([row("Estágio em Suporte Técnico", "Zup", "Recusada por mim", "não gosto de suporte")])
    assert pref.ajuste(job("Estágio em Suporte Técnico", "Zup")) == (0, [])
    assert any("sem padrão" in linha for linha in pref.resumo())


def test_empresa_recusada_duas_vezes_perde_prioridade():
    pref = aprender([row("Estágio A", "Zup", "Recusada por mim"), row("Estágio B", "ZUP", "Recusada por mim")])
    ajuste, por_que = pref.ajuste(job(company="Zup"))
    assert ajuste == -10 and "recusou 2 vagas da Zup" in por_que[0]


def test_empresa_aprovada_alguma_vez_nao_e_penalizada():
    pref = aprender([row("Estágio A", "Zup", "Recusada por mim"), row("Estágio B", "Zup", "Recusada por mim"),
                     row("Estágio C", "Zup", "Candidatura enviada")])
    assert pref.ajuste(job(company="Zup"))[0] == 0


def test_motivo_sobre_a_empresa_basta_uma_vez():
    pref = aprender([row("Estágio A", "Loja X", "Recusada por mim", "Empresa com avaliações ruins no Glassdoor")])
    assert pref.ajuste(job(company="Loja X"))[0] == -10


def test_palavra_recusada_duas_vezes_e_nunca_aprovada():
    pref = aprender([row("Estágio em Suporte Técnico", "A", "Recusada por mim"),
                     row("Estagiário de Suporte N1", "B", "Recusada por mim"),
                     row("Estágio em Produto", "C", "Aprovada por mim")])
    assert "suporte" in pref.termos_ruins and "produto" not in pref.termos_ruins
    assert pref.ajuste(job("Estágio Suporte ao Usuário"))[0] == -5


def test_palavra_aprovada_duas_vezes_ganha_bonus_limitado():
    pref = aprender([row("Estágio em Produto Digital", "A", "Aprovada por mim"),
                     row("Product Owner Estágio Produto", "B", "Currículo em revisão")])
    ajuste, _ = pref.ajuste(job("Estágio de Produto Digital"))
    assert 0 < ajuste <= AJUSTE_MAX


def test_modalidade_recusada_por_local_duas_vezes():
    pref = aprender([row("Estágio A", "A", "Recusada por mim", "presencial em SP, longe", "Presencial"),
                     row("Estágio B", "B", "Recusada por mim", "teria que mudar de cidade", "Presencial")])
    assert pref.ajuste(job(modalidade=Modalidade.presencial))[0] == -5
    assert pref.ajuste(job(modalidade=Modalidade.remoto))[0] == 0
    assert pref.temas["local ou modalidade"] == 2


def test_ajuste_nunca_passa_dos_limites():
    rows = [row("Estágio Suporte Vendas Atendimento", "Zup", "Recusada por mim", "presencial", "Presencial")] * 3
    ajuste, _ = aprender(rows).ajuste(job("Estágio Suporte Vendas Atendimento", "Zup", Modalidade.presencial))
    assert ajuste == AJUSTE_MIN


def test_termos_ignora_nivel_e_conectivos():
    assert termos("Estágio em Produto - Programa 2027") == {"produto"}
    assert temas("Bolsa baixa e inglês fluente") == ["bolsa ou salário", "inglês"]


def test_relatorio_ordena_pela_prioridade_e_mostra_o_aprendizado():
    a = Selected(job=job("Estágio A"), score=Score(total=80, classe="Boa"), resumo="", ajuste=-10)
    b = Selected(job=job("Estágio B"), score=Score(total=75, classe="Boa"), resumo="")
    rep = RunReport(started="hoje", evaluator="heuristico", selected=[a, b], aprendizado=["Decisões lidas: 2"])
    assert rep.ordered()[0] is b
    md = rep.markdown()
    assert "| 80 | -10 |" in md and "Aprendizado com suas decisões" in md


def test_observacoes_explicam_o_ajuste_sem_mudar_a_nota():
    from app.scoring.schema import Avaliacao
    av = Avaliacao(area="produto_ia", responsabilidades=[], requisitos=[], sinais_de_aprendizado=[],
                   anos_de_experiencia_exigidos=None, resumo="Resumo.")
    texto = observations(job(), av, Score(total=70, classe="Moderada"), [], True, ["-10 (você recusou 2 vagas da Zup)"])
    assert "a Compatibilidade não muda" in texto and "recusou 2 vagas da Zup" in texto
