"""Replay a recorded WAV through the full pipeline (real ASR engine -> streaming -> tracker).

This is the main measurement tool for the target machine.  Examples:

  # what the system concludes about a recitation, plus timing
  python backend/tools/replay_wav.py --wav userdata/audio/abc123.wav --text risala_jamia

  # with ground truth: what was ACTUALLY said (to measure ASR WER) and which words were
  # deliberately wrong (to measure error-detection precision/recall)
  python backend/tools/replay_wav.py --wav take1.wav --text risala_jamia \
      --start intro.u1.w1 --end intro.u1.w20 \
      --said "وبعد فهذه مسائل مفصلة من بعض كتب ..." --wrong intro.u1.w4

Processing is paced like a live session (chunks of 100 ms; inference whenever the streaming
layer asks for it) but runs as fast as the engine allows unless --realtime is given.
Results are written to reports/replay-<timestamp>.json.  Nothing here is estimated: every
number in the report is measured on the machine that runs it.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import numpy as np  # noqa: E402
from rapidfuzz.distance import Levenshtein  # noqa: E402

from mateen_asr.audio import SAMPLE_RATE, read_wav, resample  # noqa: E402
from mateen_asr.streaming import StreamConfig, StreamingRecognizer  # noqa: E402
from mateen_core.matn import Library  # noqa: E402
from mateen_core.normalize import tokenize_asr  # noqa: E402
from mateen_core.tracker import INCORRECT, HypWord, RecitationTracker, TrackerConfig  # noqa: E402


def gpu_memory_mb() -> int | None:
    if not shutil.which("nvidia-smi"):
        return None
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout.strip().splitlines()
        return int(out[0]) if out else None
    except Exception:
        return None


def wer(ref: list[str], hyp: list[str]) -> float | None:
    if not ref:
        return None
    return Levenshtein.distance(ref, hyp) / len(ref)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", required=True)
    ap.add_argument("--text", required=True, help="matn id")
    ap.add_argument("--start", help="first word id (default: start of text)")
    ap.add_argument("--end", help="last word id")
    ap.add_argument("--engine", default="faster-whisper", choices=["faster-whisper", "nemo"])
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--device", default="auto")
    ap.add_argument("--compute-type", default="auto")
    ap.add_argument("--beam", type=int, default=3)
    ap.add_argument("--said", help="transcript of what was actually said (for ASR WER)")
    ap.add_argument("--wrong", nargs="*", default=[], help="word ids that were deliberately recited wrong/omitted")
    ap.add_argument("--realtime", action="store_true", help="feed audio at real-time speed")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--model-dir", default=os.environ.get("MATEEN_MODEL_DIR", str(ROOT / "models")),
                    help="model cache folder (default: ./models, as used by download-model.ps1)")
    ap.add_argument("--offline", action="store_true", help="never download a model")
    args = ap.parse_args()

    lib = Library(ROOT / "data" / "matn", ROOT / "userdata" / "imports")
    matn = lib.get(args.text)
    passage = matn.passage(args.start, args.end)
    audio, sr = read_wav(args.wav)
    if sr != SAMPLE_RATE:
        audio = resample(audio, sr, SAMPLE_RATE)

    gpu0 = gpu_memory_mb()
    t_load = time.perf_counter()
    if args.engine == "faster-whisper":
        from mateen_asr.engines.faster_whisper_engine import FasterWhisperConfig, FasterWhisperEngine
        engine = FasterWhisperEngine(FasterWhisperConfig(model=args.model, device=args.device,
                                                         compute_type=args.compute_type, beam_size=args.beam,
                                                         download_root=args.model_dir,
                                                         local_files_only=args.offline))
    else:
        from mateen_asr.engines.nemo_engine import NemoFastConformerEngine
        engine = NemoFastConformerEngine(device=args.device)
    load_s = time.perf_counter() - t_load
    gpu1 = gpu_memory_mb()

    rec = StreamingRecognizer(engine, StreamConfig())
    tr = RecitationTracker(passage, TrackerConfig(strict=args.strict))
    chunk = SAMPLE_RATE // 10
    infer_ms: list[float] = []
    commit_lag: list[float] = []   # audio time when a word was committed minus its end time
    first_seen: dict[int, float] = {}
    wall0 = time.perf_counter()
    gpu_peak = gpu1

    def apply(u, audio_now: float) -> None:
        tr.add_committed([HypWord(w.text, w.norm, w.start, w.end, w.prob) for w in u.committed])
        tr.set_partial([HypWord(w.text, w.norm, w.start, w.end, w.prob, committed=False) for w in u.partial])
        if u.endpoint:
            tr.mark_endpoint()
        for w in u.committed:
            commit_lag.append(audio_now - w.end)
        snap = tr.snapshot()
        for w in snap["words"]:
            if w["s"] != "hidden" and w["i"] not in first_seen:
                first_seen[w["i"]] = audio_now

    for k in range(0, len(audio), chunk):
        rec.push_audio(audio[k:k + chunk])
        if args.realtime:
            target = wall0 + (k + chunk) / SAMPLE_RATE
            time.sleep(max(0.0, target - time.perf_counter()))
        if rec.ready():
            u = rec.process()
            if u.transcribed and rec.last_infer_ms is not None:
                infer_ms.append(rec.last_infer_ms)
                g = gpu_memory_mb()
                if g is not None:
                    gpu_peak = max(gpu_peak or 0, g)
            apply(u, rec.now)
    u = rec.finalize()
    apply(u, rec.now)
    tr.finalize()
    wall = time.perf_counter() - wall0
    snap = tr.snapshot()
    res = tr.results()

    report: dict = {
        "kind": "MEASURED on this machine (real audio, real ASR engine)",
        "wav": str(args.wav), "audio_sec": round(len(audio) / SAMPLE_RATE, 2),
        "text": args.text, "passage": [passage[0].id, passage[-1].id], "passage_words": len(passage),
        "engine": engine.info.__dict__, "model_load_sec": round(load_s, 2),
        "machine": {"platform": platform.platform(), "python": platform.python_version(),
                    "processor": platform.processor()},
        "gpu_mem_mb": {"before_load": gpu0, "after_load": gpu1, "peak_during_run": gpu_peak},
        "processing_wall_sec": round(wall, 2),
        "real_time_factor": round(wall / max(0.01, len(audio) / SAMPLE_RATE), 3),
        "inference_ms": {"calls": len(infer_ms),
                         "mean": round(float(np.mean(infer_ms)), 1) if infer_ms else None,
                         "p90": round(float(np.percentile(infer_ms, 90)), 1) if infer_ms else None,
                         "max": round(float(np.max(infer_ms)), 1) if infer_ms else None},
        "commit_lag_sec": {"mean": round(float(np.mean(commit_lag)), 2) if commit_lag else None,
                           "p90": round(float(np.percentile(commit_lag, 90)), 2) if commit_lag else None,
                           "note": "audio time between the end of a spoken word and its commit; add network + UI time"},
        "asr_transcript": snap["asr"]["committed"],
        "results": res,
        "word_states": [{"id": passage[w["i"]].id, "display": passage[w["i"]].display, "state": w["s"],
                         "heard": w.get("heard")} for w in snap["words"]],
    }
    if args.said:
        said = tokenize_asr(args.said)
        hyp = [w.norm for w in tr.committed]
        report["asr_wer_vs_said"] = round(wer(said, hyp), 4)
    if args.wrong:
        wrong = set(args.wrong)
        flagged = {passage[w["i"]].id for w in snap["words"] if w["s"] == INCORRECT}
        uncertain = {passage[w["i"]].id for w in snap["words"] if w["s"] == "uncertain"}
        tp = len(flagged & wrong)
        report["error_detection"] = {
            "deliberate_errors": sorted(wrong), "flagged_incorrect": sorted(flagged),
            "flagged_uncertain": sorted(uncertain),
            "precision": round(tp / len(flagged), 3) if flagged else None,
            "recall": round(tp / len(wrong), 3),
            "false_alerts": sorted(flagged - wrong),
            "missed_and_accepted": sorted(wrong - flagged - uncertain),
        }
    out_dir = ROOT / "reports"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"replay-{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("engine", "real_time_factor", "inference_ms", "commit_lag_sec",
                                             "gpu_mem_mb")}, ensure_ascii=False, indent=1))
    print("ASR:", report["asr_transcript"])
    print("accuracy:", res["accuracy"], "substitutions:", res["substitutions"], "omissions:", res["omissions"],
          "uncertain:", res["uncertain_words"])
    if "error_detection" in report:
        print("error detection:", json.dumps(report["error_detection"], ensure_ascii=False))
    print("report:", out)


if __name__ == "__main__":
    main()
