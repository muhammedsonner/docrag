# docrag

Belge yükle, soru sor: yerel çalışan bir RAG motoru (FastAPI + PostgreSQL/pgvector).

> Durum: Geliştirme aşamasında

## Amaç

RAG sistemini geliştirmeden önce `google/embeddinggemma-2` modelinin Türkçe davranışını, boyut kırpma etkisini, tokenizasyon maliyetini ve CPU hızını küçük deneylerle ölçmek.

## Deneyler

- **`experiments/01_prefix_comparison`:** Önek (`Document` / `SearchQuery`) kullanımı ve öneksiz karşılaştırma
- **`experiments/02_matryoshka_truncation`:** 768 → 256 Matryoshka boyut kırpma (manuel vs model yerleşik `truncate_dim`)
- **`experiments/03_dtype_timing`:** `float32` ve `bfloat16` encode süresi karşılaştırması
- **`experiments/04_tokenization_and_cpu_speed`:** Önek/özel token maliyeti, XQuAD-tr istatistikleri, TR/EN cümle çiftleri ve CPU thread hız ölçümleri
- **`experiments/05_xquad_retrieval_quality`:** XQuAD-tr (240 paragraf, 1.190 soru) üzerinde 768 / 512 / 256 / 128 Matryoshka retrieval kalite testi

Özet ve sonuçlar için: [experiments/REPORT.md](experiments/REPORT.md)
