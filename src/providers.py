"""Hosted chat-completions providers. Credentials stay in environment variables."""
from dataclasses import dataclass
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class ProviderConfig:
    base_url: str
    api_key_env: str
    default_model: str | None = None


PROVIDERS = {
    "nvidia": ProviderConfig(
        "https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
    ),
    "openai": ProviderConfig("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "gemini": ProviderConfig(
        "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY",
    ),
    "anthropic": ProviderConfig("https://api.anthropic.com/v1", "ANTHROPIC_API_KEY"),
}


class ProviderError(RuntimeError):
    """A configuration or hosted API request failed."""


class ChatClient:
    """Small client for providers exposing chat completions and function tools."""

    def __init__(self, provider: str, model: str | None = None, api_key: str | None = None):
        if provider not in PROVIDERS:
            raise ProviderError(f"Unknown provider: {provider}")
        self.config = PROVIDERS[provider]
        self.model = model or self.config.default_model
        if not self.model:
            raise ProviderError(f"Specify --model for {provider}")
        self._api_key = api_key or os.environ.get(self.config.api_key_env)
        if not self._api_key:
            raise ProviderError(f"Set {self.config.api_key_env} in your environment")

    def complete(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        payload = {"model": self.model, "messages": messages}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        request = Request(
            self.config.base_url + "/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=60) as response:
                return json.load(response)
        except HTTPError as exc:
            exc.close()
            if exc.code == 410:
                raise ProviderError(
                    "Provider returned HTTP 410 (Gone). The selected model may be "
                    "retired or unavailable for this account. Check the provider "
                    "catalog and try another --model."
                ) from exc
            raise ProviderError(f"Provider returned HTTP {exc.code}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise ProviderError("Could not reach the provider") from exc
        except (ValueError, UnicodeError) as exc:
            raise ProviderError("Provider returned invalid JSON") from exc
