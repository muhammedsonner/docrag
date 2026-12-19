# docrag

Belge yükle, soru sor: yerel çalışan bir RAG motoru (FastAPI + PostgreSQL/pgvector).

> Durum: Geliştirme aşamasında

## Amaç

RAG sistemini geliştirmeden önce `google/embeddinggemma-2` modelinin Türkçe davranışını, boyut kırpma etkisini, tokenizasyon maliyetini ve CPU hızını küçük deneylerle ölçmek.

## Deneyler

- **`experiments/experiment_01`:** Önek (`Document` / `SearchQuery`) kullanımı ve öneksiz karşılaştırma
- **`experiments/experiment_02`:** 768 → 256 Matryoshka boyut kırpma (manuel vs model yerleşik `truncate_dim`)
- **`experiments/experiment_03`:** `float32` ve `bfloat16` encode süresi karşılaştırması
- **`experiments/experiment_04`:** Önek/özel token maliyeti, XQuAD-tr istatistikleri, TR/EN cümle çiftleri ve CPU thread hız ölçümleri
- **`experiments/experiment_05`:** XQuAD-tr (240 paragraf, 1.190 soru) üzerinde 768 / 512 / 256 / 128 Matryoshka retrieval kalite testi

Özet ve sonuçlar için: [experiments/REPORT.md](experiments/REPORT.md)
