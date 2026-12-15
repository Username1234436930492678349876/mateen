"""EXPERIMENTAL - NVIDIA FastConformer (MSA + Classical Arabic) via NeMo.  UNTESTED.

Model: nvidia/stt_ar_fastconformer_hybrid_large_pcd_v1.0 (hybrid RNN-T/CTC, ~115M params).
NVIDIA's paper "Open Automatic Speech Recognition Models for Classical and Modern Standard
Arabic" (arXiv 2507.13977) reports state-of-the-art diacritized accuracy on Classical Arabic for
its unified model.  CTC decoding is non-autoregressive, which makes "fluent completion" of an
expected phrase much less likely than with Whisper - the main reason it is the first
alternative to evaluate.

Status in this repository: the adapter is written against the NeMo ``transcribe`` API but was
NOT run (Hugging Face and NGC were unreachable from the build environment, and NeMo is
heavyweight on Windows - WSL2 is recommended).  Word timestamps come from NeMo's
``timestamps=True`` output when available; otherwise words are spread evenly over the audio,
which degrades LocalAgreement and should be fixed before relying on this engine.
"""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path

import numpy as np

from ..audio import write_wav
from .base import EngineInfo, EngineWord

log = logging.getLogger(__name__)


class NemoFastConformerEngine:
    def __init__(self, model: str = "nvidia/stt_ar_fastconformer_hybrid_large_pcd_v1.0",
                 device: str = "auto", decoder: str = "ctc") -> None:
        import nemo.collections.asr as nemo_asr
        import torch  # noqa: F401

        self.model = nemo_asr.models.ASRModel.from_pretrained(model)
        if device == "auto":
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = self.model.to(device)
        self.model.eval()
        if hasattr(self.model, "change_decoding_strategy") and decoder == "ctc":
            try:
                self.model.change_decoding_strategy(decoder_type="ctc")
            except Exception as e:  # pragma: no cover
                log.warning("could not switch to CTC decoder: %s", e)
        self._tmp = Path(tempfile.mkdtemp(prefix="mateen_nemo_"))
        self.info = EngineInfo(
            name="nemo-fastconformer", model=model, device=device, streaming="pseudo",
            provides_confidence=False, provides_word_timestamps=True,
            notes="EXPERIMENTAL / UNTESTED. Offline model run in pseudo-streaming mode.",
        )

    def transcribe(self, audio: np.ndarray) -> list[EngineWord]:
        if audio.size < 1600:
            return []
        p = self._tmp / "chunk.wav"
        write_wav(p, audio)
        try:
            hyps = self.model.transcribe([str(p)], timestamps=True, verbose=False)
        except TypeError:
            hyps = self.model.transcribe([str(p)])
        h = hyps[0] if isinstance(hyps, list) else hyps
        if isinstance(h, list):  # some NeMo versions return (best, all)
            h = h[0]
        words: list[EngineWord] = []
        ts = getattr(h, "timestamp", None) or {}
        wts = ts.get("word") if isinstance(ts, dict) else None
        if wts:
            for w in wts:
                txt = (w.get("word") or w.get("char") or "").strip()
                if txt:
                    words.append(EngineWord(txt, float(w.get("start", 0.0)), float(w.get("end", 0.0)), 1.0))
            return words
        text = getattr(h, "text", h if isinstance(h, str) else "")
        toks = str(text).split()
        dur = audio.size / 16000
        for i, t in enumerate(toks):
            words.append(EngineWord(t, dur * i / max(1, len(toks)), dur * (i + 1) / max(1, len(toks)), 1.0))
        return words
