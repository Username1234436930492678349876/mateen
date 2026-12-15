# Shared helpers for Mateen scripts. Compatible with Windows PowerShell 5.1 and PowerShell 7.
$ErrorActionPreference = "Stop"
$Script:Root = Split-Path -Parent $PSScriptRoot
$Script:Backend = Join-Path $Root "backend"
$Script:Venv = Join-Path $Root ".venv"
$Script:VenvPy = Join-Path $Venv "Scripts\python.exe"
$Script:ModelDir = Join-Path $Root "models"

function Fail([string]$msg) {
    Write-Host ""
    Write-Host "ERROR: $msg" -ForegroundColor Red
    exit 1
}

function Require-Venv {
    if (-not (Test-Path $VenvPy)) { Fail "Python environment not found. Run scripts\setup.ps1 first." }
}

function Has-Command([string]$name) {
    return [bool](Get-Command $name -ErrorAction SilentlyContinue)
}
