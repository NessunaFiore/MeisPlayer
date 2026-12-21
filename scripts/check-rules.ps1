# Reglas del proyecto: sin emojis, sin colores literales fuera de styles, archivos <= 300 lineas.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$files = Get-ChildItem "$root\src", "$root\src-tauri\src" -Recurse -File -Include *.ts, *.tsx, *.css, *.rs, *.json, *.sql |
    Where-Object { $_.FullName -notmatch '\\types\\generated\\' }
$emoji = '[\uD83C-\uDBFF][\uDC00-\uDFFF]|[\u2600-\u27BF\u2B00-\u2BFF\uFE0F]'
$problems = @()
foreach ($f in $files) {
    $rel = $f.FullName.Substring($root.Length + 1)
    $lines = @(Get-Content $f.FullName -Encoding utf8)
    # Los textos traducidos son datos: una línea por clave, sin límite.
    if ($lines.Count -gt 300 -and $rel -notmatch '\\locales\\') { $problems += "$rel : $($lines.Count) lineas" }
    if (($lines -join "`n") -match $emoji) { $problems += "$rel : contiene emoji o simbolo decorativo" }
    $isStyle = $rel -match '^src\\styles\\' -or $rel -notmatch '^src\\'
    if (-not $isStyle -and ($lines -join "`n") -match '#[0-9a-fA-F]{6}\b|\brgba?\(|\bhsla?\(') {
        $problems += "$rel : color literal fuera de src/styles"
    }
}
# Un @import detrás de una regla se ignora sin avisar.
$base = (Get-Content "$root\src\styles\base.css" -Raw -Encoding utf8) -replace '(?s)/\*.*?\*/', ''
if ($base.LastIndexOf('@import') -gt $base.IndexOf('{')) { $problems += 'src\styles\base.css : @import despues de una regla' }
if ($problems) { $problems; exit 1 }
"Reglas correctas ($($files.Count) archivos)."
