"""LLM provider interface used by all Acme AI features."""

import base64
import os
from collections.abc import Iterable

from dotenv import load_dotenv
from groq import APIError, Groq

load_dotenv()

MODELS = {
    "fast": "openai/gpt-oss-20b",
    "strong": "openai/gpt-oss-120b",
    "local": "local",
    "vision": "qwen/qwen3.8-27b",
}


class LLMError(RuntimeError):
    """Raised when an LLM provider request fails."""


def is_available(model: str) -> bool:
    return model != "local" and bool(os.getenv("GROQ_API_KEY"))


def image_message(prompt: str, image_bytes: bytes) -> dict:
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return {
        "role": "user",
        "content": [
            {"type": "text", "text": prompt},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{encoded}"},
            },
        ],
    }


def chat(
    messages: Iterable[dict],
    model: str,
    temperature: float = 0.0,
    max_tokens: int | None = None,
) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise LLMError("no model API key set")
    model_id = MODELS.get(model, model)
    if model_id == "local":
        raise LLMError("local model is not configured")
    try:
        response = Groq(api_key=api_key).chat.completions.create(
            messages=list(messages),
            model=model_id,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    except APIError as error:
        raise LLMError(str(error)) from error
    content = response.choices[0].message.content
    if content is None:
        raise LLMError("Groq returned an empty chat response")
    return content


def chat_with_failover(
    messages: Iterable[dict],
    models: Iterable[str],
    temperature: float = 0.0,
    max_tokens: int | None = None,
) -> tuple[str, str]:
    errors = []
    for model in models:
        if not is_available(model):
            continue
        try:
            return (
                chat(
                    messages,
                    model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                ),
                model,
            )
        except LLMError as error:
            errors.append(f"{model}: {error}")
    detail = "; ".join(errors) if errors else "no model API key set"
    raise LLMError(detail)


def stream_chat(
    messages: Iterable[dict],
    model: str,
    temperature: float = 0.0,
    max_tokens: int | None = None,
) -> Iterable[str]:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise LLMError("no model API key set")
    model_id = MODELS.get(model, model)
    if model_id == "local":
        raise LLMError("local model is not configured")
    try:
        response = Groq(api_key=api_key).chat.completions.create(
            messages=list(messages),
            model=model_id,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    except APIError as error:
        raise LLMError(str(error)) from error
