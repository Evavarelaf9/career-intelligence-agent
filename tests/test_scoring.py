"""A nota precisa ordenar as vagas do jeito certo. Inclui o caso que derrubou o MVP:
uma vaga sênior tirava 63% e um estágio quase perfeito, 47%."""

from app.models import Job, Modalidade, Nivel
from app.pipeline.normalize import infer_nivel
from app.scoring.evaluator import HeuristicEvaluator, enforce_evidence
from app.scoring.formula import score
from app.scoring.schema import Avaliacao, Requisito
from tests.conftest import TODAY

ESTAGIO_PO = ("Buscamos estagiária de Product Owner para atuar com backlog, histórias de usuário, priorização "
              "com stakeholders, métricas de produto e discovery. Programa com mentoria e possibilidade de efetivação. "
              "Requisitos: cursando Engenharia de Software ou Sistemas, interesse em IA aplicada a produtos digitais.")


def job(title: str, description: str, modalidade=Modalidade.remoto) -> Job:
    return Job(source="greenhouse", company="Exemplo", board="x", external_id=title, title=title,
               url="https://x.test", location="Remoto", modalidade=modalidade,
               nivel=infer_nivel(title), description=description, published=TODAY)


def avaliacao(area="produto_ia", reqs=None, anos=None, sinais=None) -> Avaliacao:
    return Avaliacao(area=area, requisitos=reqs or [], anos_de_experiencia_exigidos=anos,
                     sinais_de_aprendizado=sinais or [], resumo="")


def test_internship_beats_senior_with_heuristic(rules, profile):
    ev = HeuristicEvaluator()
    intern = job("Estágio em Product Owner", ESTAGIO_PO)
    intern_short = job("PO estagiária", ESTAGIO_PO)
    senior = job("Senior Product Owner (10+ anos)", "Product Owner sênior com 10 anos de experiência em Python e IA")
    s_intern = score(intern, ev.evaluate(intern, profile), rules, TODAY).total
    s_short = score(intern_short, ev.evaluate(intern_short, profile), rules, TODAY).total
    s_senior = score(senior, ev.evaluate(senior, profile), rules, TODAY).total
    assert s_intern > s_senior and s_short > s_senior
    assert s_senior < rules["nota_minima_para_registrar"]
    assert s_intern >= rules["nota_minima_para_registrar"]


def test_internship_beats_senior_with_identical_ai_verdicts(rules):
    reqs = [Requisito(texto="Python", tipo="obrigatorio", veredito="atende", trecho_da_vaga="Python", fatos_do_perfil=["F1"])]
    intern = job("Estágio em Produto", "")
    senior = job("Product Owner Sênior", "")
    assert score(intern, avaliacao(reqs=reqs), rules, TODAY).total > score(senior, avaliacao(reqs=reqs), rules, TODAY).total


def test_weights_sum_to_100(rules):
    assert sum(rules["pesos"].values()) == 100


def test_perfect_match_reaches_excellent(rules):
    reqs = [Requisito(texto="Curso", tipo="obrigatorio", veredito="atende", trecho_da_vaga="x", fatos_do_perfil=["F1"]),
            Requisito(texto="Extra", tipo="diferencial", veredito="atende", trecho_da_vaga="x", fatos_do_perfil=["F1"])]
    sc = score(job("Estágio em Produto", ""), avaliacao(reqs=reqs, sinais=["mentoria", "efetivação"]), rules, TODAY)
    assert sc.total == 100 and sc.classe == "Excelente"


def test_unknown_requirements_cost_points(rules):
    known = [Requisito(texto="Inglês", tipo="obrigatorio", veredito="atende", trecho_da_vaga="x", fatos_do_perfil=["F1"])]
    unknown = [Requisito(texto="Inglês", tipo="obrigatorio", veredito="sem_informacao", trecho_da_vaga="x")]
    j = job("Estágio em Produto", "")
    assert score(j, avaliacao(reqs=known), rules, TODAY).total > score(j, avaliacao(reqs=unknown), rules, TODAY).total


def test_junior_asking_two_years_is_penalized(rules):
    j = job("Analista de Produto Júnior", "")
    assert score(j, avaliacao(anos=2), rules, TODAY).partes["nivel"] < score(j, avaliacao(), rules, TODAY).partes["nivel"]


def test_enforce_evidence_downgrades_claims_without_valid_fact(profile):
    av = avaliacao(reqs=[
        Requisito(texto="SQL", tipo="obrigatorio", veredito="atende", trecho_da_vaga="SQL", fatos_do_perfil=[]),
        Requisito(texto="Power BI", tipo="obrigatorio", veredito="parcial", trecho_da_vaga="BI", fatos_do_perfil=["F99"]),
        Requisito(texto="Curso", tipo="obrigatorio", veredito="atende", trecho_da_vaga="Eng.", fatos_do_perfil=["F1"]),
    ])
    fixed = enforce_evidence(av, profile)
    assert [r.veredito for r in fixed.requisitos] == ["sem_informacao", "sem_informacao", "atende"]


def test_heuristic_never_claims_requirements(profile):
    av = HeuristicEvaluator().evaluate(job("Estágio em Produto", ESTAGIO_PO), profile)
    assert av.requisitos == [] and av.area == "produto_ia"
    assert Nivel.estagio == infer_nivel("Estágio em Produto")


def test_courses_in_progress_and_interests_never_count_as_evidence(profile):
    in_progress = next(f["id"] for f in profile["fatos"] if f["tipo"] == "em_andamento")
    interest = next(f["id"] for f in profile["fatos"] if f["tipo"] == "interesse")
    av = avaliacao(reqs=[
        Requisito(texto="RAG", tipo="obrigatorio", veredito="atende", trecho_da_vaga="RAG", fatos_do_perfil=[in_progress]),
        Requisito(texto="IA", tipo="obrigatorio", veredito="parcial", trecho_da_vaga="IA", fatos_do_perfil=[interest]),
    ])
    assert [r.veredito for r in enforce_evidence(av, profile).requisitos] == ["sem_informacao", "sem_informacao"]
