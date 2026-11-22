$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root 'models'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$file = 'Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
$url = "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/$file"
$sha = '3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597'
$target = Join-Path $dir $file
if (-not (Test-Path $target)) {
    curl.exe --fail --location --output "$target.part" $url
    if ($LASTEXITCODE -ne 0) { throw 'download failed' }
    Move-Item "$target.part" $target
}
$actual = (Get-FileHash $target -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $sha) { throw "hash mismatch: $actual" }
Write-Host "OK $file $actual"
