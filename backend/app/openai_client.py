"""Streaming chat calls to the OpenAI API. The key is read from .env and never logged."""
from typing import Iterator

from dotenv import dotenv_values

from app import config


class ApiError(RuntimeError):
    """The API is unreachable, the key is missing or invalid, or the request failed."""


def api_key() -> str | None:
    values = dotenv_values(config.ENV_FILE) if config.ENV_FILE.exists() else {}
    key = (values.get("OPENAI_API_KEY") or "").strip()
    return key or None


def _client():
    from openai import OpenAI
    key = api_key()
    if not key:
        raise ApiError(f"OPENAI_API_KEY is not set. Add it to {config.ENV_FILE.name} in the project folder.")
    return OpenAI(api_key=key, timeout=config.REQUEST_TIMEOUT, max_retries=2)


def _safe(exc: Exception) -> str:
    """Error text for users and logs, without request details that could include the key."""
    import openai
    if isinstance(exc, openai.AuthenticationError):
        return "The OpenAI API key was rejected. Check OPENAI_API_KEY in .env."
    if isinstance(exc, openai.RateLimitError):
        return "OpenAI rate limit or quota reached. Try again later or check your billing."
    if isinstance(exc, openai.NotFoundError):
        return f"Model '{config.OPENAI_MODEL}' is not available for this API key."
    if isinstance(exc, openai.APIConnectionError):
        return "Cannot reach the OpenAI API. Check the internet connection."
    return f"OpenAI request failed ({type(exc).__name__})."


def chat_stream(messages: list[dict], usage: dict | None = None) -> Iterator[str]:
    """Yield text pieces of the reply. If `usage` is a dict, token counts are written to it."""
    import openai
    params = {"model": config.OPENAI_MODEL, "messages": messages, "stream": True,
              "max_completion_tokens": config.MAX_OUTPUT_TOKENS,
              "stream_options": {"include_usage": True}}
    if config.TEMPERATURE is not None:
        params["temperature"] = config.TEMPERATURE
    try:
        for event in _client().chat.completions.create(**params):
            if event.usage is not None and usage is not None:
                usage["input_tokens"] = event.usage.prompt_tokens
                usage["output_tokens"] = event.usage.completion_tokens
            if event.choices and event.choices[0].delta.content:
                yield event.choices[0].delta.content
    except openai.OpenAIError as exc:
        raise ApiError(_safe(exc)) from None


def check_model() -> str | None:
    """None if the key works and the model exists, otherwise an error message.
    Uses the free models endpoint; no tokens are billed."""
    import openai
    try:
        _client().models.retrieve(config.OPENAI_MODEL)
        return None
    except ApiError as exc:
        return str(exc)
    except openai.OpenAIError as exc:
        return _safe(exc)
