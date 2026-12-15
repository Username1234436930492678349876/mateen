<#
.SYNOPSIS
  Starts the Mateen backend.
.PARAMETER Lan
  Listen on the local network so the Android app can connect. Off by default (localhost only).
  Windows will ask whether to allow Python through the firewall: allow PRIVATE networks only.
.PARAMETER Model
  faster-whisper model name (default large-v3-turbo). CPU-only machines: small or medium.
.PARAMETER Device
  auto | cuda | cpu
.PARAMETER NoEngine
  Start without speech recognition (UI / simulated-input debugging only).
#>
param([switch]$Lan, [string]$Model = "large-v3-turbo", [ValidateSet("auto", "cuda", "cpu")][string]$Device = "auto",
      [int]$Port = 8765, [switch]$NoEngine, [switch]$Offline)
. "$PSScriptRoot\_common.ps1"
Require-Venv
$env:MATEEN_MODEL_DIR = $ModelDir
$env:PYTHONUTF8 = "1"
$argsList = @("-m", "mateen_server", "--port", "$Port", "--model", $Model, "--device", $Device)
if ($Lan) { $argsList += "--lan" }
if ($NoEngine) { $argsList += @("--engine", "none") }
if ($Offline) { $argsList += "--offline" }
Push-Location $Backend
try { & $VenvPy @argsList } finally { Pop-Location }
