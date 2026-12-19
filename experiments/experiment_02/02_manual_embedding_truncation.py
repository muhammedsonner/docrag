import torch
import numpy as np
from sentence_transformers import SentenceTransformer


model = SentenceTransformer(
        "google/embeddinggemma-2", 
        config_kwargs={"vision_config": None, "audio_config": None}, #740M -> (270M Text) + (300M Audio) + (170M Vision) | Sadece Text Açık
        model_kwargs={"dtype": torch.float32},
        local_files_only=True) # internet yokken hugging face'e bağlanmaya çalışmaz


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


embedded_docs = model.encode(docs, prompt_name="Document")


# model encode esnasında 768 boyutunda bir vektör oluşturuyor.
# slicing ile ilk 256 boyutu aldık (elle kesme)
# bunun sonucunda 1 olan L2 normunu bozduk
# tekrar normalizasyon işleminin uygulanması gerekir ki eşitlik sağlansın
# eğer bir belgenin bilgileri ilk 256 boyutta daha yoğunsa onu öne çıkarır yanlılık olur. 


def normalize(emb_vector: np.ndarray) -> np.ndarray:
    norms = np.sqrt(np.sum(emb_vector**2, axis=-1, keepdims=True)) # axis = -1 'her zaman son eksen' olarak sabitliyor 1B ve 2B uyumlu
    return emb_vector / norms


# el ile 256 ya kestim
n_emb_docs = embedded_docs[:, :256]

# tekrar normalize edildi
n_emb_docs = normalize(n_emb_docs)

embedded_queries = model.encode(queries, prompt_name="SearchQuery")
n_emb_queries = normalize(embedded_queries[:, :256])

all_scores = n_emb_queries @ n_emb_docs.T

for q, scores in zip(queries, all_scores):
    print(f"Sorgu > '{q}'")
    for score, doc in sorted(zip(scores.tolist(), docs), reverse=True):
        print(f"{score:.4f} | {doc}")