from datetime import date

from app.models import Job, Modalidade, Nivel
from app.pipeline import filters
from app.pipeline.normalize import infer_nivel
from tests.conftest import TODAY


def job(**kw) -> Job:
    base = dict(source="greenhouse", company="Exemplo", board="exemplo", external_id="1",
                title="Estágio em Produto", url="https://x.test/1", location="Remoto",
                modalidade=Modalidade.remoto, nivel=Nivel.estagio, description="", published=TODAY)
    base.update(kw)
    return Job(**base)


def test_keeps_remote_internship_in_area(rules, profile):
    assert filters.evaluate(job(), rules, profile, TODAY).keep


def test_drops_senior_by_title(rules, profile):
    j = job(title="Senior Product Owner", nivel=infer_nivel("Senior Product Owner"))
    d = filters.evaluate(j, rules, profile, TODAY)
    assert not d.keep and any("nível" in r for r in d.reasons)


def test_drops_pleno_even_without_detected_level(rules, profile):
    d = filters.evaluate(job(title="Analista de Dados Pleno", nivel=Nivel.desconhecido), rules, profile, TODAY)
    assert not d.keep


def test_product_manager_without_seniority_is_not_dropped(rules, profile):
    d = filters.evaluate(job(title="Product Manager", nivel=Nivel.desconhecido), rules, profile, TODAY)
    assert d.keep


def test_drops_out_of_area(rules, profile):
    d = filters.evaluate(job(title="Estágio em Marketing"), rules, profile, TODAY)
    assert not d.keep and "área" in d.reasons[0]


def test_drops_years_of_experience(rules, profile):
    d = filters.evaluate(job(description="Requisitos: 3 anos de experiência com produto."), rules, profile, TODAY)
    assert not d.keep


def test_drops_hybrid_outside_region_keeps_goiania(rules, profile):
    sp = job(location="São Paulo, SP", modalidade=Modalidade.hibrido)
    go = job(location="Goiânia, GO", modalidade=Modalidade.hibrido)
    assert not filters.evaluate(sp, rules, profile, TODAY).keep
    assert filters.evaluate(go, rules, profile, TODAY).keep


def test_drops_remote_restricted_to_other_country(rules, profile):
    d = filters.evaluate(job(location="Lisboa (PT)", description="Somente residentes em Portugal."), rules, profile, TODAY)
    assert not d.keep


def test_drops_old_posting_unless_deadline_open(rules, profile):
    old = job(published=date(2026, 9, 1))
    assert not filters.evaluate(old, rules, profile, TODAY).keep
    assert filters.evaluate(old.model_copy(update={"deadline": date(2026, 12, 20)}), rules, profile, TODAY).keep


def test_graduation_window_parsing():
    assert filters.graduation_window("Formatura prevista entre jul/2027 e dez/2028") == (date(2027, 7, 1), date(2028, 12, 1))
    assert filters.graduation_window(
        "formação prevista entre o 1º semestre de 2028 e o 1º semestre de 2029") == (date(2028, 1, 1), date(2029, 6, 1))
    assert filters.graduation_window("Conclusão entre 06/2027 e 12/2028") == (date(2027, 6, 1), date(2028, 12, 1))
    assert filters.graduation_window("Sem janela informada") is None


def test_unknown_graduation_only_flags(rules, profile):
    p = {**profile, "formacao": {**profile["formacao"], "previsao_formatura": ""}}
    d = filters.evaluate(job(description="Formatura entre jul/2027 e dez/2028."), rules, p, TODAY)
    assert d.keep and any("previsão não informada" in f for f in d.flags)


def test_known_graduation_outside_window_drops(rules, profile):
    p = {**profile, "formacao": {**profile["formacao"], "previsao_formatura": "2029-12"}}
    d = filters.evaluate(job(description="Formatura entre jul/2027 e dez/2028."), rules, p, TODAY)
    assert not d.keep


def test_years_about_the_company_are_ignored():
    assert filters.years_required("Somos uma empresa com mais de 30 anos de experiência no mercado.") is None
    assert filters.years_required("Há 12 anos de experiência no mercado, a empresa lidera o setor.") is None
    assert filters.years_required("Requisitos: 3 anos de experiência com produto.") == 3
    assert filters.years_required("Experiência: 40 anos de experiência em tudo") is None


def test_master_and_architect_titles_are_senior(rules, profile):
    for title in ("AI Engineer Master", "Arquiteto de Software", "Product Expert"):
        assert not filters.evaluate(job(title=title, nivel=infer_nivel(title)), rules, profile, TODAY).keep, title


def test_seniority_hashtag_in_description_drops_non_intern(rules, profile):
    # Caso real (CI&T, 11/12): título "AI Orchestrator" sem nível, descrição com "#MidSenior".
    j = job(title="AI Orchestrator", nivel=Nivel.desconhecido, description="Remote, Brazil. #MidSenior #LI-Remote")
    d = filters.evaluate(j, rules, profile, TODAY)
    assert not d.keep and any("#midsenior" in r for r in d.reasons)


def test_seniority_hashtag_does_not_drop_internship(rules, profile):
    j = job(description="Programa de estágio. Mentoria com time #Senior.")
    assert filters.evaluate(j, rules, profile, TODAY).keep


def test_plain_word_senior_in_description_is_not_a_tag(rules, profile):
    j = job(title="Analista de Produto", nivel=Nivel.desconhecido, description="Você vai trabalhar com pessoas senior.")
    assert filters.seniority_tag(j.description) is None
