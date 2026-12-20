[CmdletBinding()]
param(
    [int]$IntervalMinutes = 60,
    [string]$Model = "qwen2.5-coder:1.5b"
)

if ($IntervalMinutes -lt 1) {
    throw "IntervalMinutes must be at least 1."
}

Write-Host "Ollama maintainer started. Refresh interval: $IntervalMinutes minute(s)."

while ($true) {
    & "$PSScriptRoot\ensure-ollama.ps1" -Model $Model
    Write-Host "Next refresh at $((Get-Date).AddMinutes($IntervalMinutes).ToString('HH:mm:ss'))."
    Start-Sleep -Seconds ($IntervalMinutes * 60)
}
