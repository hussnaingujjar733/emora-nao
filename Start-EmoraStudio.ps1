[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Port = 7860,
    [switch]$LocalModel,
    [switch]$Rebuild,
    [switch]$Stop,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'

function Get-DockerEngine {
    $ErrorActionPreference = 'SilentlyContinue'
    $engine = & docker info --format '{{.OSType}}' 2>$null
    if ($LASTEXITCODE -eq 0) { return $engine }
}

function Test-DesktopImage([string]$Image) {
    $ErrorActionPreference = 'SilentlyContinue'
    & docker image inspect $Image 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Install Docker Desktop, then open Docker Desktop once and try again.'
    }

    $engine = Get-DockerEngine
    if (-not $engine -and $Stop) {
        Write-Host 'Docker is stopped. EMORA Studio is offline.'
        exit 0
    }
    if (-not $engine -and $env:OS -eq 'Windows_NT') {
        $dockerDesktop = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
        if (Test-Path -LiteralPath $dockerDesktop) {
            Write-Host 'Waiting for Docker Desktop to start...'
            Start-Process -FilePath $dockerDesktop
            $deadline = (Get-Date).AddSeconds(90)
            do {
                Start-Sleep -Seconds 2
                $engine = Get-DockerEngine
            } until ($engine -or (Get-Date) -ge $deadline)
        }
    }
    if ($engine -ne 'linux') {
        throw 'Start Docker Desktop with Linux containers enabled, then try again.'
    }

    $env:EMORA_DESKTOP_PORT = [string]$Port
    $target = if ($LocalModel -or $env:EMORA_ALLOW_DEMO -ne '1') { 'webots-local-model' } else { 'webots' }
    $env:EMORA_DESKTOP_TARGET = $target
    $compose = @('compose', '--file', (Join-Path $PSScriptRoot 'compose.desktop.yml'))
    $url = "http://127.0.0.1:$Port"

    if ($Stop) {
        & docker @compose stop studio
        if ($LASTEXITCODE -ne 0) { throw 'Could not stop the EMORA desktop container.' }
        Write-Host 'EMORA Studio stopped. Saved sessions are on the Docker volume.'
        exit 0
    }

    if ($Rebuild -or -not (Test-DesktopImage "emora-studio:desktop-$target")) {
        Write-Host "Building $target. The first launch downloads Webots and may take several minutes."
        & docker @compose build studio
        if ($LASTEXITCODE -ne 0) { throw 'Build failed. Check the Docker output above and retry.' }
    }

    Write-Host 'Waiting for Studio and the first Webots camera frame...'
    & docker @compose up --detach --no-build --wait --wait-timeout 180 studio
    if ($LASTEXITCODE -ne 0) {
        & docker @compose logs --tail 35 studio
        throw "Studio did not start. If port $Port is busy, try -Port 7861. Check the Docker output above."
    }

    $health = Invoke-RestMethod -Uri "$url/api/health" -TimeoutSec 5
    $ready = Invoke-RestMethod -Uri "$url/api/simulator/ready" -TimeoutSec 5
    $provider = if ($target -eq 'webots-local-model') { 'local_model' } else { 'deterministic_demo' }
    if ($health.status -ne 'ok' -or $health.provider -ne $provider -or $ready.status -ne 'ready') {
        throw 'The local URL did not return the expected Studio and Webots status.'
    }
    Write-Host "EMORA Studio is ready at $url"
    if (-not $NoBrowser) { Start-Process $url }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
