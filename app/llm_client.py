import json
import os
from dataclasses import dataclass

import httpx

GROQ_URL = "https://api.groq.com/openai/v1"


class LLMError(Exception):
    """Error with a message that is safe to show to the user (no stack trace, no secrets)."""


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    base_url: str
    model: str
    api_key: str


def load_config(env=None):
    env = os.environ if env is None else env
    provider = env.get("LLM_PROVIDER", "local").lower()
    if provider == "local":
        return LLMConfig(
            "local",
            env.get("LLM_BASE_URL") or "http://llm:8081/v1",
            env.get("LLM_MODEL") or "qwen3-4b-instruct-2507",
            "",
        )
    if provider == "groq":
        key, model = env.get("GROQ_API_KEY", ""), env.get("LLM_MODEL", "")
        if not key or not model:
            raise LLMError("Groq needs GROQ_API_KEY and LLM_MODEL in the environment.")
        return LLMConfig("groq", env.get("GROQ_BASE_URL") or GROQ_URL, model, key)
    raise LLMError(f"Unknown LLM_PROVIDER '{provider}'. Use 'local' or 'groq'.")


def stream_chat(config, messages, max_tokens=500, temperature=0.2, transport=None):
    """Yield the answer text piece by piece from an OpenAI-compatible /chat/completions endpoint."""
    headers = {"Authorization": f"Bearer {config.api_key}"} if config.api_key else {}
    body = {
        "model": config.model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": True,
    }
    timeout = httpx.Timeout(10.0, read=300.0)
    try:
        with httpx.Client(transport=transport, timeout=timeout) as client:
            with client.stream(
                "POST", f"{config.base_url}/chat/completions", json=body, headers=headers
            ) as response:
                if response.status_code != 200:
                    raise LLMError(f"The language model returned an error (HTTP {response.status_code}).")
                for line in response.iter_lines():
                    if not line.startswith("data: "):
                        continue
                    data = line[len("data: "):]
                    if data == "[DONE]":
                        break
                    choices = json.loads(data).get("choices") or []
                    delta = choices[0].get("delta", {}).get("content") if choices else None
                    if delta:
                        yield delta
    except httpx.ConnectError:
        raise LLMError("Cannot reach the language model. Is the llm service running?") from None
    except httpx.TimeoutException:
        raise LLMError("The language model took too long to answer.") from None


def complete(config, messages, **kwargs):
    return "".join(stream_chat(config, messages, **kwargs))
