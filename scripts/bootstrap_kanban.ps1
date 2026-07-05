param(
    [string]$ConfigPath = ""
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $ConfigPath) {
    $ConfigPath = if ($env:CWT_CONFIG_PATH) { $env:CWT_CONFIG_PATH } else { "config\project.json" }
}
if (-not [System.IO.Path]::IsPathRooted($ConfigPath)) {
    $ConfigPath = Join-Path $Root $ConfigPath
}
$Project = Get-Content -Raw -LiteralPath $ConfigPath | ConvertFrom-Json
$KanbanPath = Join-Path $Root $Project.hermes.kanban_file
$Kanban = Get-Content -Raw -LiteralPath $KanbanPath | ConvertFrom-Json
$Workspace = "dir:$Root"
$HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $env:LOCALAPPDATA "hermes" }
$Hermes = (Get-Command hermes -ErrorAction SilentlyContinue).Source
if (-not $Hermes) {
    $Hermes = Join-Path $HermesHome "hermes-agent\venv\Scripts\hermes.exe"
}
if (-not (Test-Path -LiteralPath $Hermes)) {
    throw "Hermes is not installed."
}

& $Hermes kanban init
if ($LASTEXITCODE -ne 0) {
    throw "Failed to initialize native Hermes Kanban."
}

$TaskIds = @{}
foreach ($Task in $Kanban.tasks) {
    $Arguments = @(
        "kanban", "create", $Task.title,
        "--body", $Task.body,
        "--assignee", $Task.assignee,
        "--workspace", $Workspace,
        "--skill", $Task.skill,
        "--idempotency-key", $Task.idempotency_key,
        "--max-runtime", $Kanban.max_runtime,
        "--json"
    )
    foreach ($ParentName in $Task.parents) {
        if (-not $TaskIds.ContainsKey($ParentName)) {
            throw "Kanban parent '$ParentName' must appear before task '$($Task.name)'."
        }
        $Arguments += @("--parent", $TaskIds[$ParentName])
    }
    $Json = & $Hermes @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Hermes failed to create Kanban task: $($Task.title)"
    }
    $Result = $Json | ConvertFrom-Json
    $TaskIds[$Task.name] = $Result.id
}

Write-Output "Configured native Hermes Kanban workflow:"
foreach ($Task in $Kanban.tasks) {
    Write-Output "$($Task.name): $($TaskIds[$Task.name])"
}
