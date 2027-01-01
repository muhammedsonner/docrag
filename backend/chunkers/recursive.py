"""Yapı duyarlı (recursive) chunker: Başlık -> Paragraf/Tablo -> Cümle -> Kelime -> Token (Aşama 4)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from transformers import PreTrainedTokenizerBase

from .fixed_size import chunk_fixed_size, load_tokenizer


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _count_tokens(text: str, tokenizer: PreTrainedTokenizerBase) -> int:
    if not text:
        return 0
    return len(tokenizer.encode(text, add_special_tokens=False))


def _format_block(block: dict[str, Any]) -> str:
    if block["type"] == "list_item":
        return f"- {block['text']}"
    return block["text"]


def _split_by_words_or_tokens(
    text: str,
    chunk_size: int,
    tokenizer: PreTrainedTokenizerBase,
) -> list[str]:
    """Tek cümle sınırı aşarsa önce kelime, yine aşarsa token sınırından böler."""
    words = text.split()
    pieces: list[str] = []
    current_words: list[str] = []

    for word in words:
        candidate = " ".join(current_words + [word]) if current_words else word
        if _count_tokens(candidate, tokenizer) <= chunk_size:
            current_words.append(word)
        else:
            if current_words:
                pieces.append(" ".join(current_words))
                current_words = []
            # Tek kelime bile chunk_size'ı aşıyorsa token bazlı böl
            if _count_tokens(word, tokenizer) > chunk_size:
                sub_chunks = chunk_fixed_size(word, chunk_size=chunk_size, overlap=0, tokenizer=tokenizer)
                pieces.extend(sc["text"] for sc in sub_chunks if sc["text"])
            else:
                current_words = [word]

    if current_words:
        pieces.append(" ".join(current_words))

    return pieces


def _split_oversized_text(
    text: str,
    chunk_size: int,
    tokenizer: PreTrainedTokenizerBase,
) -> list[str]:
    """Hedef boyutu aşan paragrafı cümle -> kelime -> token sırasıyla böler."""
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    if not sentences:
        return []

    pieces: list[str] = []
    current: list[str] = []

    for sentence in sentences:
        candidate = " ".join(current + [sentence]) if current else sentence
        if _count_tokens(candidate, tokenizer) <= chunk_size:
            current.append(sentence)
        else:
            if current:
                pieces.append(" ".join(current))
                current = []
            if _count_tokens(sentence, tokenizer) > chunk_size:
                pieces.extend(_split_by_words_or_tokens(sentence, chunk_size, tokenizer))
            else:
                current = [sentence]

    if current:
        pieces.append(" ".join(current))

    return pieces


def _split_oversized_table(
    block: dict[str, Any],
    chunk_size: int,
    tokenizer: PreTrainedTokenizerBase,
) -> list[str]:
    """Hedef boyutu aşan tabloyu satır bazlı böler, her parçada başlık satırını korur."""
    lines = [line.strip() for line in block["text"].splitlines() if line.strip()]
    if len(lines) <= 1:
        return _split_oversized_text(block["text"], chunk_size, tokenizer)

    header = lines[0]
    header_fits = _count_tokens(header, tokenizer) < chunk_size
    data_lines = lines[1:]

    pieces: list[str] = []
    current_lines: list[str] = [header] if header_fits else []

    for line in data_lines:
        candidate = "\n".join(current_lines + [line])
        if _count_tokens(candidate, tokenizer) <= chunk_size:
            current_lines.append(line)
        else:
            if current_lines and (not header_fits or len(current_lines) > 1):
                pieces.append("\n".join(current_lines))
                current_lines = [header] if header_fits else []

            candidate = "\n".join(current_lines + [line])
            if _count_tokens(candidate, tokenizer) <= chunk_size:
                current_lines.append(line)
            else:
                # Tek tablo satırı bile sınırı aşıyorsa metin bölme fallback'i
                pieces.extend(_split_oversized_text(line, chunk_size, tokenizer))

    if current_lines and (not header_fits or len(current_lines) > 1):
        pieces.append("\n".join(current_lines))

    return pieces


def _extract_tail_overlap(
    text: str,
    max_tokens: int,
    tokenizer: PreTrainedTokenizerBase,
) -> str:
    """Önceki chunk'ın sonundan en fazla max_tokens kadar cümle/kelime kuyruğu çıkarır."""
    if max_tokens <= 0 or not text.strip():
        return ""

    # Önce paragraf/satır ve cümle sınırlarına saygı göstererek sondan topla
    units: list[str] = []
    for para in text.strip().split("\n\n"):
        para = para.strip()
        if not para:
            continue
        sents = [s.strip() for s in _SENTENCE_SPLIT_RE.split(para) if s.strip()]
        units.extend(sents)

    picked: list[str] = []
    for unit in reversed(units):
        candidate = " ".join([unit] + picked) if picked else unit
        if _count_tokens(candidate, tokenizer) <= max_tokens:
            picked.insert(0, unit)
        else:
            break

    if picked:
        return " ".join(picked)

    # Son cümle tek başına max_tokens'ı aşıyorsa kelime bazlı kuyruk al
    words = text.strip().split()
    tail_words: list[str] = []
    for word in reversed(words):
        candidate = " ".join([word] + tail_words) if tail_words else word
        if _count_tokens(candidate, tokenizer) <= max_tokens:
            tail_words.insert(0, word)
        else:
            break
    return " ".join(tail_words)


def chunk_recursive(
    blocks: list[dict[str, Any]],
    chunk_size: int = 512,
    overlap: int = 0,
    tokenizer: PreTrainedTokenizerBase | None = None,
) -> list[dict[str, Any]]:
    """Parser bloklarını yapısal sınırları ve başlık hiyerarşisini koruyarak böler.

    Bölme önceliği:
        1. Başlık sınırları (yeni başlık geldiğinde önceki bölüm chunk'ı kapatılır; overlap taşınmaz)
        2. Paragraf / liste / tablo blok sınırları (aynı bölüm içinde isteğe bağlı `overlap` taşınır)
        3. Büyük tablolarda satır sınırı (tablo başlık satırı korunur)
        4. Büyük paragraflarda cümle -> kelime -> token sınırı

    Returns:
        Her biri chunk_id, text, token_count, section_path ve block_types
        alanlarını içeren sözlük listesi.
    """
    if chunk_size <= 0:
        raise ValueError(f"chunk_size pozitif olmalı, verilen: {chunk_size}")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(f"overlap 0 <= overlap < chunk_size olmalı, verilen: {overlap}")
    if not blocks:
        return []

    tok = tokenizer if tokenizer is not None else load_tokenizer()
    chunks: list[dict[str, Any]] = []

    buf_texts: list[str] = []
    buf_types: list[str] = []
    buf_section: list[str] = []
    last_same_section_text = ""
    last_same_section_path: list[str] | None = None

    def flush(reset_overlap: bool = False) -> None:
        nonlocal buf_texts, buf_types, buf_section, last_same_section_text, last_same_section_path
        if not buf_texts:
            if reset_overlap:
                last_same_section_text = ""
                last_same_section_path = None
            return
        combined = "\n\n".join(buf_texts).strip()
        if combined:
            chunks.append(
                {
                    "chunk_id": len(chunks),
                    "text": combined,
                    "token_count": _count_tokens(combined, tok),
                    "section_path": list(buf_section),
                    "block_types": list(buf_types),
                }
            )
            if reset_overlap:
                last_same_section_text = ""
                last_same_section_path = None
            else:
                last_same_section_text = combined
                last_same_section_path = list(buf_section)
        elif reset_overlap:
            last_same_section_text = ""
            last_same_section_path = None
        buf_texts = []
        buf_types = []
        buf_section = []

    for block in blocks:
        btype = block["type"]
        btext = _format_block(block)
        bsection = block.get("section_path", [])

        # Yeni başlık geldiğinde, tamponda başlık dışı içerik varsa önceki bölümü kapat (overlap SIFIRLANIR)
        if btype == "heading":
            if any(t != "heading" for t in buf_types):
                flush(reset_overlap=True)
            else:
                last_same_section_text = ""
                last_same_section_path = None
            candidate = "\n\n".join(buf_texts + [btext]) if buf_texts else btext
            if _count_tokens(candidate, tok) <= chunk_size:
                buf_texts.append(btext)
                buf_types.append(btype)
                buf_section = list(bsection)
            else:
                flush(reset_overlap=True)
                buf_texts = [btext]
                buf_types = [btype]
                buf_section = list(bsection)
            continue

        # Normal blok (paragraph, list_item, caption, table)
        candidate = "\n\n".join(buf_texts + [btext]) if buf_texts else btext
        if _count_tokens(candidate, tok) <= chunk_size:
            buf_texts.append(btext)
            buf_types.append(btype)
            buf_section = list(bsection)
            continue

        # Tampona sığmadı -> önceki tamponu kapat (yalnızca başlıktan oluşmuyorsa)
        if any(t != "heading" for t in buf_types):
            flush(reset_overlap=False)

        # Aynı bölüm içinde taşan yeni chunk'a önceki chunk'tan overlap kuyruğu ekle
        overlap_prefix = ""
        if (
            overlap > 0
            and not buf_texts
            and last_same_section_text
            and last_same_section_path == list(bsection)
        ):
            overlap_prefix = _extract_tail_overlap(last_same_section_text, overlap, tok)

        # Blok tek başına (veya başlık / overlap ile) sığıyor mu?
        seed_texts = list(buf_texts)
        seed_types = list(buf_types)
        if overlap_prefix:
            seed_texts = [overlap_prefix]
            seed_types = ["overlap"]

        candidate = "\n\n".join(seed_texts + [btext]) if seed_texts else btext
        if _count_tokens(candidate, tok) <= chunk_size:
            buf_texts = seed_texts + [btext]
            buf_types = seed_types + [btype]
            buf_section = list(bsection)
            continue

        # Overlap ile sığmadıysa saf blok olarak sığıyor mu kontrol et
        if overlap_prefix and _count_tokens(btext, tok) <= chunk_size:
            remaining_budget = max(0, chunk_size - _count_tokens(btext, tok) - 2)
            trimmed_overlap = (
                _extract_tail_overlap(last_same_section_text, min(overlap, remaining_budget), tok)
                if remaining_budget >= 16
                else ""
            )
            if trimmed_overlap and _count_tokens(f"{trimmed_overlap}\n\n{btext}", tok) <= chunk_size:
                buf_texts = [trimmed_overlap, btext]
                buf_types = ["overlap", btype]
            else:
                buf_texts = [btext]
                buf_types = [btype]
            buf_section = list(bsection)
            continue

        # Başlıkla birlikte sığmadı: tamponda yalnızca başlık(lar) varsa yetim başlık bırakma
        heading_prefix = ""
        heading_types: list[str] = []
        if buf_texts and all(t == "heading" for t in buf_types):
            candidate_prefix = "\n\n".join(buf_texts).strip()
            if _count_tokens(candidate_prefix, tok) < chunk_size // 2:
                heading_prefix = candidate_prefix
                heading_types = list(buf_types)
                buf_texts = []
                buf_types = []
                buf_section = []
            else:
                flush(reset_overlap=True)
        elif buf_texts:
            flush(reset_overlap=False)

        if not heading_prefix and _count_tokens(btext, tok) <= chunk_size:
            buf_texts = [btext]
            buf_types = [btype]
            buf_section = list(bsection)
        else:
            # Blok tek başına (veya önündeki başlıkla) chunk_size'ı aşıyor -> alt parçalara böl
            prefix_tokens = _count_tokens(heading_prefix, tok) if heading_prefix else 0
            effective_size = max(64, chunk_size - prefix_tokens - (overlap if overlap > 0 else 0))

            if btype == "table":
                sub_texts = _split_oversized_table(block, effective_size, tok)
            else:
                sub_texts = _split_oversized_text(btext, effective_size, tok)

            prev_sub = last_same_section_text if (overlap > 0 and last_same_section_path == list(bsection) and not heading_prefix) else ""
            for idx_sub, sub in enumerate(sub_texts):
                if idx_sub == 0 and heading_prefix:
                    merged_sub = f"{heading_prefix}\n\n{sub}"
                    merged_types = heading_types + [btype]
                elif overlap > 0 and prev_sub:
                    tail = _extract_tail_overlap(prev_sub, overlap, tok)
                    candidate_sub = f"{tail}\n\n{sub}" if tail else sub
                    if tail and _count_tokens(candidate_sub, tok) <= chunk_size:
                        merged_sub = candidate_sub
                        merged_types = ["overlap", btype]
                    else:
                        merged_sub = sub
                        merged_types = [btype]
                else:
                    merged_sub = sub
                    merged_types = [btype]

                chunks.append(
                    {
                        "chunk_id": len(chunks),
                        "text": merged_sub,
                        "token_count": _count_tokens(merged_sub, tok),
                        "section_path": list(bsection),
                        "block_types": merged_types,
                    }
                )
                prev_sub = sub

            if sub_texts:
                last_same_section_text = sub_texts[-1]
                last_same_section_path = list(bsection)

    flush(reset_overlap=True)
    return chunks


def contextualize_chunks(
    chunks: list[dict[str, Any]],
    doc_title: str = "",
) -> list[dict[str, Any]]:
    """Her chunk'ın orijinal metnini bozmadan başına belge ve bölüm bağlam satırı ekler.

    Embed edilecek metni `embed_text` alanına yazar; orijinal `text` alanı korunur.
    """
    enriched: list[dict[str, Any]] = []
    for chunk in chunks:
        section_path = chunk.get("section_path") or []
        header_parts: list[str] = []
        if doc_title:
            header_parts.append(f"Belge: {doc_title}")
        if section_path:
            header_parts.append(f"Bölüm: {' > '.join(section_path)}")

        prefix = " | ".join(header_parts)
        embed_text = f"{prefix}\n\n{chunk['text']}" if prefix else chunk["text"]

        enriched.append({**chunk, "embed_text": embed_text})

    return enriched
