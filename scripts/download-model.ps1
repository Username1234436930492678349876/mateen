<#
.SYNOPSIS
  Downloads a faster-whisper model into .\models (one-time, from Hugging Face).
.PARAMETER Model
  large-v3-turbo (default, ~1.6 GB, GPU) | medium | small (CPU-friendly) | large-v3
#>
param([string]$Model = "large-v3-turbo")
. "$PSScriptRoot\_common.ps1"
Require-Venv
New-Item -ItemType Directory -Force -Path $ModelDir | Out-Null
Write-Host "Downloading '$Model' into $ModelDir ..."
& $VenvPy -c "import sys; from faster_whisper.utils import download_model; p = download_model(sys.argv[1], cache_dir=sys.argv[2]); print('OK:', p)" $Model $ModelDir
if ($LASTEXITCODE -ne 0) { Fail "Model download failed. Check your internet connection (huggingface.co must be reachable)." }
