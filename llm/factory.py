"""Single place that builds chat models, for any configured provider (AI-05).

Providers (LLM_PROVIDER / LLM_FALLBACK_PROVIDER):
* "groq"    - ChatGroq, needs GROQ_API_KEY.
* "bedrock" - AWS Bedrock Converse API (Anthropic, Llama, Mistral, Nova, ... on
              Bedrock). Credentials come from the standard AWS chain: an IAM role
              in production (no long-lived keys in the app), AWS_PROFILE or
              AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY locally. Needs AWS_REGION.

The primary and fallback can be different providers (e.g. Groq primary with a
Bedrock fallback), so an outage or quota problem at one vendor does not take the
product down. Provider SDKs are imported lazily, so a Groq-only deployment never
imports boto3 and vice versa.

Every model is instrumented with token/latency logging (OBS-03).
"""

from __future__ import annotations

from collections.abc import Callable

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import Runnable

from config import get_settings
from utils.observability import UsageLoggingHandler


def _build_groq(
    model: str, *, json_mode: bool, temperature: float, max_tokens: int, streaming: bool, callbacks: list
) -> BaseChatModel:
    from langchain_groq import ChatGroq

    extra = {"model_kwargs": {"response_format": {"type": "json_object"}}} if json_mode else {}
    return ChatGroq(
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        api_key=get_settings().groq_api_key,
        streaming=streaming,
        max_retries=2,
        timeout=90,
        callbacks=callbacks,
        **extra,
    )


def _build_bedrock(
    model: str, *, json_mode: bool, temperature: float, max_tokens: int, streaming: bool, callbacks: list
) -> BaseChatModel:
    from botocore.config import Config
    from langchain_aws import ChatBedrockConverse

    # The Converse API has no provider-neutral "JSON mode"; structured outputs rely on
    # the prompt plus schema validation and one corrective retry in llm.generator.
    del json_mode, streaming  # .stream() uses ConverseStream automatically
    return ChatBedrockConverse(
        model_id=model,
        region_name=get_settings().aws_region,
        temperature=temperature,
        max_tokens=max_tokens,
        callbacks=callbacks,
        config=Config(retries={"max_attempts": 3, "mode": "adaptive"}, read_timeout=90, connect_timeout=10),
    )


BUILDERS: dict[str, Callable[..., BaseChatModel]] = {
    "groq": _build_groq,
    "bedrock": _build_bedrock,
}


def _build(provider: str, model: str, *, purpose: str, **kwargs) -> BaseChatModel:
    try:
        builder = BUILDERS[provider]
    except KeyError as exc:
        raise ValueError(f"Unknown LLM provider {provider!r}") from exc
    return builder(model, callbacks=[UsageLoggingHandler(f"{purpose}:{provider}")], **kwargs)


def chat_model(
    *,
    purpose: str,
    json_mode: bool = False,
    temperature: float = 0.3,
    max_tokens: int = 3000,
    streaming: bool = False,
) -> Runnable:
    settings = get_settings()
    kwargs = dict(
        purpose=purpose, json_mode=json_mode, temperature=temperature, max_tokens=max_tokens, streaming=streaming
    )
    primary = _build(settings.llm_provider, settings.llm_model, **kwargs)
    fallback = (settings.llm_fallback_provider, settings.llm_fallback_model)
    if settings.llm_fallback_model and fallback != (settings.llm_provider, settings.llm_model):
        return primary.with_fallbacks([_build(*fallback, **kwargs)])
    return primary
