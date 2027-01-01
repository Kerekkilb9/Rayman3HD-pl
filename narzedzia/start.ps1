# Znajduje port i otwiera okno buildera (okno.py) Pythonem, który jest w porcie. Uruchamiany przez Zbuduj-dubbing.exe
# albo uruchom.cmd. Kod 2 na końcu: błąd, który był już pokazany.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$tytul = 'Rayman 3 HD - polski dubbing'

function Test-Port([string]$folder) {
    return $folder -and (Test-Path -LiteralPath (Join-Path $folder 'app\python\pythonw.exe'))
}

function Show-Blad([string]$tekst) {
    [void][System.Windows.Forms.MessageBox]::Show($tekst, $tytul, 'OK', 'Warning')
}

try {
    # Folder użyty poprzednio, potem miejsce, w którym instaluje Recomp Launcher. W oknie można go zmienić.
    $kandydaci = @()
    $pamiec = Join-Path $PSScriptRoot 'foldery.txt'
    if (Test-Path -LiteralPath $pamiec) { $kandydaci += (Get-Content -LiteralPath $pamiec -Encoding UTF8 -TotalCount 1) }
    foreach ($dysk in (Get-PSDrive -PSProvider FileSystem)) {
        $kandydaci += Join-Path $dysk.Root 'Recomp Library\rayman3-hd-recompiled'
    }
    $port = $kandydaci | Where-Object { Test-Port $_ } | Select-Object -First 1

    # Bez portu nie ma Pythona, a bez Pythona nie ma okna, więc o port trzeba zapytać tutaj.
    while (-not $port) {
        $okno = New-Object System.Windows.Forms.FolderBrowserDialog
        $okno.Description = 'Wybierz folder Rayman 3 HD Recompiled (ten z plikiem Play.cmd i folderem app)'
        $okno.ShowNewFolderButton = $false
        $gora = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true }
        if ($okno.ShowDialog($gora) -ne [System.Windows.Forms.DialogResult]::OK) { exit 0 }
        $wyzej = $okno.SelectedPath      # wybrany folder w środku portu, np. app: szukaj wyżej
        while ($wyzej -and -not (Test-Port $wyzej)) { $wyzej = Split-Path -Parent $wyzej }
        if ($wyzej) { $port = $wyzej }
        else { Show-Blad "W folderze $($okno.SelectedPath) nie ma Rayman 3 HD Recompiled. Wybierz inny folder." }
    }

    $env:R3PL_PORT = $port
    $env:__COMPAT_LAYER = 'HighDpiAware'      # ostre litery przy powiększeniu ekranu
    & (Join-Path $port 'app\python\pythonw.exe') -B (Join-Path $PSScriptRoot 'okno.py')
}
catch {
    Show-Blad "Nie udało się otworzyć okna: $_"
    exit 2
}
