# Installation

## Requirements
| | Minimum | Recommended / tested |
|---|---|---|
| OS | Windows 10/11 (scripts); Linux/macOS from source (backend only) | Windows 11 |
| Python | 3.10 | 3.13 / 3.14 |
| GPU | none (CPU + `small` model) | NVIDIA, ≥ 4 GB VRAM, recent driver (CUDA 12) |
| RAM / disk | 8 GB / ~3 GB | 16 GB / ~4 GB |
| Browser | Chrome or Edge (AudioWorklet) | |
| Android app | Flutter ≥ 3.27 + Android SDK to build | |

## Windows
```powershell
git clone https://github.com/Username1234436930492678349876/mateen.git; cd mateen
Set-ExecutionPolicy -Scope Process Bypass
scripts\setup.ps1                 # -NoGpu to skip CUDA wheels, -Python "py -3.13" to choose Python
scripts\download-model.ps1        # or -Model small for CPU-only
scripts\start-backend.ps1 -Offline   # -Device cpu -Model small | -Lan | -Port N | -NoEngine
```
Open http://127.0.0.1:8765/. Run all checks with `scripts\run-tests.ps1` (`-SkipFlutter` to skip the app).

## Linux / macOS (backend from source)
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt          # + backend/requirements-gpu.txt on NVIDIA/Linux
cd backend && python -m mateen_server --model small --device cpu
```
The model downloads into `./models` on first start (or use `--offline` afterwards).

## Configuration
Command-line flags or environment variables (`MATEEN_*`), optionally from a `.env` file in the
repository root — see [`.env.example`](../.env.example).

## Android app
```powershell
scripts\start-backend.ps1 -Lan    # prints LAN address + access token; allow Python on *Private* networks only
scripts\build-android.ps1         # generates android/, patches the manifest, runs tests, builds a debug APK
```
Install the APK, open **الاتصال بالخادم** (Backend), enter the printed address and token. Phone and PC
must be on the same trusted Wi-Fi. The app has not yet been tested on a physical phone.

## Uninstall
Delete the folder. Your history lives in `userdata/`, models in `models/`; nothing is installed system-wide.
