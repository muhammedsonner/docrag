# docrag

PDF ve DOCX belgelerini yerel olarak indeksleyen, kaynak atıflı (`[1]`) yanıtlar üreten, çok kullanıcılı ve kalıcı sohbet destekli **RAG (Retrieval-Augmented Generation)** uygulaması.

---

## Temel Özellikler

- **Belge Yönetimi ve Önizleme:** `.pdf` ve `.docx` dosyalarının sürükle-bırak veya `+` menüsüyle yüklenmesi (SHA-256 içerik tekilleştirmesi), sağ panelde PDF ve `docx-preview` tabanlı görsel önizleme, yanıtlardaki `[1]` atıflarına tıklandığında ilgili belge parçasının otomatik vurgulanması.
- **Çoklu Sohbet, Karma Arama ve `@` Hedefleme:**
  - Yeni sohbetlerin tek belge, çoklu belge veya tüm belgeler kapsamında başlatılabilmesi; mevcut sohbete yeni belge eklenerek çoklu belgede **karma arama** yapılabilmesi.
  - Metin kutusunda `@` ile sorunun doğrudan belirli bir belgeye yönlendirilebilmesi.
  - Sol panelde bir belge seçildiğinde o belgeyle ilişkili sohbetlerin görsel olarak vurgulanması.
- **Arka Plan İşleme ve Hata Dayanıklılığı:** Bir sohbette yanıt üretilirken diğer sohbetlere geçiş yapılabilmesi (yanıt tamamlanana kadar silme koruması), atomik `/ask` kaydı ve RPM/RPD (`429`) limit hatalarında ilgili soru için **Tekrar dene** desteği.
- **Hibrit Arama ve Zengin Metin Desteği:** Hibrit arama (`pgvector` + Türkçe FTS + RRF) veya saf vektör arama seçeneği; Markdown, GFM tabloları, KaTeX matematik ifadeleri ve `prism-react-renderer` ile çok-dilli kod renklendirme.
- **Oturum Yönetimi ve Veri İzolasyonu:** `HttpOnly` JWT çerezi ve Argon2 parola özetleme ile kullanıcı bazlı tam belge ve sohbet izolasyonu.

---

## Yapay Zeka Mimarisi ve Modeller

| Bileşen | Kullanılan Model / Teknoloji | Görev |
| :--- | :--- | :--- |
| **Embedding (Yerel)** | `google/embeddinggemma-2` (768d, Matryoshka) | Belge parçalarının ve sorguların yerel ortamda vektörleştirilmesi (`sentence-transformers`, `E5_doc` belge başlığı bağlamı) |
| **Vektör ve Metin Arama** | PostgreSQL 15 + `pgvector` (HNSW) + Türkçe `tsvector` | Kosinüs benzerliği ve tam metin aramasının **RRF (Reciprocal Rank Fusion)** ile birleştirilmesi |
| **Bulut LLM (Fallback Zinciri)** | Google Gemini (`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemma-4-26b-a4b-it`), Groq (`llama-3.3-70b-versatile`), OpenRouter (`openrouter/free`) | Otomatik sağlayıcı yedeklemesi ve istek bazlı sağlayıcı seçimi |
| **Alternatif Sağlayıcı (İsteğe Bağlı)** | Ollama (`gemma3:4b` vb.) | Tamamen yerel çalışmak isteyen kurulumlar için OpenAI-uyumlu isteğe bağlı alternatif |

---

## Planlanan Geliştirmeler

- **Cross-Encoder Reranker Entegrasyonu:** `Alibaba-NLP/gte-multilingual-reranker-base` ve `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` modellerinin kıyaslanarak retrieval sıralama aşamasına dahil edilmesi.
- **Chunking Overlap Değerlendirmesi:** Aynı bölüm içinde 64–100 token örtüşme (overlap) yapılandırmasının retrieval kalitesine etkisinin ölçülmesi.

---

## Teknoloji Yığını

- **Backend:** FastAPI, PostgreSQL 15 (`pgvector`, `psycopg 3`), Pydantic v2, PyJWT, `pwdlib` (Argon2), OpenAI-uyumlu LLM istemcisi.
- **Frontend:** React 19, Vite 8 (Rolldown), Tailwind CSS v4, React Router v7, TanStack Query, Zustand (`persist`), `react-markdown` + `rehype-katex`, `prism-react-renderer`, `docx-preview`.

---

## Kurulum ve Çalıştırma

### 1. Ortam Değişkenleri ve Veritabanı
`.env.example` dosyası `.env` olarak kopyalanır; PostgreSQL bağlantı bilgileri, `JWT_SECRET_KEY` ve aktif LLM sağlayıcı anahtarları yapılandırılır:

```powershell
Copy-Item .env.example .env
```

PostgreSQL üzerinde `docrag` veritabanı oluşturulduktan sonra bağımlılıklar kurulur ve şema başlatılır:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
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
├── backend/            # FastAPI uygulaması, pgvector/FTS repository, parser, chunker, RAG ve LLM servisleri
├── frontend/           # React 19 + TanStack Query + Zustand + Router v7 istemci uygulaması
├── experiments/        # EmbeddingGemma-2 Türkçe prefix, Matryoshka, dtype, CPU ve XQuAD-tr deneyleri
└── chunk_experiments/  # Fixed-size, recursive ve semantic chunking retrieval karşılaştırmaları
```

- **Embedding Deney Raporu:** [experiments/REPORT.md](experiments/REPORT.md)
