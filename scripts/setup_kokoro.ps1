$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ModelsDir = Join-Path $RepoRoot "models"
New-Item -ItemType Directory -Force -Path $ModelsDir | Out-Null

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$PyExe = if (Test-Path $VenvPython) { $VenvPython } else { "python" }

Write-Host "Installing open-source Kokoro-ONNX TTS + soundfile using $PyExe..." -ForegroundColor Cyan
& $PyExe -m pip install "kokoro-onnx>=0.4.0" "soundfile>=0.12.1" "requests>=2.31.0"
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

$DownloadPy = Join-Path $PSScriptRoot "download_kokoro.py"
& $PyExe $DownloadPy $ModelsDir
if ($LASTEXITCODE -ne 0) { throw "Model download failed" }

Write-Host "Done! Run '$PyExe scripts/check_env.py' to verify." -ForegroundColor Green
