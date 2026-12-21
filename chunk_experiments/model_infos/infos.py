import torch
from sentence_transformers import SentenceTransformer


model = SentenceTransformer(
    "google/embeddinggemma-2",
    config_kwargs={"vision_config": None, "audio_config": None},
    model_kwargs={"dtype": torch.float32},
    local_files_only=True
)

print("Model max_seq_length:", model.max_seq_length)

print("Tokenizer model_max_length:",
      model.tokenizer.model_max_length)

config = model[0].auto_model.config

print(config.text_config.max_position_embeddings)
print(config.text_config.sliding_window)