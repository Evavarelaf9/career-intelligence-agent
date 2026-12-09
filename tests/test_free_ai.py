"""IA gratuita pelo GitHub Models: cliente, ordem de escolha e prompt que cabe no limite."""

import json

import httpx
import pytest
import respx

from app.config import load_yaml
from app.llm import ENDPOINT, GitHubModels
from app.models import Job
from app.resume.tailor import build_prompt
from app.scoring.evaluator import AnthropicEvaluator, GitHubModelsEvaluator, HeuristicEvaluator, make_evaluator
from app.scoring.schema import Avaliacao


def _reply(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


@respx.mock
def test_parses_json_and_sends_token():
    good = Avaliacao(area="produto_ia", resumo="ok").model_dump_json()
    route = respx.post(ENDPOINT).mock(return_value=_reply(f"```json\n{good}\n```"))
    out = GitHubModels("tok", "openai/gpt-4.1-mini").parse("sys", "user", Avaliacao)
    assert out.area == "produto_ia"
    sent = json.loads(route.calls[0].request.content)
    assert route.calls[0].request.headers["Authorization"] == "Bearer tok"
    assert sent["response_format"] == {"type": "json_object"} and sent["model"] == "openai/gpt-4.1-mini"


@respx.mock
def test_retries_once_on_invalid_json():
    good = Avaliacao(area="outra", resumo="ok").model_dump_json()
    route = respx.post(ENDPOINT).mock(side_effect=[_reply('{"area": "inexistente"}'), _reply(good)])
    assert GitHubModels("tok", "m").parse("s", "u", Avaliacao).area == "outra"
    assert route.call_count == 2


@respx.mock
def test_rate_limit_message_is_clear():
    respx.post(ENDPOINT).mock(return_value=httpx.Response(429))
    with pytest.raises(RuntimeError, match="Limite diário gratuito"):
        GitHubModels("tok", "m").parse("s", "u", Avaliacao)


def test_evaluator_order_paid_then_free_then_heuristic(tmp_path):
    assert isinstance(make_evaluator(None, "x", None, None), HeuristicEvaluator)
    free = make_evaluator(None, "x", tmp_path / "c.json", "gh-token")
    assert isinstance(free, GitHubModelsEvaluator) and free.evidence_based
    assert type(make_evaluator("sk-ant", "claude-sonnet-5-5", None, "gh-token")) is AnthropicEvaluator


def test_compact_resume_prompt_fits_free_input_limit():
    profile, base = load_yaml("profile.yaml"), load_yaml("resume_base.yaml")
    job = Job(source="x", company="X", board="x", external_id="1", title="Estágio", url="https://x.test", description="a " * 20000)
    prompt = build_prompt(job, profile, base, "pt", compact=True)
    assert len(prompt) / 3.5 < 7000  # estimativa conservadora de tokens; o limite gratuito é de cerca de 8 mil
