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
$ConfigPath = (Resolve-Path -LiteralPath $ConfigPath).Path
$Project = Get-Content -Raw -LiteralPath $ConfigPath | ConvertFrom-Json
$SourceEnv = Join-Path $Root ".env"
$HermesHome = if ($env:HERMES_HOME) {
    $env:HERMES_HOME
} else {
    Join-Path $env:LOCALAPPDATA "hermes"
}
$HermesAgentRoot = Join-Path $HermesHome "hermes-agent"
$Hermes = (Get-Command hermes -ErrorAction SilentlyContinue).Source
if (-not $Hermes) {
    $Hermes = Join-Path $HermesAgentRoot "venv\Scripts\hermes.exe"
}
$HermesPython = Join-Path $HermesAgentRoot "venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Hermes)) {
    throw "Hermes is not installed. Install the official NousResearch Hermes Agent first."
}
if (-not (Test-Path -LiteralPath $HermesPython)) {
    throw "Hermes Python environment was not found."
}
if (-not (Test-Path -LiteralPath $SourceEnv)) {
    throw "Missing $SourceEnv"
}

$TelegramConfigured = Select-String -LiteralPath $SourceEnv -Pattern '^\s*TELEGRAM_BOT_TOKEN\s*=\s*\S+' -Quiet
if ($TelegramConfigured) {
    $PreviousErrorPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $HermesPython -c "import telegram" 2>$null
    $TelegramImportExitCode = $LASTEXITCODE
    $ErrorActionPreference = $PreviousErrorPreference
    if ($TelegramImportExitCode -ne 0) {
        $Extra = $Project.hermes.messaging_extra
        & $HermesPython -m pip install -e "${HermesAgentRoot}[$Extra]"
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to install the configured Hermes messaging dependencies."
        }
    }
}

foreach ($Profile in $Project.hermes.profiles) {
    $Name = $Profile.name
    $ProfileHome = Join-Path $HermesHome "profiles\$Name"
    if (-not (Test-Path -LiteralPath $ProfileHome)) {
        & $Hermes profile create $Name --description $Profile.description --no-skills
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to create Hermes profile: $Name"
        }
    }

    $ProfileConfig = Join-Path $ProfileHome "config.yaml"
    & $HermesPython (Join-Path $Root "scripts\configure_hermes_yaml.py") $ProfileConfig $Root $ConfigPath
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to configure Hermes profile: $Name"
    }

    $ProfileEnv = Join-Path $ProfileHome ".env"
    if ($Profile.messaging_enabled) {
        Copy-Item -LiteralPath $SourceEnv -Destination $ProfileEnv -Force
    } else {
        $MessagingNames = @($Project.hermes.messaging_env_variables)
        $FilteredEnv = Get-Content -LiteralPath $SourceEnv | Where-Object {
            $Line = $_
            -not ($MessagingNames | Where-Object { $Line -match "^\s*$([regex]::Escape($_))\s*=" })
        }
        Set-Content -LiteralPath $ProfileEnv -Value $FilteredEnv -Encoding utf8
    }
    $SoulPath = Join-Path $Root $Profile.soul_file
    Copy-Item -LiteralPath $SoulPath -Destination (Join-Path $ProfileHome "SOUL.md") -Force

    & $Hermes -p $Name config migrate
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to migrate Hermes profile configuration: $Name"
    }
    foreach ($Plugin in $Profile.enabled_plugins) {
        & $Hermes -p $Name plugins enable $Plugin --no-allow-tool-override
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to enable Hermes plugin '$Plugin' for profile '$Name'."
        }
    }
}

& $Hermes kanban init
if ($LASTEXITCODE -ne 0) {
    throw "Failed to initialize native Hermes Kanban."
}
Write-Output "Hermes profiles, skills, messaging dependencies, and native Kanban are configured."
