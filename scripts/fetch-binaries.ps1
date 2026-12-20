# Descarga FFmpeg 9.1 LGPL shared (BtbN), yt-dlp y Deno, verifica su SHA-256 y coloca los sidecars.
param([string]$Zip)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path $PSScriptRoot -Parent
$name = 'ffmpeg-n9.1-latest-win64-lgpl-shared-9.1.zip'
$base = 'https://github.com/BtbN/FFmpeg-Builds/releases/download/latest'
$work = Join-Path $env:TEMP ("meis-ffmpeg-" + [guid]::NewGuid())
New-Item -ItemType Directory $work | Out-Null
try {
    if (-not $Zip) {
        $Zip = Join-Path $work $name
        Invoke-WebRequest "$base/$name" -OutFile $Zip
        Invoke-WebRequest "$base/checksums.sha256" -OutFile "$work\checksums.sha256"
        $line = Get-Content "$work\checksums.sha256" | Where-Object { $_ -match [regex]::Escape($name) }
        $expected = ($line -split '\s+')[0]
        if ((Get-FileHash $Zip -Algorithm SHA256).Hash -ine $expected) { throw 'SHA-256 no coincide' }
    }
    Expand-Archive $Zip "$work\x"
    $src = (Get-ChildItem "$work\x" -Directory | Select-Object -First 1).FullName
    $bin = "$root\src-tauri\binaries"
    New-Item -ItemType Directory -Force "$bin\dll", "$root\src-tauri\resources\licenses" | Out-Null
    foreach ($tool in 'ffmpeg', 'ffprobe') {
        Copy-Item "$src\bin\$tool.exe" "$bin\$tool-x86_64-pc-windows-msvc.exe" -Force
    }
    Remove-Item "$bin\dll\*.dll" -ErrorAction SilentlyContinue
    Copy-Item "$src\bin\*.dll" "$bin\dll"
    Copy-Item "$src\LICENSE.txt" "$root\src-tauri\resources\licenses\ffmpeg-LICENSE.txt" -Force
    Write-Output 'FFmpeg preparado.'

    # yt-dlp y Deno: versiones fijadas y comprobadas por SHA-256.
    $tools = @(
        @{ Url = 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp.exe'
           Hash = '4ecf269cf8d492df9a1e5c8b52658a2b531bb18cb7739045229707fa3d8c76b6'; File = 'yt-dlp.exe' }
        @{ Url = 'https://github.com/denoland/deno/releases/download/v2.9.9/deno-x86_64-pc-windows-msvc.zip'
           Hash = 'efdeb5d780faba02b4af2dddaaae6b360c188f97f0e43774df56e0240b7aeade'; File = 'deno.zip' }
    )
    foreach ($tool in $tools) {
        $file = Join-Path $work $tool.File
        Invoke-WebRequest $tool.Url -OutFile $file
        if ((Get-FileHash $file -Algorithm SHA256).Hash -ine $tool.Hash) { throw "SHA-256 no coincide: $($tool.File)" }
    }
    Copy-Item "$work\yt-dlp.exe" "$bin\yt-dlp-x86_64-pc-windows-msvc.exe" -Force
    Expand-Archive "$work\deno.zip" "$work\deno"
    Copy-Item "$work\deno\deno.exe" "$bin\deno-x86_64-pc-windows-msvc.exe" -Force
    Write-Output 'yt-dlp y Deno preparados.'
}
finally { Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue }
