"""faster-whisper (CTranslate2) engine - the default engine.

Default model for an RTX 2050 (4 GB): ``large-v3-turbo`` with ``int8_float16``.
Published faster-whisper benchmarks (GitHub issue SYSTRAN/faster-whisper#1030, LibriSpeech)
report roughly 1.5 GB VRAM for large-v3-turbo int8 - an *external* figure, not measured on
the target machine.  CPU fallback: ``small`` or ``medium`` with ``int8``.

Anti-hallucination settings (do not change without re-running docs/BETA_TESTING.md tests):
  * initial_prompt=None, hotwords=None  - the reference text is never given to the model
  * condition_on_previous_text=False    - no self-reinforcing context across windows
  * temperature=0.0                     - no sampling fallback that invents fluent text
  * vad_filter=True                     - non-speech regions are removed before decoding
  * hallucination_silence_threshold     - skip text hallucinated over long silences
"""
from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass

import numpy as np

from .base import EngineInfo, EngineWord

log = logging.getLogger(__name__)


@dataclass
class FasterWhisperConfig:
    model: str = "large-v3-turbo"
    device: str = "auto"            # "cuda" | "cpu" | "auto"
    compute_type: str = "auto"      # "int8_float16" (GPU) | "int8" (CPU) | "float16" | "auto"
    beam_size: int = 3
    cpu_threads: int = 0
    download_root: str | None = None
    local_files_only: bool = False
    language: str = "ar"


def _resolve_device(cfg: FasterWhisperConfig) -> tuple[str, str]:
    device = cfg.device
    if device == "auto":
        try:
            import ctranslate2
            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"
    compute = cfg.compute_type
    if compute == "auto":
        compute = "int8_float16" if device == "cuda" else "int8"
    return device, compute


class FasterWhisperEngine:
    def __init__(self, cfg: FasterWhisperConfig | None = None) -> None:
        self.cfg = cfg or FasterWhisperConfig()
        if os.name == "nt":
            from ..cuda_windows import add_nvidia_dll_dirs
            add_nvidia_dll_dirs()
        from faster_whisper import WhisperModel

        device, compute = _resolve_device(self.cfg)
        log.info("loading faster-whisper model=%s device=%s compute=%s", self.cfg.model, device, compute)
        try:
            self.model = WhisperModel(self.cfg.model, device=device, compute_type=compute,
                                      cpu_threads=self.cfg.cpu_threads, download_root=self.cfg.download_root,
                                      local_files_only=self.cfg.local_files_only)
        except Exception as e:
            if device == "cuda":
                log.error("CUDA load failed (%s) - falling back to CPU int8. See docs/TROUBLESHOOTING.md", e)
                device, compute = "cpu", "int8"
                self.model = WhisperModel(self.cfg.model, device=device, compute_type=compute,
                                          cpu_threads=self.cfg.cpu_threads, download_root=self.cfg.download_root,
                                          local_files_only=self.cfg.local_files_only)
            else:
                raise
        if device == "cuda":
            # cuBLAS/cuDNN are only loaded on the first decode; a missing DLL would otherwise surface
            # in the middle of the user's first recitation, where there is no fallback.
            try:
                self._warm_up()
                log.info("CUDA warm-up decode OK")
            except Exception as e:
                log.error("CUDA inference failed during warm-up (%s) - falling back to CPU int8. "
                          "See docs/TROUBLESHOOTING.md", e)
                device, compute = "cpu", "int8"
                self.model = WhisperModel(self.cfg.model, device=device, compute_type=compute,
                                          cpu_threads=self.cfg.cpu_threads, download_root=self.cfg.download_root,
                                          local_files_only=self.cfg.local_files_only)
        self._lock = threading.Lock()
        notes = ("Pseudo-streaming: a growing audio buffer is re-transcribed and words are committed "
                 "once two consecutive hypotheses agree (LocalAgreement-2).")
        if device == "cpu" and self.cfg.model.startswith("large"):
            notes += (" WARNING: a large model on CPU is far too slow for live recitation; "
                      "use a GPU or a small model (scripts/start-backend.ps1 -Device cpu -Model small).")
            log.warning("large model %s running on CPU - expect several seconds per update", self.cfg.model)
        self.info = EngineInfo(
            name="faster-whisper", model=self.cfg.model, device=f"{device}/{compute}", streaming="pseudo",
            provides_confidence=True, provides_word_timestamps=True, notes=notes,
        )

    def _warm_up(self) -> None:
        """Run one real decode on 1 s of synthetic noise (output discarded; no text is involved)."""
        noise = (np.random.default_rng(0).standard_normal(16000) * 0.01).astype(np.float32)
        segments, _ = self.model.transcribe(noise, language=self.cfg.language, beam_size=1,
                                            temperature=0.0, vad_filter=False, without_timestamps=True)
        list(segments)  # the generator is lazy: consuming it forces the decode

    def transcribe(self, audio: np.ndarray) -> list[EngineWord]:
        if audio.size < 1600:  # < 0.1 s
            return []
        with self._lock:
            segments, _info = self.model.transcribe(
                audio,
                language=self.cfg.language,
                task="transcribe",
                beam_size=self.cfg.beam_size,
                best_of=1,
                temperature=0.0,
                condition_on_previous_text=False,
                initial_prompt=None,
                hotwords=None,
                word_timestamps=True,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 200},
                no_speech_threshold=0.6,
                log_prob_threshold=-1.0,
                compression_ratio_threshold=2.4,
                hallucination_silence_threshold=2.0,
                without_timestamps=False,
            )
            out: list[EngineWord] = []
            for seg in segments:
                for w in seg.words or []:
                    t = w.word.strip()
                    if t:
                        out.append(EngineWord(text=t, start=float(w.start), end=float(w.end),
                                              prob=float(w.probability)))
        return out
