[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Command,

    [string[]]$Arguments = @(),

    [string]$Model = "qwen2.5-coder:1.5b"
)

& "$PSScriptRoot\ensure-ollama.ps1" -Model $Model

& $Command @Arguments

if ($LASTEXITCODE -ne 0) {
    throw "Command '$Command' failed with exit code $LASTEXITCODE."
}
