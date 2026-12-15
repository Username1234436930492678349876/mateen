# Speech-recognition evaluation and model choice

Research done 2026-12-15. **No model was run in the build environment**: Hugging Face was
unreachable and there is no GPU, so everything below is either from published sources (cited)
or a reasoned recommendation. The numbers that matter must be measured on the target machine
with `backend/tools/replay_wav.py` (see BETA_TESTING.md).

## Target hardware
Windows · Intel Core Ultra 7 155H · 16 GB RAM · NVIDIA RTX 2050 (4 GB, Ampere) · Intel iGPU.

## Candidates

| Option | Classical/MSA Arabic | Streaming | Timestamps / confidence | 4 GB VRAM | Windows | License | Notes |
|---|---|---|---|---|---|---|---|
| **faster-whisper large-v3-turbo** (CTranslate2) | Good MSA; CA weaker than specialised models | Pseudo (re-transcribe window) | Word timestamps + word probability | Yes (int8_float16; a published community benchmark lists ≈1.5 GB memory for int8 — faster-whisper issue #1030; not measured here) | pip wheels, CUDA 12 via pip | MIT | **Default.** Turbo = large-v3 with 4 decoder layers instead of 32; much faster, small quality loss. |
| faster-whisper large-v3 | Somewhat better than turbo | Pseudo | Same | Tight (≈3 GB int8 in the same benchmark) | Same | MIT | Try if turbo's WER is poor; latency higher. |
| faster-whisper small / medium | Noticeably weaker | Pseudo | Same | Easy | Same | MIT | CPU fallback. |
| whisper.cpp | Same models as Whisper | Pseudo (has a stream example) | Token timestamps | Yes (also Vulkan/iGPU) | Native builds | MIT | Interesting for on-device phone builds later; no accuracy advantage. |
| **NVIDIA FastConformer hybrid PCD (`stt_ar_fastconformer_hybrid_large_pcd_v1.0`)** | Trained for MSA **and Classical Arabic**, with diacritics; NVIDIA reports SOTA diacritized CA accuracy (arXiv 2507.13977) | Model is offline; pseudo-streaming is cheap (~115M params) | CTC/RNNT timestamps; no per-word probability by default | Easily (≈115M-parameter "large" size) | NeMo is Linux-first → WSL2 recommended | CC-BY-4.0 (check model card) | **Best accuracy candidate to evaluate next.** CTC decoding is non-autoregressive → far less prone to "fluently completing" an expected phrase. Adapter written (`engines/nemo_engine.py`) but untested. |
| Quran-specialised models (tarteel-ai/whisper-*-ar-quran, FastConformer-Quran fine-tunes, Quran phoneme Zipformers) | Very strong on Qur'an, explicitly not intended for general Arabic | Some are streaming (Zipformer, sherpa-onnx) | Phonemes, not words (Zipformer) | Yes | sherpa-onnx | Several are **non-commercial** | Risky for mutun: a Qur'an-trained decoder is biased towards Qur'anic wording. Phoneme models are interesting for future pronunciation feedback. |
| Meta MMS / wav2vec2 / w2v-BERT Arabic CTC | Lower accuracy on the Open Universal Arabic ASR Leaderboard than the top Conformer/Whisper entries | Chunkable | Char timestamps | Yes | transformers | CC-BY-NC (MMS) / varies | Not prioritised. |
| sherpa-onnx streaming Zipformer (general Arabic text) | No well-established general Arabic *text* streaming model found | **Native streaming** | Yes | Yes | Excellent, incl. Android | Apache-2.0 runtime | Best long-term path for true on-device streaming once a suitable Arabic model exists or is trained. |

The Open Universal Arabic ASR Leaderboard (Wang et al., arXiv 2412.13788) benchmarks multi-dialect
Arabic; NVIDIA Conformer models rank above Whisper large-v3 there. Mutun recitation is closer to
MSA/CA read speech than to dialect, so NVIDIA's CA-specific paper is the more relevant evidence.

## Decision for the MVP
1. **Default: faster-whisper `large-v3-turbo`, `int8_float16` on the RTX 2050**, beam 3,
   `language="ar"`. Reasons: installs with pip on Windows, CUDA libraries come as pip wheels,
   word timestamps **and** word probabilities (needed for the uncertainty logic), fits in 4 GB.
2. **CPU fallback:** `small` or `medium` `int8` (`start-backend.ps1 -Device cpu -Model small`).
3. **First experiment after the beta:** NVIDIA FastConformer CA model under WSL2, compared on
   the same recordings with `replay_wav.py` (WER, false alerts, false acceptance).

## Genuine vs pseudo streaming
Mateen currently uses **pseudo-streaming**: a rolling buffer is re-transcribed every ~0.6 s;
words are committed when two consecutive hypotheses agree (LocalAgreement-2; Macháček et al.
2023), never when they touch the live edge of the audio, and always at a VAD endpoint. Partial
words are shown provisionally. This is not the same as a native streaming (transducer/CTC with
cache) model: latency depends on inference speed and on the agreement rule (typically one extra
step). Measured latency must come from `replay_wav.py` on the target machine.

## Anti-hallucination measures
* The engine interface accepts **audio only** — no prompt, no hotwords, no reference text
  (enforced by a test: `test_engine_interface_receives_audio_only`).
* `condition_on_previous_text=False`, `temperature=0.0`, `vad_filter=True`,
  `hallucination_silence_threshold=2.0`, compression-ratio and log-prob thresholds kept.
* Alignment is a separate deterministic algorithm; the reference is never shown to the ASR.
* Contextual biasing is **not** implemented. If it is ever added it must be evaluated for false
  acceptance with deliberately wrong recitations (BETA_TESTING.md, test B4).
