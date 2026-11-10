"""Language models FinBot can be evaluated on, through one OpenAI-compatible connector.

Each provider is a base URL, the environment variable holding its key, and
the protocol quirks ``EndpointOptions`` names. A model is chosen per run
(``--model``), because providers rename models often; ``list_models`` prints
what a key can reach today. Keys live in the root ``.env`` only.

Gemini keeps its own connector (``GeminiLlmService``) and is the baseline.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

from finbot.infrastructure.llm.openai_compatible_llm_service import (
    EndpointOptions,
    JsonMode,
    OpenAiCompatibleLlmService,
)


@dataclass(frozen=True, slots=True)
class Provider:
    """One OpenAI-compatible endpoint."""

    base_url: str
    key_variable: str
    options: EndpointOptions
    free: bool


PROVIDERS: dict[str, Provider] = {
    "groq": Provider(
        "https://api.groq.com/openai/v1", "FINBOT_GROQ_API_KEY", EndpointOptions(), free=True
    ),
    "cerebras": Provider(
        "https://api.cerebras.ai/v1", "FINBOT_CEREBRAS_API_KEY", EndpointOptions(), free=True
    ),
    "openrouter": Provider(
        "https://openrouter.ai/api/v1", "FINBOT_OPENROUTER_API_KEY", EndpointOptions(), free=True
    ),
    "qwen": Provider(
        "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "FINBOT_QWEN_API_KEY",
        EndpointOptions(json_mode=JsonMode.OBJECT, extra_body={"enable_thinking": False}),
        free=True,
    ),
    "openai": Provider(
        "https://api.openai.com/v1",
        "FINBOT_OPENAI_API_KEY",
        EndpointOptions(max_tokens_field="max_completion_tokens", send_temperature=False),
        free=False,
    ),
    "anthropic": Provider(
        "https://api.anthropic.com/v1",
        "FINBOT_ANTHROPIC_API_KEY",
        EndpointOptions(strict_schema=True, send_temperature=False),
        free=False,
    ),
}


def key_for(provider: Provider) -> str:
    """The provider's key from the environment, or a clear error naming the variable."""
    key = os.environ.get(provider.key_variable, "").strip()
    if not key:
        raise SystemExit(f"set {provider.key_variable} in .env first")
    return key


def connector(name: str, model: str) -> OpenAiCompatibleLlmService:
    """The connector for one provider and model."""
    provider = PROVIDERS[name]
    return OpenAiCompatibleLlmService(
        provider.base_url, model, api_key=key_for(provider), options=provider.options
    )


def list_models(name: str) -> list[str]:
    """The model ids the provider's key can reach."""
    provider = PROVIDERS[name]
    response = httpx.get(
        f"{provider.base_url}/models",
        headers={"Authorization": f"Bearer {key_for(provider)}"},
        timeout=30,
    )
    response.raise_for_status()
    return sorted(item["id"] for item in response.json().get("data", []))


if __name__ == "__main__":
    import sys

    for provider_name in sys.argv[1:] or list(PROVIDERS):
        try:
            sys.stdout.write(f"{provider_name}: {', '.join(list_models(provider_name))}\n")
        except (SystemExit, httpx.HTTPError) as error:
            sys.stdout.write(f"{provider_name}: {error}\n")
