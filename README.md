# docrag

PDF ve DOCX belgelerini indeksleyen, hibrit arama ve kaynak atıflı (`[1]`) canlı yanıtlar üreten, çok kullanıcılı ve sesli dikte destekli **RAG (Retrieval-Augmented Generation)** uygulaması.

**Canlı Demo (Vercel + Supabase):** https://docrag-beta.vercel.app

> `docrag` aynı kod tabanıyla iki farklı çalışma modunu destekler: **Yerel (Tam Mimari)** kurulumda embedding, Cross-Encoder reranking ve Türkçe sesli dikte tamamen cihaz üzerinde çalışır; **Bulut (Vercel + Supabase)** dağıtımında ise serverless paket (500 MB) ve HTTP gövde (4,5 MB) sınırlarına uymak için ortam değişkenleriyle hafif API sağlayıcılarına geçilir.

---

## Yerel ve Bulut (Vercel) Mimarisi Karşılaştırması

| Bileşen | Yerel Kurulum (Tam Mimari) | Canlı Demo (Vercel + Supabase) | İlgili Ortam Değişkeni |
| :--- | :--- | :--- | :--- |
| **Veritabanı** | Yerel PostgreSQL 15+ (`pgvector` + FTS) | Supabase PostgreSQL 17 (`pgvector` + FTS + RLS) | `DATABASE_URL` / `DATABASE_*` |
| **Embedding (768d)** | `google/embeddinggemma-2` (yerel, `sentence-transformers`) | Google Gemini Embedding API (`gemini-embedding-001`, 30k TPM korumalı) | `EMBEDDING_PROVIDER=local\|google` |
| **Tokenizer (Chunking)** | Hugging Face `AutoTokenizer` | Hafif `SimpleWordTokenizer` (`transformers` gerektirmez) | `EMBEDDING_PROVIDER` ile otomatik |
| **Cross-Encoder Reranker** | **Aktif** (`mmarco-mMiniLMv2-L12-H384-v1`, 25 → 5 aday) | **Kapalı** (doğrudan Hibrit `pgvector` + Türkçe FTS + RRF) | `RERANKER_ENABLED=true\|false` |
| **Sesli Dikte (ASR)** | **Telegram TinyASR** (`tr-az`, ONNX INT8, çevrimdışı ~34 ms) | **Groq Whisper** (`whisper-large-v3-turbo`) | `ASR_PROVIDER=local\|groq` |
| **LLM (Fallback Zinciri)** | Gemini, Groq (`openai/gpt-oss-120b`), OpenRouter + *(isteğe bağlı Ollama)* | Gemini, Groq (`openai/gpt-oss-120b`), OpenRouter | `LLM_FALLBACK_CHAIN` |
| **Bağımlılık Paketi** | `requirements-local.txt` (PyTorch, Transformers, ONNX) | `requirements.txt` (~110 MB hafif bulut paketi) | — |
| **Dosya Yükleme Limiti** | 25 MB (yapılandırılabilir) | 4 MB (Vercel 4,5 MB HTTP sınırına uyumlu) | `MAX_UPLOAD_MB` / `VITE_MAX_UPLOAD_MB` |
| **Çerez Güvenliği** | `http://localhost` (`COOKIE_SECURE=false`) | Otomatik HTTPS (`COOKIE_SECURE=true`) | `COOKIE_SECURE` |

---

## Temel Özellikler

- **Belge Yönetimi ve Önizleme:** `.pdf` ve `.docx` dosyalarının sürükle-bırak veya `+` menüsüyle yüklenmesi (SHA-256 içerik tekilleştirmesi), sağ panelde PDF ve `docx-preview` tabanlı görsel önizleme, yanıtlardaki `[1]` atıflarına tıklandığında ilgili belge parçasının ve skorlarının (`sim`, `rrf`, yerelde `rerank`) otomatik vurgulanması.
- **Çoklu Sohbet, Karma Arama ve `@` Hedefleme:**
  - Yeni sohbetlerin tek belge, çoklu belge veya tüm belgeler kapsamında başlatılabilmesi; mevcut sohbete `+` ile yeni belge eklenerek çoklu belgede **karma arama** yapılabilmesi.
  - Metin kutusunda `@` ile sorunun yalnızca o sohbete dahil belirli bir belgeye yönlendirilebilmesi.
  - Sol panelde bir belge seçildiğinde o belgeyle ilişkili sohbetlerin görsel olarak vurgulanması.
- **Canlı Yanıt Akışı (SSE Streaming) ve Hata Dayanıklılığı:** FastAPI `StreamingResponse` + native `ReadableStream` ile token token canlı yanıt akışı, yanıt üretilirken arka planda diğer sohbetlere geçiş (tamamlanana kadar silme koruması), atomik veritabanı kaydı ve RPM/RPD (`429`) limit hatalarında ilgili soru için **Tekrar dene** desteği.
- **Türkçe Sesli Dikte:** Tarayıcı içi Web Audio 16 kHz mono WAV dönüşümü ve canlı ses dalgası göstergesi; yerelde çevrimdışı **Telegram TinyASR (Zipformer2-TDT ONNX INT8)**, bulutta **Groq Whisper** üzerinden konuşma-metin dönüştürme.
- **Hibrit Arama ve Zengin Metin:** PostgreSQL `pgvector` (HNSW) + Türkçe `tsvector` tam metin aramasının **RRF (Reciprocal Rank Fusion)** ile birleştirilmesi (yerel kurulumda Cross-Encoder reranking destekli); Markdown, GFM tabloları, KaTeX matematik ifadeleri ve `prism-react-renderer` ile kod renklendirme.
- **Oturum Yönetimi ve Veri İzolasyonu:** `HttpOnly` JWT çerezi, Argon2 parola özetleme ve Supabase üzerinde RLS ile kullanıcı bazlı tam belge ve sohbet izolasyonu.

---

## Deney ve Değerlendirme Özetleri

- **Cross-Encoder Reranker Kıyaslaması (`chunk_experiments/07_reranker_eval.py`):** `mmarco-mMiniLMv2-L12-H384-v1` modeli, çok-belgeli (20 soru) ve tek-belgeli (15 soru) test setlerinin tamamında **35/35 (%100 Recall@1, MRR 1,00)** elde ederek `gte-multilingual-reranker-base` modeline kıyasla **4,3× daha hızlı** (~2,1 sn) ve **2× daha az RAM** ile yerel mimari için seçilmiştir.
- **Bölüm İçi Overlap (`chunk_experiments/06_overlap_eval.py`):** Aynı başlık altında `overlap=128` kullanımı parça sayısını artırmadan çok-belgeli R@1'i **%60 → %65**, tek-belgeli R@1'i **%73,3 → %80** seviyesine çıkarmıştır.
- **ONNX INT8 Kuantizasyon (`experiments/06_onnx_quantization/`):** `google/embeddinggemma-2` ONNX INT8 çıkarımı PyTorch FP32'ye kıyasla tekil sorgu gecikmesini **1,59×** düşürmüş (96,9 ms → 61,0 ms) ve **234 MB RAM** tasarrufu sağlamıştır.

---

## Teknoloji Yığını

- **Backend:** FastAPI (SSE `StreamingResponse`), PostgreSQL (`pgvector`, `psycopg 3`), Pydantic v2, PyJWT, `pwdlib` (Argon2), `pymupdf4llm`, `python-docx`, Google GenAI SDK, OpenAI-uyumlu LLM istemcisi; yerel modda ek olarak `sentence-transformers`, `onnxruntime`, `kaldi-native-fbank`.
- **Frontend:** React 19, Vite 8 (Rolldown), Tailwind CSS v4, React Router v7, TanStack Query, Zustand (`persist`), Web Audio API (16 kHz WAV & canlı ses dalgası), `react-markdown` + `rehype-katex`, `prism-react-renderer`, `docx-preview`.
- **Dağıtım (Canlı Demo):** Vercel Services (Vite frontend + FastAPI Python 3.12 backend, `dub1`) + Supabase PostgreSQL (`eu-west-1`).

---

## Kurulum ve Çalıştırma

### Seçenek A — Yerel Kurulum (Tam Mimari)

`.env.example` dosyasını `.env` olarak kopyalayıp yerel PostgreSQL bilgilerini, `JWT_SECRET_KEY` değerini ve API anahtarlarını doldurun (`EMBEDDING_PROVIDER=local`, `RERANKER_ENABLED=true`, `ASR_PROVIDER=local`):

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-local.txt
python -m backend.db.schema
```

Backend ve frontend servislerini iki ayrı terminalde başlatın:

```powershell
# Terminal 1 — FastAPI (http://127.0.0.1:8000)
uvicorn backend.api.main:app --reload

# Terminal 2 — React / Vite (http://localhost:5173)
cd frontend
npm install
npm run dev
```

*(İsteğe bağlı: Tamamen yerel LLM kullanmak isteyen kurulumlar için `LLM_PROVIDER=ollama` ve `OLLAMA_BASE_URL` ile Ollama bağlanabilir.)*

### Seçenek B — Bulut Dağıtımı (Vercel + Supabase)

Repo kökündeki [vercel.json](vercel.json), [api/index.py](api/index.py) ve hafif [requirements.txt](requirements.txt) dosyaları doğrudan Vercel Services dağıtımına hazırdır:

1. Supabase üzerinde `pgvector` eklentisi ve şema (`backend/db/schema.py` karşılığı + RLS) oluşturulur.
2. Vercel ortam değişkenlerinde şu değerler tanımlanır:
   - `DATABASE_URL` (Supabase Transaction Pooler URI, `?sslmode=require`)
   - `AUTO_INIT_DB=false`, `COOKIE_SECURE=true`
   - `EMBEDDING_PROVIDER=google`, `GOOGLE_EMBEDDING_MODEL=gemini-embedding-001`
   - `RERANKER_ENABLED=false`
   - `ASR_ENABLED=true`, `ASR_PROVIDER=groq`
   - `MAX_UPLOAD_MB=4`, `ASR_MAX_AUDIO_MB=4`, `VITE_MAX_UPLOAD_MB=4`
   - `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`

---

## Proje Yapısı ve Raporlar

```text
docrag/
├── api/                # Vercel Python Serverless Function giriş noktası (index.py)
├── backend/            # FastAPI (SSE + dikte), pgvector/FTS repository, parser, chunker, reranker, RAG/LLM/ASR servisleri
├── frontend/           # React 19 + TanStack Query + Zustand + Router v7 + Web Audio dikte istemcisi
├── experiments/        # EmbeddingGemma-2 Türkçe prefix, Matryoshka, dtype, CPU, XQuAD-tr ve ONNX INT8 deneyleri
├── chunk_experiments/  # Fixed-size, recursive, overlap ve Cross-Encoder reranker karşılaştırmaları
├── requirements.txt        # Bulut / Vercel için hafif bağımlılıklar (~110 MB)
├── requirements-local.txt  # Tam yerel ML + ONNX kurulumu için bağımlılıklar
└── vercel.json             # Vercel Services (Vite frontend + FastAPI backend) yönlendirme yapılandırması
```

- **Embedding Deney Raporu:** [experiments/REPORT.md](experiments/REPORT.md)
