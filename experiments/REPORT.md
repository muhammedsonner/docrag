# Deney Raporu (`google/embeddinggemma-2`)

Bu rapor yalnızca `experiments/` altında bulunan betik ve CSV dosyalarındaki verilerden oluşturulmuştur.

**Test ortamı:** Intel i5-12450H (GPU yok), 8 GB RAM, Windows 11, Python 3.13.6  
**Ortak model ayarı:** `google/embeddinggemma-2`, `config_kwargs={"vision_config": None, "audio_config": None}`, `model_kwargs={"dtype": torch.float32}`, `local_files_only=True` *(ilk çalıştırmada modelin yerel Hugging Face önbelleğinde bulunması gerekir)*  
**Temel bağımlılıklar ([`requirements.txt`](../requirements.txt)):** `torch==2.15.0`, `transformers==5.27.1`, `sentence-transformers==6.3.0`, `datasets==5.2.0`, `psutil==7.2.2`

---

## Deney 01 — Prefix (`prompt_name`) Karşılaştırması

- **Betikler:** [`01_with_prefix_embeddings.py`](01_prefix_comparison/01_with_prefix_embeddings.py), [`01_without_prefix_embeddings.py`](01_prefix_comparison/01_without_prefix_embeddings.py)
- **Veri:** [`deney1_prefix_karsilastirma.csv`](01_prefix_comparison/deney1_prefix_karsilastirma.csv) (13 doküman × 13 sorgu × 2 mod = 338 satır)
- **Yöntem:** Dokümanlar `prompt_name="Document"`, sorgular `prompt_name="SearchQuery"` ile ve önek olmadan (`prompt_name` verilmeden) 768 boyutta encode edilip kosinüs benzerliğine göre sıralandı.

## Deney 02 — Matryoshka Boyut Kırpma (768 → 256)

- **Betikler:** [`02_manual_embedding_truncation.py`](02_matryoshka_truncation/02_manual_embedding_truncation.py), [`02_model_embedding_truncation.py`](02_matryoshka_truncation/02_model_embedding_truncation.py)
- **Veri:** [`deney2_truncation_karsilastirma.csv`](02_matryoshka_truncation/deney2_truncation_karsilastirma.csv) (13 doküman × 13 sorgu × 2 mod = 338 satır)
- **Yöntem:** İki yöntem önekli (`Document` / `SearchQuery`) olarak karşılaştırıldı:
  - `manual_truncation_256`: 768d çıktıyı `[:, :256]` ile kesip L2 normalize etme (`n_emb_queries @ n_emb_docs.T`)
  - `model_truncation_256`: Modeli `truncate_dim=256` ile yükleyip `normalize_embeddings=True` kullanma (`model.similarity`)

### Deney 01 & 02 Sonuçları

| Mod (`mode`) | Boyut | Top-1 | MRR | Ort. Marj | Hedef Ort. | Alakasız Ort. | Fark | Genel Ort. (Std) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `with_prefix` | 768 | 13/13 (%100.0) | 1.0000 | +0.1070 | 0.7672 | 0.5811 | +0.1860 | 0.5976 (0.0762) |
| `without_prefix` | 768 | 12/13 (%92.3) | 0.9487 | +0.0967 | 0.8001 | 0.6315 | +0.1686 | 0.6465 (0.0745) |
| `manual_truncation_256` | 256 | 13/13 (%100.0) | 1.0000 | +0.0998 | 0.7840 | 0.6006 | +0.1834 | 0.6169 (0.0783) |
| `model_truncation_256` | 256 | 13/13 (%100.0) | 1.0000 | +0.0998 | 0.7840 | 0.6006 | +0.1834 | 0.6169 (0.0783) |

![Prefix ve Matryoshka (256d) Benchmark Özeti](report_images/embedding_benchmark_ozet.png)

- `manual_truncation_256` ve `model_truncation_256` sonuçları `169/169` satırda birebir aynıdır (maksimum mutlak skor farkı: `0.000000`).
- `without_prefix` modunda ortalama skor `+0.0489` yükselirken (`0.5976 → 0.6465`) ayrım marjı düştü ve **Q5** (*"Ara sınav notum kaçtı?"*) 3. sıraya geriledi (`0.7230`, en iyi yanlış `0.7621`, marj `-0.0391`).
- Çapraz dilde **Q9** (*"Sunucudaki veriye erişim hatası alıyorum"*) sorgusunda `"DB connection fails."` dokümanı `with_prefix` (`0.6878`) ve 256d (`0.6899`) koşularında 4. sırada, `without_prefix` (`0.6850`) koşusunda 5. sırada yer aldı.
- **Q13** (*"Avını sıkarak avlanan sürüngen hangisidir?"*) sorgusunda `"Yapay zeka çalışmalarında en çok Python dili kullanılır."` dokümanı `with_prefix`'te #7 (`0.6047`), 256d'de #4 (`0.6246`), `without_prefix`'te #2 (`0.6906`) sırada yer aldı.

---

## Deney 03 — Dtype Süre Ölçümü

- **Betik:** [`03_dtype_time.py`](03_dtype_timing/03_dtype_time.py)
- **Veri:** [`dtype_results.csv`](03_dtype_timing/dtype_results.csv) (13 belge + 13 sorgu, ısınma sonrası 5 tekrar)
- **Yöntem:** Önce `torch.float32`, ardından `torch.bfloat16` ile belge (`Document`) ve sorgu (`SearchQuery`) encode süreleri ölçüldü.

| `dtype` | Özet | Belge Süresi | Sorgu Süresi | Toplam | Belge (cümle/sn) | Sorgu (cümle/sn) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `float32` | Ortalama | 0.6761 sn | 0.5977 sn | 1.2738 sn | 19.2 | 21.8 |
| `float32` | Medyan | 0.6309 sn | 0.5848 sn | 1.2157 sn | 20.6 | 22.2 |
| `bfloat16` | Ortalama | 5.2894 sn | 4.6201 sn | 9.9095 sn | 2.5 | 2.8 |
| `bfloat16` | Medyan | 5.2713 sn | 4.6196 sn | 9.8909 sn | 2.5 | 2.8 |
| **`bfloat16 / float32`** | **Yavaşlık (ort.)** | **7.82×** | **7.73×** | **7.78×** | — | — |

- `float32` belge koşusu #4 (`0.8560 sn`) aykırı değer içeriyor; medyan bundan etkilenmiyor.
- Koşu sırası tersine çevrilerek (önce `bfloat16`, sonra `float32`) kontrol yapılmamıştır.

---

## Deney 04 — Tokenizasyon, Önek Maliyeti ve CPU Performansı

- **Betikler:** [`04_tokenizer.py`](04_tokenization_and_cpu_speed/04_tokenizer.py), [`04_dataset_prefix_cost.py`](04_tokenization_and_cpu_speed/04_dataset_prefix_cost.py), [`04_speed_threads.py`](04_tokenization_and_cpu_speed/04_speed_threads.py)
- **Veriler:** [`tokenizer_pairs.csv`](04_tokenization_and_cpu_speed/tokenizer_pairs.csv), [`results_summary.csv`](04_tokenization_and_cpu_speed/results_summary.csv)

### 4.1. Önek ve Özel Token Maliyeti

- Belge öneki (`'title: none | text: '`): `+6` token (özel token hariç)
- Sorgu öneki (`'task: search result | query: '`): `+7` token (özel token hariç)
- Özel token maliyeti: metin başına `+2` token

### 4.2. XQuAD-tr Token / Kelime İstatistikleri (`google/xquad`, `xquad.tr`, `validation`)

| Alt Küme | Metin | Toplam Kelime | Toplam Token | Token/Kelime | Min | Medyan | Ort. | Maks. |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Paragraflar | 240 | 24.327 | 52.704 | 2.17 | 42 | 198 | 220 | 842 |
| Sorular | 1.190 | 9.448 | 20.015 | 2.12 | 4 | 16 | 17 | 44 |

*Önek ve özel token'lar hariç değerlerdir.*

### 4.3. TR / EN Paralel Cümle Çiftleri ([`tokenizer_pairs.csv`](04_tokenization_and_cpu_speed/tokenizer_pairs.csv))

| Tür | TR (Kelime / Token) | EN (Kelime / Token) | TR / EN Token Oranı |
| :--- | :---: | :---: | :---: |
| Kısa | 3 / 8 | 4 / 5 | 1.60× |
| Orta | 3 / 9 | 10 / 13 | 0.69× |
| Eklemeli | 2 / 9 | 10 / 11 | 0.82× |
| Uç | 2 / 16 | 11 / 13 | 1.23× |
| Sayı/terim | 8 / 26 | 12 / 19 | 1.37× |
| Uzun teknik | 25 / 49 | 30 / 34 | 1.44× |
| **Toplam** | **43 / 117** | **77 / 95** | **1.23×** |

*Özel token'lar hariç değerlerdir. Toplam/toplam oranları: TR `2.72`, EN `1.23` token/kelime (cümle oran ortalaması: TR `3.90`, EN `1.26`).*

![Deney 04 Tokenizasyon ve CPU Performans Özeti](report_images/deney4_ozet.png)

### 4.4. CPU Hız, Thread ve RAM Ölçümleri ([`results_summary.csv`](04_tokenization_and_cpu_speed/results_summary.csv))

| Test | Ayar | Süre / Değer | Hız |
| :--- | :--- | :---: | :---: |
| Thread testi (40 paragraf, `04_speed_threads.py`) | `thread=4`, `batch=8`, `max_len=512`, `float32` | 23.0 sn | 385 token/sn |
| Thread testi (40 paragraf, `04_speed_threads.py`) | `thread=6`, `batch=8`, `max_len=512`, `float32` | 22.1 sn | 400 token/sn |
| Thread testi (40 paragraf, `04_speed_threads.py`) | `thread=8`, `batch=8`, `max_len=512`, `float32` | 19.8 sn | 447 token/sn |
| 240 paragraf kaydı (`results_summary.csv`) | `batch=8`, `max_len=1024`, `float32` | 54.575 token / 123.3 sn | 443 token/sn (1.9 par./sn) |

**RAM kayıtları (`results_summary.csv`, `psutil`):** yükleme öncesi `448 MB` → yükleme sonrası `1789 MB` → zirve (`peak_wset`) `1936 MB` (embed sonrası görünen `702 MB` RSS değeri CSV notunda güvenilmez olarak işaretlenmiştir).

---

## Deney 05 — XQuAD-tr Retrieval Kalitesi (Matryoshka 768 / 512 / 256 / 128)

- **Betik:** [`05_xquad_retrieval_quality.py`](05_xquad_retrieval_quality/05_xquad_retrieval_quality.py)
- **Veri:** [`xquad_retrieval_results.csv`](05_xquad_retrieval_quality/xquad_retrieval_results.csv) (`google/xquad`, `xquad.tr`, `validation`: 240 benzersiz paragraf, 1.190 soru)
- **Yöntem:** `torch.set_num_threads(8)`, `max_seq_length=512`, `float32` ile tüm paragraflar (`Document`, `batch_size=8`) ve sorular (`SearchQuery`, `batch_size=32`) tek seferde 768d olarak encode edildi; her boyut için `[:, :dim]` dilimleme + L2 normalizasyon ile retrieval metrikleri hesaplandı.
- **Encode süreleri:** 240 paragraf `116.9 sn` | 1.190 soru `61.5 sn`

| Boyut | Top-1 | Top-3 | Top-5 | MRR | Ort. Marj |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 768 | 1070/1190 (%89.92) | %96.64 | %98.07 | 0.9343 | +0.0650 |
| 512 | 1062/1190 (%89.24) | %96.81 | %98.32 | 0.9316 | +0.0636 |
| 256 | 1045/1190 (%87.82) | %96.22 | %97.90 | 0.9224 | +0.0585 |
| 128 | 970/1190 (%81.51) | %92.18 | %95.04 | 0.8752 | +0.0343 |

- 768d → 512d geçişinde Top-1 kaybı `-0.68` puan (`MRR: -0.0027`), 768d → 256d geçişinde `-2.10` puan (`MRR: -0.0119`) olurken; 128d'de düşüş belirginleşiyor (`-8.41` puan Top-1, `MRR: -0.0591`).
