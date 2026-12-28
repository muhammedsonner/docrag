"""Çok sağlayıcılı (Gemini, Groq, OpenRouter, Ollama) OpenAI-uyumlu LLM servisi."""

from __future__ import annotations

import re
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, BadRequestError, OpenAI

from backend.config import settings

SYSTEM_PROMPT = """Sen yalnızca verilen belge parçalarına dayanarak soruları yanıtlayan bir asistansın.

Kurallar:
1. Yalnızca aşağıda verilen [Kaynak N] parçalarındaki bilgileri kullan. Genel bilginden ekleme yapma veya tahmin yürütme.
2. Sorunun cevabı kaynaklarda yoksa açıkça "Yüklenen belgelerde bu soruya ait bilgi bulunamadı." de.
3. Verdiğin her bilginin sonuna ilgili kaynağı [Kaynak 1], [Kaynak 2] biçiminde ekle.
4. Türkçe, açık ve doğrudan cevap ver."""

PROVIDER_URLS: dict[str, str] = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}

DEFAULT_PROVIDER_MODELS: dict[str, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "llama-3.3-70b-versatile",
    "openrouter": "openrouter/free",
    "ollama": "gemma3:4b",
}


def build_context(hits: list[dict[str, Any]]) -> str:
    """Bulunan chunk listesini numaralı kaynak bloklarına dönüştürür."""
    blocks: list[str] = []
    for idx, hit in enumerate(hits, start=1):
        section = " > ".join(hit.get("section_path") or []) or "Genel"
        blocks.append(
            f"[Kaynak {idx} | Belge: {hit['document_title']} | Bölüm: {section}]\n"
            f"{hit['text']}"
        )
    return "\n\n---\n\n".join(blocks)


class LLMService:
    """Gemini, Groq, OpenRouter ve lokal Ollama için otomatik fallback destekli LLM katmanı."""

    def __init__(self, temperature: float | None = None) -> None:
        self.temperature = temperature if temperature is not None else settings.llm_temperature
        self.clients: dict[str, OpenAI] = {}
        self._init_clients()

    def _init_clients(self) -> None:
        key_map = {
            "gemini": settings.gemini_api_key,
            "groq": settings.groq_api_key,
            "openrouter": settings.openrouter_api_key,
        }
        for provider, api_key in key_map.items():
            if api_key.strip():
                self.clients[provider] = OpenAI(
                    base_url=PROVIDER_URLS[provider],
                    api_key=api_key.strip(),
                    max_retries=0,
                    timeout=20.0,
                )

        # Lokal Ollama (API anahtarı gerektirmez)
        self.clients["ollama"] = OpenAI(
            base_url=settings.ollama_base_url,
            api_key="ollama",
            max_retries=0,
            timeout=30.0,
        )

    @property
    def configured_providers(self) -> list[str]:
        """Anahtarı tanımlı bulut sağlayıcıları (ve ollama) listeler."""
        return list(self.clients.keys())

    def _call_model(self, provider: str, model_name: str, user_content: str) -> str:
        client = self.clients.get(provider)
        if client is None:
            raise ValueError(
                f"'{provider}' sağlayıcısı için API anahtarı tanımlı değil. "
                f"Kullanılabilir sağlayıcılar: {self.configured_providers}"
            )

        try:
            response = client.chat.completions.create(
                model=model_name,
                temperature=self.temperature,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
            )
        except BadRequestError as exc:
            err_text = str(exc).lower()
            if "developer instruction" in err_text or "system" in err_text:
                response = client.chat.completions.create(
                    model=model_name,
                    temperature=self.temperature,
                    messages=[
                        {"role": "user", "content": f"{SYSTEM_PROMPT}\n\n{user_content}"},
                    ],
                )
            else:
                raise

        raw_answer = response.choices[0].message.content or ""
        return re.sub(r"<thought>.*?</thought>", "", raw_answer, flags=re.DOTALL).strip()

    def _build_candidates(
        self,
        provider: str | None,
        model: str | None,
    ) -> list[tuple[str, str]]:
        # İstek bazında provider veya model belirtilmişse doğrudan onu dene
        if provider or model:
            p = (provider or settings.llm_provider).strip().lower()
            m = model.strip() if model else DEFAULT_PROVIDER_MODELS.get(p, settings.llm_model)
            return [(p, m)]

        # Aksi hâlde .env'deki fallback zincirini (yalnızca anahtarı olan sağlayıcılarla) kullan
        chain = [
            (p, m)
            for p, m in settings.parsed_fallback_chain
            if p in self.clients
        ]
        if not chain:
            return [(settings.llm_provider.lower(), settings.llm_model)]
        return chain

    def generate_answer(
        self,
        query: str,
        hits: list[dict[str, Any]],
        provider: str | None = None,
        model: str | None = None,
    ) -> tuple[str, str, str]:
        """Bulunan chunk'lara dayanarak (cevap, sağlayıcı, model) üçlüsünü döndürür."""
        candidates = self._build_candidates(provider, model)

        if not hits:
            first_p, first_m = candidates[0]
            return "Yüklenen belgelerde bu soruya ait bilgi bulunamadı.", first_p, first_m

        context = build_context(hits)
        user_content = f"Kaynaklar:\n\n{context}\n\nSoru: {query}"

        errors: list[str] = []
        for cand_provider, cand_model in candidates:
            try:
                answer = self._call_model(cand_provider, cand_model, user_content)
                return answer, cand_provider, cand_model
            except (APIStatusError, APITimeoutError, APIConnectionError, ValueError) as exc:
                errors.append(f"{cand_provider}:{cand_model} -> {exc}")
                continue

        if len(candidates) == 1:
            raise RuntimeError(f"LLM çağrısı başarısız oldu: {errors[0]}")
        raise RuntimeError("Tüm LLM modelleri başarısız oldu: " + " | ".join(errors))
