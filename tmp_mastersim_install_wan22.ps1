$ErrorActionPreference = 'Stop'

$Root = 'C:\AI\Wan2.2'
$Repo = 'https://github.com/Wan-Video/Wan2.2.git'
$ModelDir = Join-Path $Root 'Wan2.2-TI2V-5B'
$VenvDir = Join-Path $Root '.venv'

Write-Host '== Wan2.2 install on MASTERSIM ==' -ForegroundColor Cyan

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
  throw 'git is required but not found in PATH.'
}
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
  throw 'Python launcher (py) is required but not found in PATH.'
}

New-Item -ItemType Directory -Force -Path $Root | Out-Null
Set-Location $Root

if (-not (Test-Path (Join-Path $Root '.git'))) {
  git clone $Repo $Root
} else {
  git -C $Root fetch --all --tags
  git -C $Root pull --ff-only
}

if (-not (Test-Path $VenvDir)) {
  py -3.12 -m venv $VenvDir
}

$Py = Join-Path $VenvDir 'Scripts\python.exe'
$Pip = Join-Path $VenvDir 'Scripts\pip.exe'

& $Py -m pip install --upgrade pip setuptools wheel

# Install PyTorch first. Adjust CUDA build if this machine differs.
& $Pip install --index-url https://download.pytorch.org/whl/cu128 torch torchvision torchaudio

# Install all non-flash-attn requirements first because flash-attn often fails on Windows.
$req = Get-Content (Join-Path $Root 'requirements.txt') | Where-Object { $_.Trim() -and $_ -notmatch '^flash_attn\s*$' }
$reqFile = Join-Path $env:TEMP 'wan22_requirements_no_flash.txt'
Set-Content -Path $reqFile -Value $req
& $Pip install -r $reqFile

# Optional: try flash-attn last; do not fail the whole install if it is unavailable on Windows.
try {
  & $Pip install flash_attn
  Write-Host 'flash_attn installed.' -ForegroundColor Green
} catch {
  Write-Warning 'flash_attn install failed on Windows; leaving it out for now.'
}

# Optional model downloader
& $Pip install "huggingface_hub[cli]"
if (-not (Test-Path $ModelDir)) {
  huggingface-cli download Wan-AI/Wan2.2-TI2V-5B --local-dir $ModelDir
}

Write-Host '== Basic verification ==' -ForegroundColor Cyan
& $Py -c "import torch; print('torch', torch.__version__); print('cuda', torch.cuda.is_available()); print('gpu', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'none')"

Write-Host '== Example run command ==' -ForegroundColor Cyan
Write-Host "$Py generate.py --task ti2v-5B --size 1280*704 --ckpt_dir $ModelDir --offload_model True --convert_model_dtype --t5_cpu --prompt 'A cinematic fashion film of a model walking through soft studio light.'"
