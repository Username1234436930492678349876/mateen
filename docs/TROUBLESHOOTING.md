# Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `setup.ps1` cannot be run ("running scripts is disabled") | Run once in that PowerShell window: `Set-ExecutionPolicy -Scope Process Bypass` (no admin; only for this window). |
| Python not found | Install Python 3.10 or newer (tested 3.13, 3.14) from python.org with "Add to PATH"; re-run setup. |
| Engine status stays "loading" for minutes | First start downloads the model (~1.6 GB). Run `scripts\download-model.ps1` beforehand; afterwards use `start-backend.ps1 -Offline`. |
| Log says "CUDA load failed … falling back to CPU" | GPU wheels missing or driver too old. `.\.venv\Scripts\pip install -r backend\requirements-gpu.txt`; update the NVIDIA driver; check `nvidia-smi`. Mixed CUDA installs on PATH can conflict — the backend prepends the pip-installed DLLs. |
| `cublas64_12.dll` / `cudnn_ops64_9.dll` not found | Same as above. Verify the folder `.venv\Lib\site-packages\nvidia\cublas\bin` exists. |
| Out of GPU memory | Use `-Model large-v3-turbo` (default) with int8_float16; close other GPU apps; or `-Device cpu -Model small`. |
| Words appear very late | Check `infer_ms` in the debug panel. > 1000 ms → CPU mode or a too-large model. Measure with `replay_wav.py`. |
| Many amber (uncertain) words | Recognizer unsure: microphone distance/noise, or the model struggles with classical vocabulary. Compare debug "committed" text with what you said. |
| Correct words shown red | Open debug → alignment table. See BETA_TESTING.md §D to decide between ASR / normalization / alignment. |
| Browser: microphone blocked | Use http://127.0.0.1:8765 (localhost is a secure context). Over a LAN IP, browsers block the microphone on plain HTTP — use the Android app on phones. |
| Android app: "not connected" | Backend must run with `-Lan`; phone and PC on the same Wi-Fi; enter the printed address incl. `http://` and port; allow Python through Windows Firewall for **Private** networks; Wi-Fi must be set to "Private" in Windows. |
| Android: access token rejected | Copy the token printed by the backend (also in `userdata\access_token.txt`). Deleting that file creates a new token on next start. |
| `flutter pub get` fails | Dependency constraints were written without access to pub.dev. Run `flutter pub upgrade --major-versions`, then `flutter analyze` and fix any API changes (most likely `record` or `file_picker`). |
| `flutter build apk` minSdk error | Set `minSdk = 23` in `flutter_app/android/app/build.gradle(.kts)`. |
| Library shows a text error | `/api/info` → `library_errors` shows which JSON file failed validation and why. |
| Recognition updates take ~20 s | A large model is running on the CPU (log warns about it). Use a GPU, or `-Device cpu -Model small` (≈2 s per update measured). |
| Gradle: "Unable to establish loopback connection" | Seen when building inside a sandboxed agent/terminal; run `scripts\build-android.ps1` from a normal PowerShell window. |
| `flutter analyze` lists `material.dart is deprecated` infos | Expected on Flutter ≥ 3.47; harmless. CI runs `flutter analyze --no-fatal-infos`. |
