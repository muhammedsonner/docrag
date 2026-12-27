"""OpenAI-uyumlu esnek LLM cevap üretimi (Gemini/Gemma API, Ollama, OpenAI vb.)"""

from __future__ import annotations
from torch.backends import flags
from typing import Any
from openai import BadRequestError, OpenAI
from src.config import settings
import re


SYSTEM_PROMPT = """
Use the following pieces of context to answer the users question.

Rules:
1. Use only the information provided in the [Kaynak N] excerpts below. Do not add information from your general knowledge or make assumptions.
2. If the answer to a question is not available in the sources, explicitly state: "No information regarding this question was found in the uploaded documents."
3. Add the relevant source reference at the end of every piece of information you provide, using the format [Source 1], [Source 2], etc.
4. Respond in Turkish, using clear and direct language.
"""

def build_context(hits: list[dict[str, Any]]) -> str:
  """Bulunan chunk listesini numaralı kaynak bloklarına dönüştürür."""
  
  blocks: list[str] = []

  for idx, hit in enumerate(hits, start=1):
    section = " > ".join(hit.get("section_path") or []) or "Genel"
    blocks.append(f"[Kaynak {idx} | Belge: {hit['document_title']} | Bölüm: {section}]\n{hit['text']}")

  return "\n\n --- \n\n".join(blocks)


class LLMService:
  """Herhangi bir OpenAI-uyumlu sağlayıcıdan (Gemini/Gemmaa, Ollama, OpenAI) cevap üretir."""

  def __init__(
      self, 
      base_url: str | None = None, 
      api_key: str | None = None,
      model: str | None = None,
      temperature: float | None = None
    ) -> None:

    self.base_url = base_url or settings.llm_base_url
    self.api_key = api_key if api_key is not None else settings.llm_api_key
    self.model = model or settings.llm_model
    self.temperature = temperature if temperature is not None else settings.llm_temperature

    self.client = OpenAI(base_url= self.base_url, api_key=self.api_key or "not-needed")

  def generate_answer(
      self,
      query: str,
      hits: list[dict[str, Any]],
      model: str | None = None
  ) -> tuple[str, str]:

    """Bulunan chunk'lara dayanarak kaynaklı cevap ve kullanılan model adını döndürür."""
    active_model = model or self.model

    if not hits:
      return "Yüklenen belgelerde bu soruya ait bilgi bulunamadı.", active_model

    context = build_context(hits)
    user_content = f"Kaynaklar:\n\n{context}\n\nSoru: {query}"

    try:
      response = self.client.chat.completions.create(
        model=active_model,
        temperature=self.temperature,
        messages=[
          {"role": "system", "content": SYSTEM_PROMPT},
          {"role": "user", "content": user_content}
        ]
      )
    except BadRequestError as exc:
      err_text = str(exc).lower()
      if "developer instruction" in err_text or "system" in err_text:
        response = self.client.chat.completions.create(
          model=active_model,
          temperature=self.temperature,
          messages=[
            {"role": "user", "content": f"{SYSTEM_PROMPT}\n\n{user_content}"}
          ]
        )
      else:
        raise
    
    raw_answer = (response.choices[0].message.content or "").strip() or ""
    answer = re.sub(r"<thought>.*?</thought>", "", raw_answer, flags=re.DOTALL)

    return answer, active_model