"""Deney 06a: Yerel google/embeddinggemma-2 modelini ONNX FP32 ve INT8'e dönüştürür.

Çıktı dosyaları gitignore kapsamındaki `.hf_cache/embeddinggemma2_onnx/` klasörüne yazılır.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
import torch.nn as nn
import torch.nn.functional as F
from onnxruntime.quantization import QuantType, quantize_dynamic
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / ".hf_cache" / "embeddinggemma2_onnx"
MODEL_NAME = "google/embeddinggemma-2"


class EmbeddingGemma2TextOnnxWrapper(nn.Module):
    """EmbeddingGemma-2 metin kulesi + maskeli Mean Pooling + L2 Normalize tek grafiği."""

    def __init__(self, language_model: nn.Module) -> None:
        super().__init__()
        self.language_model = language_model

    def forward(
        self,
        input_ids: torch.Tensor,
        attention_mask: torch.Tensor,
    ) -> torch.Tensor:
        outputs = self.language_model(
            input_ids=input_ids,
            attention_mask=attention_mask,
            return_dict=True,
        )
        token_embeddings = outputs.last_hidden_state  # (B, T, 768)
        mask = attention_mask.unsqueeze(-1).to(token_embeddings.dtype)  # (B, T, 1)
        summed = torch.sum(token_embeddings * mask, dim=1)
        counts = torch.clamp(mask.sum(dim=1), min=1e-9)
        pooled = summed / counts
        return F.normalize(pooled, p=2, dim=-1)


def _dir_size_mb(paths: list[Path]) -> float:
    total = sum(p.stat().st_size for p in paths if p.exists())
    return total / (1024 * 1024)


def _model_files_for(onnx_path: Path) -> list[Path]:
    files = [onnx_path]
    data_path = Path(f"{onnx_path}.data")
    if data_path.exists():
        files.append(data_path)
    return files


def _cosine_verify(
    st_model: SentenceTransformer,
    onnx_path: Path,
    label: str,
) -> tuple[float, float]:
    sample_texts = [
        "Belge: Kontrol Raporu\n\nPostgreSQL üzerinde pgvector ve tsvector hibrit arama kullanılır.",
        "Projede veritabanı olarak neden MongoDB tercih edilmiştir?",
    ]
    prefixed = [
        f"title: none | text: {sample_texts[0]}",
        f"task: search result | query: {sample_texts[1]}",
    ]
    pt_embs = np.vstack(
        [
            st_model.encode(
                [sample_texts[0]],
                prompt_name="Document",
                normalize_embeddings=True,
                convert_to_numpy=True,
            ),
            st_model.encode(
                [sample_texts[1]],
                prompt_name="SearchQuery",
                normalize_embeddings=True,
                convert_to_numpy=True,
            ),
        ]
    )

    tok = st_model.tokenizer
    enc = tok(
        prefixed,
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="np",
    )

    sess_opts = ort.SessionOptions()
    sess_opts.intra_op_num_threads = 8
    sess = ort.InferenceSession(
        str(onnx_path),
        sess_options=sess_opts,
        providers=["CPUExecutionProvider"],
    )
    ort_out = sess.run(
        None,
        {
            "input_ids": enc["input_ids"].astype(np.int64),
            "attention_mask": enc["attention_mask"].astype(np.int64),
        },
    )[0]

    cos_sims = np.sum(pt_embs * ort_out, axis=-1)
    max_diff = float(np.max(np.abs(pt_embs - ort_out)))
    mean_cos = float(np.mean(cos_sims))
    print(f"  [{label}] PyTorch ile ortalama kosinüs benzerliği: {mean_cos:.6f} | maks |fark|: {max_diff:.6f}", flush=True)
    return mean_cos, max_diff


def main() -> None:
    torch.set_num_threads(8)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    fp32_path = OUT_DIR / "model_fp32.onnx"
    int8_path = OUT_DIR / "model_int8.onnx"

    print("1/4 Yerel google/embeddinggemma-2 (yalnızca metin, eager attention) yükleniyor...", flush=True)
    t0 = time.perf_counter()
    st_model = SentenceTransformer(
        MODEL_NAME,
        config_kwargs={"vision_config": None, "audio_config": None},
        model_kwargs={"dtype": torch.float32, "attn_implementation": "eager"},
        local_files_only=True,
    )
    st_model.max_seq_length = 512
    st_model.eval()
    print(f"    Yüklendi ({time.perf_counter() - t0:.1f} sn).", flush=True)

    auto_model = st_model[0].model
    lang_model = getattr(auto_model, "language_model", auto_model)
    lang_model.eval()
    wrapper = EmbeddingGemma2TextOnnxWrapper(lang_model).eval()

    # Dummy örnek girdi (batch=2, seq_len=16 -> dinamik eksenler için >1)
    tok = st_model.tokenizer
    dummy = tok(
        ["title: none | text: Merhaba dünya testi", "task: search result | query: Kısa soru"],
        padding=True,
        truncation=True,
        max_length=64,
        return_tensors="pt",
    )
    dummy_ids = dummy["input_ids"].to(torch.int64)
    dummy_mask = dummy["attention_mask"].to(torch.int64)

    # Eski dosyaları temizle
    for old in OUT_DIR.glob("model_*.onnx*"):
        old.unlink(missing_ok=True)

    print("2/4 ONNX FP32 dışa aktarımı başlatılıyor...", flush=True)
    t_exp = time.perf_counter()
    with torch.no_grad():
        try:
            batch_dim = torch.export.Dim("batch", min=1, max=64)
            seq_dim = torch.export.Dim("seq_len", min=1, max=512)
            torch.onnx.export(
                wrapper,
                (dummy_ids, dummy_mask),
                str(fp32_path),
                input_names=["input_ids", "attention_mask"],
                output_names=["sentence_embedding"],
                dynamic_shapes={
                    "input_ids": {0: batch_dim, 1: seq_dim},
                    "attention_mask": {0: batch_dim, 1: seq_dim},
                },
                opset_version=18,
                dynamo=True,
            )
            print(f"    ONNX FP32 (dynamo) dışa aktarıldı ({time.perf_counter() - t_exp:.1f} sn).", flush=True)
        except Exception as exc:
            print(f"    Dynamo export uyarısı ({exc}); legacy opset=17 ile deneniyor...", flush=True)
            for old in OUT_DIR.glob("model_fp32.onnx*"):
                old.unlink(missing_ok=True)
            torch.onnx.export(
                wrapper,
                (dummy_ids, dummy_mask),
                str(fp32_path),
                input_names=["input_ids", "attention_mask"],
                output_names=["sentence_embedding"],
                dynamic_axes={
                    "input_ids": {0: "batch", 1: "seq_len"},
                    "attention_mask": {0: "batch", 1: "seq_len"},
                },
                opset_version=17,
                dynamo=False,
            )
            print(f"    ONNX FP32 (legacy) dışa aktarıldı ({time.perf_counter() - t_exp:.1f} sn).", flush=True)

    # Eğer external data olarak kaydedilmiş ama < 1.8 GB ise tek dosyada birleştir (quantization için daha temiz)
    fp32_files = _model_files_for(fp32_path)
    fp32_mb = _dir_size_mb(fp32_files)
    print(f"    ONNX FP32 boyutu: {fp32_mb:.1f} MB ({[p.name for p in fp32_files]})", flush=True)

    if len(fp32_files) > 1 and fp32_mb < 1800:
        print("    Harici ağırlıklar tek .onnx dosyasında birleştiriliyor...", flush=True)
        merged = onnx.load(str(fp32_path), load_external_data=True)
        tmp_path = OUT_DIR / "_tmp_merged_fp32.onnx"
        onnx.save_model(merged, str(tmp_path), save_as_external_data=False)
        for f in fp32_files:
            f.unlink(missing_ok=True)
        shutil.move(str(tmp_path), str(fp32_path))
        fp32_files = _model_files_for(fp32_path)
        fp32_mb = _dir_size_mb(fp32_files)
        print(f"    Tek dosya FP32 boyutu: {fp32_mb:.1f} MB", flush=True)

    print("3/4 Dinamik INT8 quantization (MatMul + Gemm) uygulanıyor...", flush=True)
    t_q = time.perf_counter()
    quantize_dynamic(
        model_input=str(fp32_path),
        model_output=str(int8_path),
        weight_type=QuantType.QUInt8,
        op_types_to_quantize=["MatMul", "Gemm"],
        per_channel=True,
        reduce_range=False,
    )
    int8_mb = _dir_size_mb(_model_files_for(int8_path))
    print(
        f"    ONNX INT8 kaydedildi ({time.perf_counter() - t_q:.1f} sn) | "
        f"Boyut: {int8_mb:.1f} MB (FP32'ye göre {fp32_mb / max(int8_mb, 1):.2f}x küçülme)",
        flush=True,
    )

    print("4/4 Sayısal doğrulama (PyTorch vs ONNX FP32 vs ONNX INT8)...", flush=True)
    _cosine_verify(st_model, fp32_path, "ONNX FP32")
    _cosine_verify(st_model, int8_path, "ONNX INT8")
    print(f"\nTamamlandı. Çıktı dizini: {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
