"""Cliente do GitHub Models: IA gratuita (com limite diário) para quem roda no GitHub Actions.

O GITHUB_TOKEN que o próprio Actions cria já dá acesso, desde que o workflow peça a
permissão `models: read`. Não há chave para criar nem cartão de crédito.
Endpoint compatível com o formato de chat da OpenAI.
"""

from __future__ import annotations

import json
import re
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

ENDPOINT = "https://models.github.ai/inference/chat/completions"
T = TypeVar("T", bound=BaseModel)
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.S)


class GitHubModels:
    def __init__(self, token: str, model: str, timeout: float = 90.0, client: httpx.Client | None = None):
        self.token = token
        self.model = model
        self.client = client or httpx.Client(timeout=timeout)

    def parse(self, system: str, user: str, schema: type[T], max_tokens: int = 3000) -> T:
        """Pede JSON no formato do modelo Pydantic e valida. Tenta de novo uma vez se vier inválido."""
        shape = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": f"{user}\n\nResponda apenas com um objeto JSON válido neste esquema:\n{shape}"},
        ]
        last_error = ""
        for _ in range(2):
            if last_error:
                messages.append({"role": "user", "content": f"O JSON anterior era inválido ({last_error}). Envie só o JSON corrigido."})
            resp = self.client.post(
                ENDPOINT,
                headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
                json={"model": self.model, "messages": messages, "temperature": 0.2, "max_tokens": max_tokens,
                      "response_format": {"type": "json_object"}},
            )
            if resp.status_code == 429:
                raise RuntimeError("Limite diário gratuito do GitHub Models atingido; o restante fica para amanhã.")
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"] or ""
            try:
                return schema.model_validate_json(_FENCE.sub("", content.strip()))
            except ValidationError as exc:
                last_error = str(exc.errors()[:3])[:400]
                messages.append({"role": "assistant", "content": content})
        raise ValueError(f"A IA não devolveu JSON válido: {last_error}")
