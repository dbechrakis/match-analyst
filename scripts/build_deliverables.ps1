# Builds the submission files in dist\ from the last commit (git archive), so only tracked files can
# end up in the zips: no .env, no model binary. Then checks the zips for forbidden
# files and secret-looking text. Run from the repository root after committing.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (git status --porcelain --untracked-files=no) {
    throw 'Uncommitted changes: commit first, git archive only packs the last commit.'
}

$dist = Join-Path $root 'dist'
if (Test-Path $dist) { Remove-Item $dist -Recurse -Force }
New-Item -ItemType Directory -Path $dist | Out-Null

# Development.zip, laid out as the assignment lists it: the source code as one zip, plus the loose
# development files (yaml, Dockerfile, requirements, devcontainer.json) and the scan outputs (Trivy, pip-audit).
$stage = Join-Path $dist '_dev'
New-Item -ItemType Directory -Path $stage | Out-Null
git archive --format=zip -o "$stage\source-code.zip" HEAD
if ($LASTEXITCODE -ne 0) { throw 'git archive failed (source code)' }
$devFiles = @('dev/compose.dev.yaml', 'dev/Dockerfile.dev', 'requirements.in', 'requirements.txt',
              'requirements-dev.in', 'requirements-dev.txt', '.devcontainer/devcontainer.json')
foreach ($f in $devFiles) {
    Copy-Item $f (Join-Path $stage (Split-Path $f -Leaf))
}
$scan = Join-Path $stage 'security-scans'
New-Item -ItemType Directory -Path $scan | Out-Null
Copy-Item 'security\*.txt' $scan
tar -a -c -f "$dist\Development.zip" -C $stage .
if ($LASTEXITCODE -ne 0) { throw 'tar failed (Development)' }
Copy-Item "$stage\source-code.zip" "$dist\_source-code-check.zip"
Remove-Item $stage -Recurse -Force

# Production.zip: what Dockerfile.prod and compose.prod.yaml need, plus README and EULA.
$prod = @('README.md', 'EULA.md', 'deploy', 'app', 'core', 'artifacts', 'data/processed', '.streamlit',
          'requirements.txt', 'scripts/fetch_model.ps1', '.dockerignore', '.gitattributes')
git archive --format=zip -o "$dist\Production.zip" HEAD @prod
if ($LASTEXITCODE -ne 0) { throw 'git archive failed (Production)' }

# Loose deliverables, if they exist yet.
foreach ($pair in @(@('EULA.md', 'EULA.md'), @('docs\Report.pdf', 'Report.pdf'),
                    @('docs\Presentation.pdf', 'Presentation.pdf'), @('docs\Demo.mp4', 'Demo.mp4'))) {
    if (Test-Path $pair[0]) { Copy-Item $pair[0] (Join-Path $dist $pair[1]) }
    else { Write-Host "missing (not built yet): $($pair[0])" -ForegroundColor Yellow }
}

# Safety check on the zips.
Add-Type -AssemblyName System.IO.Compression.FileSystem
$forbidden = '(^|/)\.env$|^models/|^data/raw/|\.gguf$|\.part$|\.pem$|\.key$'
$secret = 'gsk_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|GROQ_API_KEY[ \t]*=[ \t]*[A-Za-z0-9_-]{8,}'
$binary = '\.(parquet|joblib|png|jpg|pdf|mp4|zip)$'
$bad = 0
foreach ($name in 'Development.zip', 'Production.zip', '_source-code-check.zip') {
    $zip = [System.IO.Compression.ZipFile]::OpenRead((Join-Path $dist $name))
    try {
        foreach ($entry in $zip.Entries) {
            if ($entry.FullName.EndsWith('/')) { continue }
            if ($entry.FullName -match $forbidden) { Write-Host "FORBIDDEN in ${name}: $($entry.FullName)" -ForegroundColor Red; $bad++ }
            if ($entry.FullName -notmatch $binary) {
                $reader = New-Object System.IO.StreamReader($entry.Open())
                $text = $reader.ReadToEnd(); $reader.Close()
                if ($text -match $secret) { Write-Host "SECRET-LIKE TEXT in ${name}: $($entry.FullName)" -ForegroundColor Red; $bad++ }
            }
        }
        Write-Host ("{0}: {1} files" -f $name, $zip.Entries.Count)
    } finally { $zip.Dispose() }
}
Remove-Item (Join-Path $dist '_source-code-check.zip') -Force
if ($bad -gt 0) { throw "$bad problem(s) found, do not submit." }
Write-Host 'Zip check passed: no forbidden files, no secret-looking text.' -ForegroundColor Green

# Blackboard has three links: Report (PDF), Presentation (PDF), Code (ZIP). The code zip carries the rest.
$sub = Join-Path $dist 'submission'
New-Item -ItemType Directory -Path $sub | Out-Null
Copy-Item "$dist\Report.pdf" "$sub\Bechrakis_Final_Project_Report.pdf"
Copy-Item "$dist\Presentation.pdf" "$sub\Bechrakis_Final_Project_Presentation.pdf"
$codeFiles = @('Development.zip', 'Production.zip', 'EULA.md', 'Demo.mp4') | Where-Object { Test-Path (Join-Path $dist $_) }
tar -a -c -f "$sub\Bechrakis_Final_Project_Code.zip" -C $dist @codeFiles
if ($LASTEXITCODE -ne 0) { throw 'tar failed (Code)' }
Get-ChildItem $dist, $sub -File | Select-Object Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } }
