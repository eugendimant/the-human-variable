# Gets the game version of Session 4, puts it with the newest slides into C:\thv\game and starts it. The working game is only replaced after the new one is complete.
param([string]$Target = 'C:\thv', [string]$Version = '{HASH}', [switch]$NoStart)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-Location -LiteralPath $PSScriptRoot
$tmp = Join-Path $Target 'new'
$live = Join-Path $Target 'game'
try {
    $slides = Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*_live.html' | Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not (Test-Path -LiteralPath $Target)) { New-Item -ItemType Directory -Path $Target | Out-Null }
    $stamp = Join-Path $live 'VERSION_READY.txt'
    if ((Test-Path -LiteralPath $stamp) -and ((Get-Content -LiteralPath $stamp -Raw).Trim() -eq $Version)) { Write-Host 'The game is up to date.' }
    else { try {
        Write-Host 'Downloading the game ...'
        if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
        New-Item -ItemType Directory -Path $tmp | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $zip = Join-Path $tmp 'game.zip'
        Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/eugendimant/the-human-variable/archive/$Version.zip" -OutFile $zip
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, (Join-Path $tmp 'x'))
        $new = (Get-ChildItem -LiteralPath (Join-Path $tmp 'x') -Directory | Select-Object -First 1).FullName
        if (-not (Test-Path -LiteralPath (Join-Path $new 'start_cambridge.py'))) { throw 'The download is not complete.' }
        foreach ($old in @($live, (Join-Path $PSScriptRoot 'game'), (Join-Path (Join-Path $PSScriptRoot 'Older versions') 'game'))) {
            $cf = Join-Path $old '.cloudflared'
            if ((Test-Path -LiteralPath $cf) -and -not (Test-Path -LiteralPath (Join-Path $new '.cloudflared'))) { Copy-Item -LiteralPath $cf -Destination (Join-Path $new '.cloudflared') -Recurse }
        }
        Set-Content -LiteralPath (Join-Path $new 'VERSION_READY.txt') -Value $Version
        if (Test-Path -LiteralPath $live) {
            $keep = Join-Path $Target ('game before ' + (Get-Date -Format 'yyyy-MM-dd HHmmss'))
            try { Move-Item -LiteralPath $live -Destination $keep } catch { throw 'The game is open, so it was not replaced.' }
        }
        Move-Item -LiteralPath $new -Destination $live
        Remove-Item -LiteralPath $tmp -Recurse -Force
        Write-Host 'The new version is in place.'
    } catch {   # no internet, or the game is open: the version that is already here starts
        if (-not (Test-Path -LiteralPath (Join-Path $live 'start_cambridge.py'))) { throw }
        Write-Host ('The version from before starts. ' + $_.Exception.Message) -ForegroundColor Red
    } }
    $dir = Join-Path $live 'slides'
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
    $has = Get-ChildItem -LiteralPath $dir -Filter '*_live.html' | Sort-Object LastWriteTime | Select-Object -Last 1
    if ($has -and -not ((Test-Path -LiteralPath $stamp) -and ((Get-Content -LiteralPath $stamp -Raw).Trim() -eq $Version))) { Write-Host ('Slides from before, they belong to this game: ' + $has.Name) -ForegroundColor Red }   # slides and game always from the same day
    else { try {
        if (-not $slides) { throw 'The slides (..._live.html) are not in this folder.' }
        $part = Join-Path $dir 'slides.part'
        Copy-Item -LiteralPath $slides.FullName -Destination $part -Force
        if ((Get-Item -LiteralPath $part).Length -ne $slides.Length -or $slides.Length -eq 0) { throw 'The slides did not copy completely.' }
        $to = Join-Path $dir $slides.Name
        Move-Item -LiteralPath $part -Destination $to -Force
        (Get-Item -LiteralPath $to).LastWriteTime = Get-Date
        Write-Host ('Slides: ' + $slides.Name)
    } catch {   # Dropbox has not loaded the file, or the folder is not there: the slides of the last start are on this laptop
        if (-not $has) { throw }
        Write-Host ('The slides from the last start open: ' + $has.Name + '. ' + $_.Exception.Message) -ForegroundColor Red
    } }
    if (-not $NoStart) { Start-Process -FilePath (Join-Path $live 'start_cambridge.bat') -WorkingDirectory $live }
}
catch { Write-Host ''; Write-Host ('Nothing was changed. ' + $_.Exception.Message) -ForegroundColor Red; exit 1 }
