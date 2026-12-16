"""
Provider-Agnostic LLM Client.

Supports Ollama, OpenAI-compatible APIs, and Gemini with retries,
timeouts, fallback mechanisms, and Pydantic structured output support.
"""

import time
from typing import Any, TypeVar

import requests
from pydantic import BaseModel

from config.settings import settings
from llm.schemas import AssignmentAnalysis

T = TypeVar("T", bound=BaseModel)

MAX_RETRIES = 3
RETRY_DELAY = 2
TIMEOUT = 180


def _call_ollama(messages: list, response_format=None, temperature: float = 0.2) -> str:
    import ollama
    client = ollama.Client(
        host=settings.ollama_host,
        timeout=TIMEOUT,
    )
    response = client.chat(
        model=settings.llm_model,
        messages=messages,
        format=response_format,
        options={
            "temperature": temperature,
        },
    )
    return response["message"]["content"]


def _call_openai_compatible(
    messages: list,
    response_format=None,
    temperature: float = 0.2,
    base_url: str | None = None,
) -> str:
    resolved_base = (base_url or settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
    url = (
        resolved_base
        if resolved_base.endswith("/chat/completions")
        else f"{resolved_base}/chat/completions"
    )
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": temperature,
    }
    if response_format:
        payload["response_format"] = {"type": "json_object"}

    response = requests.post(url, json=payload, headers=headers, timeout=TIMEOUT)
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def ask_llm(prompt: str, *, system: str | None = None, temperature: float = 0.2) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    last_error = None
    provider = settings.llm_provider.lower()

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            if provider == "ollama":
                return _call_ollama(messages, temperature=temperature)
            elif provider in ("openai", "gemini", "nim"):
                return _call_openai_compatible(
                    messages,
                    temperature=temperature,
                    base_url=settings.llm_base_url,
                )
            else:
                return _call_ollama(messages, temperature=temperature)
        except Exception as error:  # noqa: BLE001
            last_error = error
            print(f"[llm] Request failed (attempt {attempt}/{MAX_RETRIES}) with provider {provider}: {error}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY * attempt)

    if provider != "ollama" and settings.llm_fallback_ollama:
        print("[llm] Falling back to Ollama provider...")
        try:
            return _call_ollama(messages, temperature=temperature)
        except Exception as fallback_error:
            raise RuntimeError("LLM request failed across primary and Ollama fallback.") from fallback_error

    raise RuntimeError(f"LLM request failed after {MAX_RETRIES} attempts.") from last_error


def ask_llm_json(prompt: str, *, schema=None, system: str | None = None, temperature: float = 0.0) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    last_error = None
    provider = settings.llm_provider.lower()

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            if provider == "ollama":
                fmt = schema if schema is not None else "json"
                return _call_ollama(messages, response_format=fmt, temperature=temperature)
            elif provider in ("openai", "gemini", "nim"):
                return _call_openai_compatible(
                    messages,
                    response_format=schema,
                    temperature=temperature,
                    base_url=settings.llm_base_url,
                )
            else:
                return _call_ollama(messages, response_format=schema if schema is not None else "json", temperature=temperature)
        except Exception as error:  # noqa: BLE001
            last_error = error
            print(f"[llm] JSON request failed (attempt {attempt}/{MAX_RETRIES}): {error}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY * attempt)

    if provider != "ollama" and settings.llm_fallback_ollama:
        print("[llm] Falling back to Ollama provider for JSON request...")
        try:
            fmt = schema if schema is not None else "json"
            return _call_ollama(messages, response_format=fmt, temperature=temperature)
        except Exception as fallback_error:
            raise RuntimeError("LLM JSON request failed across primary and Ollama fallback.") from fallback_error

    raise RuntimeError(f"LLM JSON request failed after {MAX_RETRIES} attempts.") from last_error


def analyze_with_llm(prompt: str) -> AssignmentAnalysis:
    schema = AssignmentAnalysis.model_json_schema()
    system_prompt = "You are an expert AI assignment parser. Return valid JSON matching the provided schema."
    raw_response = ask_llm_json(prompt, schema=schema, system=system_prompt, temperature=0.0)
    return AssignmentAnalysis.model_validate_json(raw_response)


# Backwards compatibility aliases
ask_qwen = ask_llm
ask_qwen_json = ask_llm_json
