# app/services/llm_service.py
from __future__ import annotations
import json
import httpx
from datetime import datetime, timezone
from app.core.config import LLM_API_KEY, LLM_API_BASE_URL, LLM_MODEL_NAME

class LLMError(Exception):
    pass

class LLMService:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, model: str | None = None):
        self.api_key = api_key or LLM_API_KEY
        self.base_url = base_url or LLM_API_BASE_URL
        self.model = model or LLM_MODEL_NAME
        if not self.api_key:
            raise LLMError("LLM_API_KEY missing")

    async def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """
        OpenAI Chat Completions compatible istek.
        """
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
        }

        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(url, headers=headers, json=payload)
            if r.status_code >= 400:
                raise LLMError(f"LLM HTTP {r.status_code}: {r.text}")
            try:
                data = r.json()
            except ValueError as exc:
                raise LLMError(f"LLM response JSON parse failed: {exc}") from exc
            try:
                return data["choices"][0]["message"]["content"]
            except Exception as e:
                raise LLMError(f"LLM parse error: {e}")

    @staticmethod
    def now_iso():
        return datetime.now(timezone.utc).isoformat()
