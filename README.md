# docrag

PDF ve DOCX belgelerini yerel olarak indeksleyen, Cross-Encoder reranking ve kaynak atıflı (`[1]`) canlı yanıtlar üreten, çok kullanıcılı ve sesli dikte destekli **RAG (Retrieval-Augmented Generation)** uygulaması.

---

## Temel Özellikler

- **Belge Yönetimi ve Önizleme:** `.pdf` ve `.docx` dosyalarının sürükle-bırak veya `+` menüsüyle yüklenmesi (SHA-256 içerik tekilleştirmesi), sağ panelde PDF ve `docx-preview` tabanlı görsel önizleme, yanıtlardaki `[1]` atıflarına tıklandığında ilgili belge parçasının ve skorlarının (`sim`, `rrf`, `rerank`) otomatik vurgulanması.
- **Çoklu Sohbet, Karma Arama ve `@` Hedefleme:**
  - Yeni sohbetlerin tek belge, çoklu belge veya tüm belgeler kapsamında başlatılabilmesi; mevcut sohbete `+` ile yeni belge eklenerek çoklu belgede **karma arama** yapılabilmesi.
  - Metin kutusunda `@` ile sorunun yalnızca o sohbete dahil belirli bir belgeye yönlendirilebilmesi.
  - Sol panelde bir belge seçildiğinde o belgeyle ilişkili sohbetlerin görsel olarak vurgulanması.
- **Canlı Yanıt Akışı (SSE Streaming) ve Hata Dayanıklılığı:** FastAPI `StreamingResponse` + native `ReadableStream` ile token token canlı yanıt akışı, yanıt üretilirken arka planda diğer sohbetlere geçiş (tamamlanana kadar silme koruması), atomik veritabanı kaydı ve RPM/RPD (`429`) limit hatalarında ilgili soru için **Tekrar dene** desteği.
- **Yerel Türkçe Sesli Dikte:** Tarayıcı içi Web Audio 16 kHz mono WAV dönüşümü ve canlı ses dalgası göstergesiyle, sunucu tarafında **Telegram TinyASR (Zipformer2-TDT ONNX INT8)** üzerinden çevrimdışı Türkçe konuşma-metin dönüştürme (~34 ms sıcak çıkarım).
- **Hibrit Arama + Reranking ve Zengin Metin:** İki aşamalı arama (PostgreSQL `pgvector` + Türkçe FTS + RRF ile 25 aday → Cross-Encoder reranking ile en iyi 5 kaynak); Markdown, GFM tabloları, KaTeX matematik ifadeleri ve `prism-react-renderer` ile kod renklendirme.
- **Oturum Yönetimi ve Veri İzolasyonu:** `HttpOnly` JWT çerezi ve Argon2 parola özetleme ile kullanıcı bazlı tam belge ve sohbet izolasyonu.

---

## Yapay Zeka Mimarisi ve Modeller

| Bileşen | Kullanılan Model / Teknoloji | Görev |
| :--- | :--- | :--- |
| **Embedding (Yerel)** | `google/embeddinggemma-2` (768d, Matryoshka) | Başlık farkındalıklı özyinelemeli bölümleme (`overlap=128`) ve `E5_doc` bağlamıyla yerel vektörleştirme |
| **Vektör ve Metin Arama** | PostgreSQL 15 + `pgvector` (HNSW) + Türkçe `tsvector` | Kosinüs benzerliği ve Türkçe tam metin aramasının **RRF** ile birleştirilerek 25 adaya indirilmesi |
| **Cross-Encoder Reranker (Yerel)** | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | 25 hibrit adayı soruyla birlikte yeniden puanlayarak en iyi 5 kaynağın seçilmesi (35 soruluk değerlendirmede **%65–80 → %100 Recall@1**, MRR **1,00**) |
| **Sesli Dikte (Yerel)** | Telegram TinyASR (`tr-az`, ONNX INT8) | Türkçe noktalama destekli çevrimdışı konuşma-metin dönüştürme (`onnxruntime` + `kaldi-native-fbank`) |
| **Bulut LLM (Fallback Zinciri)** | Google Gemini (`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemma-4-26b-a4b-it`), Groq (`openai/gpt-oss-120b`), OpenRouter (`openrouter/free`) | Otomatik sağlayıcı yedeklemesi, SSE token akışı ve istek bazlı sağlayıcı seçimi |
| **Alternatif Sağlayıcı (İsteğe Bağlı)** | Ollama (`gemma3:4b` vb.) | Tamamen yerel çalışmak isteyen kurulumlar için OpenAI-uyumlu isteğe bağlı alternatif |

---

## Deney ve Değerlendirme Özetleri

- **Cross-Encoder Reranker Kıyaslaması (`chunk_experiments/07_reranker_eval.py`):** `mmarco-mMiniLMv2-L12-H384-v1` modeli, çok-belgeli (20 soru) ve tek-belgeli (15 soru) test setlerinin tamamında **35/35 (%100 Recall@1, MRR 1,00)** elde ederek `gte-multilingual-reranker-base` modeline kıyasla **4,3× daha hızlı** (~2,1 sn) ve **2× daha az RAM** ile seçilmiştir.
- **Bölüm İçi Overlap (`chunk_experiments/06_overlap_eval.py`):** Aynı başlık altında `overlap=128` kullanımı parça sayısını artırmadan çok-belgeli R@1'i **%60 → %65**, tek-belgeli R@1'i **%73,3 → %80** seviyesine çıkarmıştır.
- **ONNX INT8 Kuantizasyon (`experiments/06_onnx_quantization/`):** `google/embeddinggemma-2` ONNX INT8 çıkarımı PyTorch FP32'ye kıyasla tekil sorgu gecikmesini **1,59×** düşürmüş (96,9 ms → 61,0 ms) ve **234 MB RAM** tasarrufu sağlamıştır.

---

## Teknoloji Yığını

- **Backend:** FastAPI (SSE `StreamingResponse`), PostgreSQL 15 (`pgvector`, `psycopg 3`), Pydantic v2, PyJWT, `pwdlib` (Argon2), `sentence-transformers`, `onnxruntime`, OpenAI-uyumlu LLM istemcisi.
- **Frontend:** React 19, Vite 8 (Rolldown), Tailwind CSS v4, React Router v7, TanStack Query, Zustand (`persist`), Web Audio API (16 kHz WAV & canlı ses dalgası), `react-markdown` + `rehype-katex`, `prism-react-renderer`, `docx-preview`.

---

## Kurulum ve Çalıştırma

### 1. Ortam Değişkenleri ve Veritabanı
`.env.example` dosyası `.env` olarak kopyalanır; PostgreSQL bağlantı bilgileri, `JWT_SECRET_KEY`, RAG/Reranker/ASR ayarları ve aktif LLM sağlayıcı anahtarları yapılandırılır:

```powershell
Copy-Item .env.example .env
```

PostgreSQL üzerinde `docrag` veritabanı oluşturulduktan sonra bağımlılıklar kurulur ve şema başlatılır:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-local.txt   # Bulut/Vercel icin hafif bagimliliklar: requirements.txt
python -m backend.db.schema
```

### 2. Backend ve Frontend Servisleri

```powershell
# Terminal 1 — FastAPI (http://127.0.0.1:8000)
uvicorn backend.api.main:app --reload

# Terminal 2 — React / Vite (http://localhost:5173)
cd frontend
npm install
npm run dev
```

---

## Proje Yapısı ve Raporlar

```text
docrag/
├── backend/            # FastAPI (SSE + dikte), pgvector/FTS repository, parser, chunker, reranker, RAG/LLM/ASR servisleri
├── frontend/           # React 19 + TanStack Query + Zustand + Router v7 + Web Audio dikte istemcisi
├── experiments/        # EmbeddingGemma-2 Türkçe prefix, Matryoshka, dtype, CPU, XQuAD-tr ve ONNX INT8 deneyleri
└── chunk_experiments/  # Fixed-size, recursive, overlap ve Cross-Encoder reranker karşılaştırmaları
```

- **Embedding Deney Raporu:** [experiments/REPORT.md](experiments/REPORT.md)
