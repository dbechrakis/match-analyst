# Profiles the running production stack while the model writes a report.
# Needs: docker compose -f deploy\compose.prod.yaml up -d, and evals\profile_request.json
# (python -m scripts.make_profile_request). Result is printed and saved to evals\profile_prod.txt.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$compose = Join-Path $root 'deploy\compose.prod.yaml'
$request = Join-Path $root 'evals\profile_request.json'
$outFile = Join-Path $root 'evals\profile_prod.txt'
$llm = (docker compose -f $compose ps -q llm).Trim()
if (-not $llm) { throw 'llm container is not running' }

function To-MiB([string]$text) {
    $value = [double]($text -replace '[^0-9.]', '')
    if ($text -match 'GiB') { return $value * 1024 }
    if ($text -match 'KiB') { return $value / 1024 }
    return $value
}

$lines = @()
$lines += "Profile of the production stack, CPU only (i5-13420H, 15.6 GB RAM, no GPU)"
$lines += "Date: $(Get-Date -Format 'yyyy-MM-dd HH:mm') | model: Qwen3-4B-Instruct-2507 Q4_K_M | ctx 8192 | prompt cache off"
$lines += ""
$lines += "Idle (docker stats, before the requests):"
$lines += (docker stats --no-stream --format "  {{.Name}}: CPU {{.CPUPerc}}, memory {{.MemUsage}}")

# Sample docker stats in the background while the requests run
$sampler = Start-Job -ScriptBlock {
    while ($true) {
        docker stats --no-stream --format "{{.Name}};{{.CPUPerc}};{{.MemUsage}}"
        Start-Sleep -Seconds 1
    }
}

$runs = @()
foreach ($i in 1..2) {
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    $raw = Get-Content $request -Raw | docker exec -i $llm curl -s http://127.0.0.1:8081/v1/chat/completions -H "Content-Type: application/json" --data-binary "@-"
    $watch.Stop()
    $r = $raw | ConvertFrom-Json
    $runs += [pscustomobject]@{
        Run = $i
        PromptTokens = $r.timings.prompt_n
        TimeToFirstTokenS = [math]::Round($r.timings.prompt_ms / 1000, 1)
        PromptTokPerS = [math]::Round($r.timings.prompt_per_second, 1)
        GeneratedTokens = $r.timings.predicted_n
        GenTokPerS = [math]::Round($r.timings.predicted_per_second, 1)
        TotalS = [math]::Round($watch.Elapsed.TotalSeconds, 1)
    }
}

Stop-Job $sampler
$samples = Receive-Job $sampler | Where-Object { $_ -match ';' }
Remove-Job $sampler -Force

$lines += ""
$lines += "Requests (full report, same prompt twice, cache off). TTFT = prompt processing time:"
$lines += ($runs | Format-Table -AutoSize | Out-String).TrimEnd()
$lines += ""
$lines += "Peak during the requests (docker stats samples):"
$parsed = $samples | ForEach-Object {
    $p = $_ -split ';'
    [pscustomobject]@{ Name = $p[0]; Cpu = [double]($p[1] -replace '%', ''); MemMiB = To-MiB (($p[2] -split '/')[0]) }
}
foreach ($g in ($parsed | Group-Object Name)) {
    $cpu = ($g.Group | Measure-Object Cpu -Maximum).Maximum
    $mem = ($g.Group | Measure-Object MemMiB -Maximum).Maximum
    $lines += ("  {0}: peak CPU {1}%, peak memory {2} MiB ({3} samples)" -f $g.Name, [math]::Round($cpu, 0), [math]::Round($mem, 0), $g.Count)
}

$lines | Set-Content -Path $outFile -Encoding ascii
$lines
Write-Host "`nsaved evals\profile_prod.txt"
