import time
import torch
from datasets import load_dataset
from transformers import AutoTokenizer
from sentence_transformers import SentenceTransformer

MODEL_NAME = "google/embeddinggemma-2"
tok = AutoTokenizer.from_pretrained(MODEL_NAME, local_files_only=True)
model = SentenceTransformer(
    MODEL_NAME,
    config_kwargs={"vision_config": None, "audio_config": None},
    model_kwargs={"dtype": torch.float32},
    local_files_only=True,
)
model.max_seq_length = 512

ds = load_dataset("google/xquad", "xquad.tr", split="validation")
subset = sorted(set(ds["context"]))[:40]
prefix = model.prompts["Document"]
tokens = sum(len(tok(prefix + p)["input_ids"]) for p in subset)

for n in (4, 6, 8):
    torch.set_num_threads(n)
    model.encode(subset[:4], prompt_name="Document", show_progress_bar=False)  # ısınma
    t = time.perf_counter()
    model.encode(subset, prompt_name="Document", batch_size=8, show_progress_bar=False)
    dt = time.perf_counter() - t
    print(f"thread={n}: {dt:.1f}s | {tokens / dt:.0f} token/sn")