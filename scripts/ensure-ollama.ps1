[CmdletBinding()]
param(
    [string]$Model = "qwen2.5-coder:1.5b",
    [string]$BaseUrl = "http://127.0.0.1:11434",
    [string]$OllamaExe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe",
    [int]$TimeoutSeconds = 30
)

function Test-OllamaServer {
    try {
        Invoke-RestMethod -Uri "$BaseUrl/api/version" -TimeoutSec 2 | Out-Null
        return $true
    }
    catch {
        return $false
    }
}

if (-not (Test-Path -LiteralPath $OllamaExe)) {
    throw "Ollama executable not found at '$OllamaExe'."
}

if (-not (Test-OllamaServer)) {
    Write-Host "Starting Ollama server..."
    $serverProcess = Start-Process `
        -FilePath $OllamaExe `
        -ArgumentList "serve" `
        -WindowStyle Hidden `
        -PassThru

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while (-not (Test-OllamaServer)) {
        if ($serverProcess.HasExited) {
            throw "Ollama server exited with code $($serverProcess.ExitCode)."
        }
        if ((Get-Date) -ge $deadline) {
            throw "Ollama server did not become ready within $TimeoutSeconds seconds."
        }
        Start-Sleep -Seconds 1
    }
}

$body = @{
    model = $Model
    prompt = "Reply with exactly OK."
    stream = $false
    keep_alive = -1
    options = @{
        num_predict = 1
    }
} | ConvertTo-Json -Depth 4

$response = Invoke-RestMethod `
    -Uri "$BaseUrl/api/generate" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body `
    -TimeoutSec $TimeoutSeconds

if (-not $response) {
    throw "Ollama returned no response while loading '$Model'."
}

Write-Host "Ollama ready: $Model is loaded with indefinite keep-alive."
