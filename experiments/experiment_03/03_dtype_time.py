import torch
from sentence_transformers import SentenceTransformer
import time
import statistics


MODEL_NAME = "google/embeddinggemma-2"
REPEATS = 5


docs = [
    "Dünya geoit şeklindedir.",
    "Mimar Sinan, Süleymaniye Camii'nin inşasını 1557 yılında tamamladı.",
    "Mimar Sinan, Osmanlı'da hassa başmimarı olarak 50 yıl görev yaptı.",
    "Mimar Sinan, Kayseri'nin Ağırnas kasabasında doğmuştur.",
    "İş sağlığı dersinin vizesinden 85 aldım.",
    "Benim adım muhammed.",
    "Bilgisayar Mühendisliği 4. sınıf öğrencisiyim.",
    "Veritabanına bağlanamıyorum.",
    "DB connection fails.",
    "Menemen, yumurta, domates ve biberden oluşur.",
    "Duplantis olimpiyatlarda sırıkla atlama dünya rekoru sahibidir.",
    "Yapay zeka çalışmalarında en çok Python dili kullanılır.",
    "Piton sanılanın aksine zehirsiz bir yılandır ama avlarını boğarak öldürürler.",
]


queries = [
    "Gezegenimizin biçimi nasıldır?",
    "Süleymaniye Camii'nin yapımı hangi tarihte sona erdi?",
    "Sarayın en üst düzey mimarlık görevini yarım asır boyunca kim yürüttü?",
    "Mimar Sinan'ın memleketi neresidir?",
    "Ara sınav notum kaçtı?",
    "İsmin ne?",
    "Üniversitede hangi bölümü okuyorsun?",
    "Database connection error",
    "Sunucudaki veriye erişim hatası alıyorum",
    "Kahvaltılık sıcak yemeğin malzemeleri nelerdir?",
    "Atletizmde rekor kıran sporcu kim?",
    "Makine öğrenmesi için en popüler yazılım dili hangisi?",
    "Avını sıkarak avlanan sürüngen hangisidir?",
]


def benchmark(dtype):
    print(f"\n-- {dtype} --")

    # model yükleme
    model = SentenceTransformer(
        MODEL_NAME,
        config_kwargs={"vision_config": None, "audio_config": None},
        model_kwargs={"dtype": dtype},
        local_files_only=True
    )

    # Warm-up
    model.encode(
        ["Warm-up document"],
        prompt_name="Document"
    )

    model.encode(
        ["Warm-up query"],
        prompt_name="SearchQuery"
    )

    doc_times = []
    query_times = []

    # tekrarlı ölçüm
    for r in range(REPEATS):
        
        # document embedding

        start = time.perf_counter()

        embedded_docs = model.encode(docs, prompt_name="Document")

        doc_elapsed = time.perf_counter() - start

        # query embedding

        start = time.perf_counter()

        embedded_queries = model.encode(queries, prompt_name="SearchQuery")

        query_elapsed = time.perf_counter() - start

        doc_times.append(doc_elapsed)
        query_times.append(query_elapsed)

        print(
            f"Run {r+1}: "
            f"Docs={doc_elapsed:.4f}s | "
            f"Queries={query_elapsed:.4f}s"
        )

        # 4. Sonuçlar
    print("\nRESULTS")
    print(f"Document Average: {statistics.mean(doc_times):.4f}s")
    print(f"Query Average:    {statistics.mean(query_times):.4f}s")
    print(
        f"Total Average:    "
        f"{statistics.mean(doc_times) + statistics.mean(query_times):.4f}s"
    )

    del model

benchmark(torch.float32)
benchmark(torch.bfloat16)
