"""Telegram TinyASR (Zipformer2 + TDT + LSTM Decoder ONNX INT8) yerel Türkçe dikte servisi."""

from __future__ import annotations

from pathlib import Path
import threading
from typing import Any

import numpy as np

from backend.config import settings


class ASRNotReadyError(RuntimeError):
    """Dikte modeli devre dışı veya diskte henüz indirilmemiş."""


def _split_on_silence(audio: np.ndarray, rate: int = 16000):
    """25 saniyeden uzun kayıtları 15-25 sn arasındaki en sessiz noktadan böler."""
    win = rate // 5
    while len(audio) > 25 * rate:
        start = 15 * rate
        end = 25 * rate
        energies = [
            float(np.square(audio[j : j + win]).mean())
            for j in range(start, end, win)
        ]
        cut = start + int(np.argmin(energies)) * win + win // 2
        yield audio[:cut]
        audio = audio[cut:]
    yield audio


class ASRService:
    """Yerel Telegram TinyASR Türkçe ONNX INT8 (Zipformer2-TDT) konuşma-metin servisi."""

    _REQUIRED_FILES = (
        "encoder.int8.onnx",
        "decoder.int8.onnx",
        "joiner.int8.onnx",
        "tokens.txt",
    )

    def __init__(
        self,
        enabled: bool | None = None,
        provider: str | None = None,
        repo_dir: str | None = None,
        model_subdir: str | None = None,
    ) -> None:
        self.enabled = settings.asr_enabled if enabled is None else enabled
        self.provider = (provider or settings.asr_provider).strip().lower()
        self.repo_dir = Path(repo_dir or settings.asr_repo_dir).resolve()
        self.model_subdir = model_subdir or settings.asr_model_subdir
        self.model_dir = (self.repo_dir / self.model_subdir).resolve()
        self.groq_model = settings.groq_asr_model

        self._lock = threading.Lock()
        self._encoder: Any = None
        self._decoder: Any = None
        self._joiner: Any = None
        self._tokens: dict[int, str] = {}
        self._vocab_size: int = 0
        self._context_size: int = 2
        self._lstm_hidden: int = 512

    @property
    def model_label(self) -> str:
        if self.provider == "groq":
            return f"groq/{self.groq_model}"
        return f"tinyasr-onnx/{self.model_subdir}"

    @property
    def is_ready(self) -> bool:
        """Aktif sağlayıcı (groq veya yerel ONNX INT8) kullanıma hazır mı?"""
        if not self.enabled:
            return False
        if self.provider == "groq":
            return bool(settings.groq_api_key.strip())
        if not self.model_dir.is_dir():
            return False
        return all((self.model_dir / name).is_file() for name in self._REQUIRED_FILES)

    def status_info(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "ready": self.is_ready,
            "model": self.model_label,
            "model_dir": "cloud:groq" if self.provider == "groq" else str(self.model_dir),
        }

    def _ensure_loaded_locked(self) -> None:
        if self._encoder is not None:
            return

        if not self.enabled:
            raise ASRNotReadyError("Dikte özelliği yapılandırmada devre dışı (ASR_ENABLED=false).")

        if not self.is_ready:
            raise ASRNotReadyError(
                f"Dikte modeli hazır değil. Beklenen konum: {self.model_dir}"
            )

        import onnxruntime as ort

        enc_opts = ort.SessionOptions()
        enc_opts.inter_op_num_threads = 1
        enc_opts.intra_op_num_threads = max(1, min(4, settings.cpu_num_threads))

        step_opts = ort.SessionOptions()
        step_opts.inter_op_num_threads = 1
        step_opts.intra_op_num_threads = 1

        self._encoder = ort.InferenceSession(
            str(self.model_dir / "encoder.int8.onnx"),
            sess_options=enc_opts,
            providers=["CPUExecutionProvider"],
        )
        self._decoder = ort.InferenceSession(
            str(self.model_dir / "decoder.int8.onnx"),
            sess_options=step_opts,
            providers=["CPUExecutionProvider"],
        )
        self._joiner = ort.InferenceSession(
            str(self.model_dir / "joiner.int8.onnx"),
            sess_options=step_opts,
            providers=["CPUExecutionProvider"],
        )

        dec_meta = self._decoder.get_modelmeta().custom_metadata_map
        self._vocab_size = int(dec_meta.get("vocab_size", "2080"))
        self._context_size = int(dec_meta.get("context_size", "2"))
        self._lstm_hidden = int(dec_meta.get("lstm_hidden", "512"))

        tokens: dict[int, str] = {}
        with (self.model_dir / "tokens.txt").open(encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line:
                    continue
                token, idx = line.rsplit(" ", 1)
                tokens[int(idx)] = token
        self._tokens = tokens

    def _compute_fbank(self, audio_16k: np.ndarray) -> np.ndarray:
        import kaldi_native_fbank as knf

        opts = knf.FbankOptions()
        opts.frame_opts.dither = 0
        opts.frame_opts.snip_edges = False
        opts.mel_opts.num_bins = 80
        opts.mel_opts.high_freq = -400
        fbank = knf.OnlineFbank(opts)
        fbank.accept_waveform(16000, audio_16k)
        fbank.input_finished()

        n_frames = fbank.num_frames_ready
        feats = np.empty((n_frames, fbank.dim), dtype=np.float32)
        for i in range(n_frames):
            feats[i] = fbank.get_frame(i)
        return feats

    def _decode_chunk_locked(self, audio_16k: np.ndarray) -> str:
        if len(audio_16k) < 1600:  # < 0.1 sn
            return ""

        feats = self._compute_fbank(audio_16k)
        if len(feats) == 0:
            return ""

        x = feats[None, :, :]
        x_lens = np.array([len(feats)], dtype=np.int64)
        enc_out, enc_lens = self._encoder.run(None, {"x": x, "x_lens": x_lens})
        frames = enc_out[0, : int(enc_lens[0])]

        if len(frames) == 0:
            return ""

        # Başlangıç durumu: context = [-1, 0], tok = 0 (SOS/blank), sıfır LSTM durumu
        ctx = [-1] * (self._context_size - 1) + [0]
        h = np.zeros((1, 1, self._lstm_hidden), dtype=np.float32)
        c = np.zeros((1, 1, self._lstm_hidden), dtype=np.float32)

        dec_out, h, c = self._decoder.run(
            None,
            {
                "y": np.array([ctx], dtype=np.int64),
                "tok": np.array([0], dtype=np.int64),
                "h_in": h,
                "c_in": c,
            },
        )

        ids: list[int] = []
        t = 0
        repeats = 0
        total_frames = len(frames)
        vocab_size = self._vocab_size

        while t < total_frames:
            logits = self._joiner.run(
                None,
                {
                    "encoder_out": frames[t : t + 1],
                    "decoder_out": dec_out,
                },
            )[0][0]

            token = int(logits[:vocab_size].argmax())
            durations = logits[vocab_size:]

            if token == 0:
                step = 1 + int(durations[1:].argmax())
            else:
                step = int(durations.argmax())
                ids.append(token)
                ctx = ctx[1:] + [token]
                dec_out, h, c = self._decoder.run(
                    None,
                    {
                        "y": np.array([ctx], dtype=np.int64),
                        "tok": np.array([token], dtype=np.int64),
                        "h_in": h,
                        "c_in": c,
                    },
                )

            repeats = repeats + 1 if step == 0 else 0
            if repeats >= 5:
                step = 1
                repeats = 0
            t += step

        return "".join(self._tokens.get(i, "") for i in ids).replace("\u2581", " ").strip()

    def _transcribe_groq(self, audio_path: Path) -> str:
        api_key = settings.groq_api_key.strip()
        if not api_key:
            raise ASRNotReadyError("ASR_PROVIDER=groq için GROQ_API_KEY tanımlı olmalıdır.")

        from openai import OpenAI

        client = OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=api_key,
            max_retries=1,
            timeout=30.0,
        )
        with audio_path.open("rb") as audio_file:
            resp = client.audio.transcriptions.create(
                model=self.groq_model,
                file=audio_file,
                language="tr",
            )
        return (getattr(resp, "text", "") or "").strip()

    def transcribe_file(self, audio_path: Path) -> str:
        """WAV ses dosyasını aktif sağlayıcıya göre (Groq Whisper veya yerel TinyASR) Türkçe metne çevirir."""
        if not self.enabled:
            raise ASRNotReadyError("Dikte özelliği yapılandırmada devre dışı (ASR_ENABLED=false).")

        if self.provider == "groq":
            return self._transcribe_groq(audio_path)

        import soundfile as sf
        from scipy.signal import resample_poly

        audio, rate = sf.read(str(audio_path), dtype="float32", always_2d=True)
        if len(audio) == 0:
            return ""

        mono = audio.mean(axis=1).astype(np.float32)
        if rate != 16000:
            mono = resample_poly(mono, 16000, rate).astype(np.float32)

        with self._lock:
            self._ensure_loaded_locked()
            parts: list[str] = []
            for seg in _split_on_silence(mono, 16000):
                text = self._decode_chunk_locked(seg)
                if text:
                    parts.append(text)
            return " ".join(parts).strip()
