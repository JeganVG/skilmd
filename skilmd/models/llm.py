from __future__ import annotations

import os
from typing import Literal

ModelProvider = Literal["openai", "anthropic", "gemini", "groq"]

class LLMClient:
    """Thin abstraction over OpenAI / Anthropic / Gemini APIs."""

    def __init__(self, provider: ModelProvider, model: str, api_key_env: str) -> None:
        self.provider = provider
        self.model = model
        self.api_key = os.getenv(api_key_env)
        if not self.api_key:
            raise EnvironmentError(
                f"API key not found. Set the environment variable: {api_key_env}"
            )

    def complete(self, system: str, user: str, max_tokens: int = 4096) -> str:
        if self.provider == "openai":
            return self._openai(system, user, max_tokens)
        elif self.provider == "anthropic":
            return self._anthropic(system, user, max_tokens)
        elif self.provider == "gemini":
            return self._gemini(system, user, max_tokens)
        elif self.provider == "groq":
            return self._groq(system, user, max_tokens)
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")

    def _openai(self, system: str, user: str, max_tokens: int) -> str:
        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError("Install openai: pip install openai")

        client = OpenAI(api_key=self.api_key)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens,
            temperature=0.1,
        )
        return response.choices[0].message.content or ""

    def _anthropic(self, system: str, user: str, max_tokens: int) -> str:
        try:
            import anthropic
        except ImportError:
            raise ImportError("Install anthropic: pip install anthropic")

        client = anthropic.Anthropic(api_key=self.api_key)
        message = client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return message.content[0].text

    def _gemini(self, system: str, user: str, max_tokens: int) -> str:
        try:
            import google.generativeai as genai
        except ImportError:
            raise ImportError("Install google-generativeai: pip install google-generativeai")

        genai.configure(api_key=self.api_key)
        model = genai.GenerativeModel(
            model_name=self.model,
            system_instruction=system,
            generation_config={"max_output_tokens": max_tokens, "temperature": 0.1},
        )
        response = model.generate_content(user)
        return response.text

    def _groq(self, system: str, user: str, max_tokens: int) -> str:
        try:
            from groq import Groq
        except ImportError:
            raise ImportError("Install groq: pip install groq")

        client = Groq(api_key=self.api_key)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens,
            temperature=0.1,
        )
        return response.choices[0].message.content or ""


def build_client(provider: str, model: str, api_key_env: str) -> LLMClient:
    return LLMClient(provider=provider, model=model, api_key_env=api_key_env)  # type: ignore
