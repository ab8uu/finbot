"""ILlmService on a vLLM server: the SRS fallback (Table 3.13, local serving of an open model).

vLLM speaks the OpenAI chat-completions protocol and enforces a ``json_schema``
response format while decoding. Thinking is switched off for models that
support it: FinBot's prompts are short, and thinking under a JSON grammar is slow.
"""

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
    """One client per process."""

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        client: httpx.AsyncClient | None = None,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        """``base_url`` ends in ``/v1``; ``model`` is the name vLLM serves the model under."""
        super().__init__(base_url, model, options=VLLM_OPTIONS, client=client, sleep=sleep)
