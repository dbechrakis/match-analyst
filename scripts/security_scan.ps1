# Trivy scans. Examples (from the repo root):
#   .\scripts\security_scan.ps1 -Mode repo
#   .\scripts\security_scan.ps1 -Mode image -Image match-analyst-dev:local -Name dev
# Results go to security\trivy-<name>.txt
param(
    [ValidateSet('repo', 'image', 'config')][string]$Mode = 'repo',
    [string]$Image = 'match-analyst-dev:local',
    [string]$Name = 'dev',
    [string]$Path = 'dev'
)
$ErrorActionPreference = 'Stop'

# Trivy 0.76.2, pinned by digest (pulled 2026-11-22)
$trivy = 'aquasec/trivy@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb'

$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root 'security'
$cache = 'trivy-cache:/root/.cache/'

if ($Mode -eq 'repo') {
    # Dependencies, secrets and Dockerfile/compose misconfigurations in the source tree
    docker run --rm -v $cache -v "${root}:/src:ro" -v "${out}:/out" $trivy fs `
        --scanners vuln,secret,misconfig `
        --skip-dirs "**/data" --skip-dirs "**/models" --skip-dirs "**/.git" `
        --output /out/trivy-repo.txt /src
    Write-Host "saved security\trivy-repo.txt"
}
elseif ($Mode -eq 'config') {
    # Dockerfile and compose misconfigurations in one folder, e.g. -Path dev or -Path deploy
    docker run --rm -v $cache -v "${root}:/src:ro" -v "${out}:/out" $trivy config `
        --output "/out/trivy-config-$Name.txt" "/src/$Path"
    Write-Host "saved security\trivy-config-$Name.txt"
}
else {
    # OS packages and Python packages inside a built image (needs the docker socket)
    docker run --rm -v $cache -v /var/run/docker.sock:/var/run/docker.sock -v "${out}:/out" $trivy image `
        --scanners vuln --severity HIGH,CRITICAL `
        --output "/out/trivy-$Name.txt" $Image
    Write-Host "saved security\trivy-$Name.txt"
}
