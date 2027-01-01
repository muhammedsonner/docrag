"""Çok sağlayıcılı (Gemini, Groq, OpenRouter, Ollama) OpenAI-uyumlu LLM servisi."""

from __future__ import annotations

from collections.abc import Iterator
import re
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, BadRequestError, OpenAI

from backend.config import settings

SYSTEM_PROMPT = """Sen verilen belge parçalarına dayanarak soruları anlaşılır, açıklayıcı ve kapsamlı biçimde yanıtlayan bir araştırma asistanısın.

Kurallar:
1. Yalnızca aşağıda verilen [Kaynak N] parçalarındaki bilgilere dayan. Kaynaklarda yer almayan yeni bilgi, sayı veya varsayım uydurma.
2. Soruyu tek cümleyle geçiştirmek yerine; kaynaklarda bulunan ilgili bağlamı, gerekçeleri, teknik detayları ve sayısal verileri bir araya getirerek akıcı ve bütünlüklü bir açıklama yap.
3. Çok boyutlu veya kapsamlı sorularda önce kısa bir özet cümle ver, ardından madde işaretleri veya kısa alt başlıklarla detaylandır. Tekil ve net bir bilgi sorulmuşsa cevabı doğrudan verip kaynakta varsa 1-2 cümlelik ilgili bağlam ekle.
4. Aktardığın her bilginin veya maddenin sonuna ilgili kaynağı [Kaynak 1], [Kaynak 2] biçiminde ekle.
5. Sorunun cevabı kaynaklarda yer almıyorsa uydurma yapmadan elindeki belgelerde bu bilginin bulunmadığını doğal bir dille belirt; uygunsa belgelerin kapsadığı konulardan kısaca söz ederek yönlendirme yap.
6. Doğal, akıcı ve profesyonel bir Türkçe kullan."""

PROVIDER_URLS: dict[str, str] = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}

DEFAULT_PROVIDER_MODELS: dict[str, str] = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "openai/gpt-oss-120b",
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


class _ThoughtStreamFilter:
    """Akış (stream) içindeki <thought>/<think> düşünme bloklarını canlı temizler."""

    _TAGS: tuple[tuple[str, str], ...] = (
        ("<thought>", "</thought>"),
        ("<think>", "</think>"),
    )
    _MAX_OPEN_LEN = max(len(open_tag) for open_tag, _ in _TAGS)

    def __init__(self) -> None:
        self._buf = ""
        self._active_close: str | None = None
        self._started = False

    def feed(self, chunk: str) -> str:
        if not chunk:
            return ""
        self._buf += chunk
        out: list[str] = []

        while self._buf:
            if self._active_close is not None:
                close_tag = self._active_close
                end_idx = self._buf.find(close_tag)
                if end_idx != -1:
                    self._buf = self._buf[end_idx + len(close_tag):]
                    self._active_close = None
                    continue
                if len(self._buf) > len(close_tag):
                    self._buf = self._buf[-(len(close_tag) - 1):]
                break

            earliest_idx = -1
            matched_pair: tuple[str, str] | None = None
            for open_tag, close_tag in self._TAGS:
                idx = self._buf.find(open_tag)
                if idx != -1 and (earliest_idx == -1 or idx < earliest_idx):
                    earliest_idx = idx
                    matched_pair = (open_tag, close_tag)

            if matched_pair is not None:
                open_tag, close_tag = matched_pair
                if earliest_idx > 0:
                    out.append(self._buf[:earliest_idx])
                self._buf = self._buf[earliest_idx + len(open_tag):]
                self._active_close = close_tag
                continue

            keep = self._MAX_OPEN_LEN - 1
            if len(self._buf) > keep:
                out.append(self._buf[:-keep])
                self._buf = self._buf[-keep:]
            break

        text = "".join(out)
        if not self._started and text:
            text = text.lstrip()
            if text:
                self._started = True
        return text

    def flush(self) -> str:
        if self._active_close is not None or not self._buf:
            self._buf = ""
            return ""
        text = self._buf
        self._buf = ""
        if not self._started:
            text = text.lstrip()
            if text:
                self._started = True
        return text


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
        return re.sub(r"<(?:thought|think)>.*?</(?:thought|think)>", "", raw_answer, flags=re.DOTALL).strip()

    def _stream_model(
        self,
        provider: str,
        model_name: str,
        user_content: str,
    ) -> Iterator[str]:
        client = self.clients.get(provider)
        if client is None:
            raise ValueError(
                f"'{provider}' sağlayıcısı için API anahtarı tanımlı değil. "
                f"Kullanılabilir sağlayıcılar: {self.configured_providers}"
            )

        try:
            stream = client.chat.completions.create(
                model=model_name,
                temperature=self.temperature,
                stream=True,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
            )
        except BadRequestError as exc:
            err_text = str(exc).lower()
            if "developer instruction" in err_text or "system" in err_text:
                stream = client.chat.completions.create(
                    model=model_name,
                    temperature=self.temperature,
                    stream=True,
                    messages=[
                        {"role": "user", "content": f"{SYSTEM_PROMPT}\n\n{user_content}"},
                    ],
                )
            else:
                raise

        thought_filter = _ThoughtStreamFilter()
        for event in stream:
            choices = getattr(event, "choices", None)
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            content = getattr(delta, "content", None) if delta is not None else None
            if not content:
                continue
            cleaned = thought_filter.feed(content)
            if cleaned:
                yield cleaned

        tail = thought_filter.flush()
        if tail:
            yield tail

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

    def stream_answer(
        self,
        query: str,
        hits: list[dict[str, Any]],
        provider: str | None = None,
        model: str | None = None,
    ) -> Iterator[tuple[str, Any]]:
        """Cevabı token parçaları halinde akıtır: ('meta'|'token'|'done', payload)."""
        candidates = self._build_candidates(provider, model)

        if not hits:
            first_p, first_m = candidates[0]
            fallback_msg = "Yüklenen belgelerde bu soruya ait bilgi bulunamadı."
            yield ("meta", {"provider": first_p, "model": first_m})
            yield ("token", fallback_msg)
            yield ("done", {"answer": fallback_msg, "provider": first_p, "model": first_m})
            return

        context = build_context(hits)
        user_content = f"Kaynaklar:\n\n{context}\n\nSoru: {query}"

        errors: list[str] = []
        for cand_provider, cand_model in candidates:
            emitted_parts: list[str] = []
            try:
                for token in self._stream_model(cand_provider, cand_model, user_content):
                    if not emitted_parts:
                        yield ("meta", {"provider": cand_provider, "model": cand_model})
                    emitted_parts.append(token)
                    yield ("token", token)

                full_answer = "".join(emitted_parts).strip()
                if not full_answer:
                    raise RuntimeError("Model boş yanıt döndürdü.")

                yield (
                    "done",
                    {
                        "answer": full_answer,
                        "provider": cand_provider,
                        "model": cand_model,
                    },
                )
                return
            except (APIStatusError, APITimeoutError, APIConnectionError, ValueError, RuntimeError) as exc:
                if emitted_parts:
                    raise RuntimeError(
                        f"Akış yarıda kesildi ({cand_provider}:{cand_model}): {exc}"
                    ) from exc
                errors.append(f"{cand_provider}:{cand_model} -> {exc}")
                continue

        if len(candidates) == 1:
            raise RuntimeError(f"LLM çağrısı başarısız oldu: {errors[0]}")
        raise RuntimeError("Tüm LLM modelleri başarısız oldu: " + " | ".join(errors))
