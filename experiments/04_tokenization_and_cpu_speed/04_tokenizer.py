from transformers import AutoTokenizer

tok = AutoTokenizer.from_pretrained("google/embeddinggemma-2", local_files_only=True)

pairs = [
    ("kısa",
     "Kitap okumayı seviyorum.",
     "I love reading books."),
    ("orta",
     "Yarın toplantıya gelemeyeceğim.",
     "I won't be able to come to the meeting tomorrow."),
    ("eklemeli",
     "Evlerimizdekilerle konuşamadık.",
     "We could not talk with the ones in our houses."),
    ("uç",
     "Çekoslovakyalılaştıramadıklarımızdan mısınız?",
     "Are you one of those whom we could not make Czechoslovakian?"),
    ("uzun teknik",
     "Veritabanı bağlantı havuzu, her istek için yeni bir bağlantı açmak yerine önceden oluşturulmuş bağlantıları yeniden kullanarak uygulamanın yanıt süresini kısaltır ve sunucu üzerindeki yükü azaltır.",
     "A database connection pool shortens the application's response time and reduces the load on the server by reusing previously created connections instead of opening a new connection for every request."),
    ("sayı/terim",
     "PostgreSQL 15.6 sürümünde pgvector eklentisiyle HNSW indeksi oluşturdum.",
     "I created an HNSW index with the pgvector extension on PostgreSQL 15.6."),
]


def count(text):
    words = len(text.split())
    with_special = len(tok(text)["input_ids"])
    without_special = len(tok(text, add_special_tokens=False)["input_ids"])
    return words, with_special, without_special


stats = {"TR": [], "EN": []}

print(f"{'tür':<12}{'dil':<4}{'kelime':>7}{'tok(+özel)':>11}{'tok(özelsiz)':>13}{'tok/kelime':>11}")
for label, tr, en in pairs:
    for lang, text in (("TR", tr), ("EN", en)):
        w, t_with, t_without = count(text)
        ratio = t_without / w
        stats[lang].append(ratio)
        print(f"{label:<12}{lang:<4}{w:>7}{t_with:>11}{t_without:>13}{ratio:>11.2f}")

print()
for lang, ratios in stats.items():
    print(f"{lang} ortalama tok/kelime: {sum(ratios) / len(ratios):.2f}")

# Parçalara bak
for text in [pairs[3][1], pairs[5][1]]:
    ids = tok(text, add_special_tokens=False)["input_ids"]
    print()
    print(text)
    print(tok.convert_ids_to_tokens(ids))