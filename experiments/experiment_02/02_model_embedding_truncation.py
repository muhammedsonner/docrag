import torch
import numpy as np
from sentence_transformers import SentenceTransformer


model = SentenceTransformer(
        "google/embeddinggemma-2",
        config_kwargs={"vision_config": None, "audio_config": None},
        model_kwargs={"dtype": torch.float32},
        local_files_only=True,
        truncate_dim=256
) # parametrelerden otomatik olarak 256 boyutlu yapacak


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


embedded_docs = model.encode(docs, normalize_embeddings=True, prompt_name="Document") # encode esnasında normalizasyon uygulayacak
embedded_queries = model.encode(queries, normalize_embeddings=True, prompt_name="SearchQuery")

all_scores = model.similarity(embedded_queries, embedded_docs)

for q, scores in zip(queries, all_scores):
    print(f"Sorgu > '{q}'")
    for score, doc in sorted(zip(scores.tolist(), docs), reverse=True):
        print(f"{score:.4f} | {doc}")

