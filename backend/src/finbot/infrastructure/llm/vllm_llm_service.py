from __future__ import annotations

import asyncio

import httpx

from finbot.infrastructure.llm.openai_compatible_llm_service import (
    EndpointOptions,
    OpenAiCompatibleLlmService,
    Sleep,
)

VLLM_OPTIONS = EndpointOptions(extra_body={"chat_template_kwargs": {"enable_thinking": False}})


class VllmLlmService(OpenAiCompatibleLlmService):
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        client: httpx.AsyncClient | None = None,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        super().__init__(base_url, model, options=VLLM_OPTIONS, client=client, sleep=sleep)
