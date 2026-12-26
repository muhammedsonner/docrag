import statistics
import torch
from datasets import load_dataset
from transformers import AutoTokenizer
from sentence_transformers import SentenceTransformer

MODEL_NAME = "google/embeddinggemma-2"
tok = AutoTokenizer.from_pretrained(MODEL_NAME, local_files_only=True)


def n_tokens(text):
    return len(tok(text, add_special_tokens=False)["input_ids"])


# ---------- 1) Prefix'in token maliyeti ----------
model = SentenceTransformer(
    MODEL_NAME,
    config_kwargs={"vision_config": None, "audio_config": None},
    model_kwargs={"dtype": torch.float32},
    local_files_only=True,
)


print(model.prompts)  # ad -> önek metni

sample = "Kitap okumayı seviyorum."
base = n_tokens(sample)
for name, prefix in model.prompts.items():
    cost = n_tokens(prefix + sample) - base
    print(f"{name!r:<16} +{cost} token | {prefix!r}")

del model


# ---------- 2) Corpus'ta token / kelime oranı ----------
def measure(label, texts):
    words = [len(t.split()) for t in texts]
    toks = [n_tokens(t) for t in texts]
    print(f"\n{label}: {len(texts)} metin")
    print(f"  toplam kelime={sum(words)}, toplam token={sum(toks)}")
    print(f"  token/kelime (toplam/toplam) = {sum(toks) / sum(words):.2f}")
    print(f"  metin başına token: min={min(toks)}, medyan={statistics.median(toks):.0f}, "
          f"ort={statistics.mean(toks):.0f}, max={max(toks)}")


ds = load_dataset("google/xquad", "xquad.tr", split="validation")
paragraphs = sorted(set(ds["context"]))   # aynı paragraf birçok soruda tekrar eder
measure("XQuAD-tr paragraflar", paragraphs)
measure("XQuAD-tr sorular", ds["question"])