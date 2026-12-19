$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ModelsDir = Join-Path $RepoRoot "models"
New-Item -ItemType Directory -Force -Path $ModelsDir | Out-Null

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$PyExe = if (Test-Path $VenvPython) { $VenvPython } else { "python" }

Write-Host "Installing open-source Kokoro-ONNX TTS + soundfile using $PyExe..." -ForegroundColor Cyan
& $PyExe -m pip install "kokoro-onnx>=0.4.0" "soundfile>=0.12.1"

$ModelUrl = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
$VoicesUrl = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

$ModelPath = Join-Path $ModelsDir "kokoro-v1.0.onnx"
$VoicesPath = Join-Path $ModelsDir "voices-v1.0.bin"

if (-not (Test-Path $ModelPath)) {
    Write-Host "Downloading kokoro-v1.0.onnx (~310 MB)..." -ForegroundColor Cyan
    Invoke-WebRequest -Uri $ModelUrl -OutFile $ModelPath
} else {
    Write-Host "kokoro-v1.0.onnx already exists." -ForegroundColor Green
}

if (-not (Test-Path $VoicesPath)) {
    Write-Host "Downloading voices-v1.0.bin (~28 MB)..." -ForegroundColor Cyan
    Invoke-WebRequest -Uri $VoicesUrl -OutFile $VoicesPath
} else {
    Write-Host "voices-v1.0.bin already exists." -ForegroundColor Green
}

Write-Host "Done! Run 'python scripts/check_env.py' to verify." -ForegroundColor Green
