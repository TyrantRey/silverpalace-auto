# Builds the Windows program with PyInstaller from the locked uv environment.
#   .\build.ps1          -> dist\SilverPalace\SilverPalace.exe (one folder)
#   .\build.ps1 -Public  -> dist_public\SilverPalace-v<ver>-win64.zip and SilverPalace-v<ver>.exe (release files)
# The version comes from pyproject.toml.
param([switch]$Public)
$ErrorActionPreference = 'Stop'
$d = $PSScriptRoot
Push-Location $d
try {
    # -Public always uses the shipped icon; otherwise a local icon.ico wins if you made one.
    $ico = Join-Path $d 'src\silverpalace\icon_public.ico'
    if (-not $Public -and (Test-Path "$d\icon.ico")) { $ico = "$d\icon.ico" }
    $dist = if ($Public) { "$d\dist_public" } else { "$d\dist" }

    uv run --locked pyinstaller --noconfirm --windowed --name SilverPalace `
        --distpath $dist --workpath "$d\build" --specpath "$d\build" --icon $ico `
        --collect-submodules silverpalace --collect-data silverpalace "$d\packaging\entry.py"
    if ($LASTEXITCODE) { throw 'PyInstaller failed' }

    # Image matching never uses OpenCV's optional FFmpeg video backend.
    Get-ChildItem -LiteralPath "$dist\SilverPalace\_internal" -Filter 'opencv_videoio_ffmpeg*.dll' -File -Recurse |
        Remove-Item

    # The packed program must import every part and find its data files.
    $report = Join-Path $d 'build\sp_selftest.txt'
    Remove-Item -LiteralPath $report -ErrorAction SilentlyContinue
    $oldTemp = $env:TEMP; $oldTmp = $env:TMP
    try {
        $env:TEMP = Join-Path $d 'build'; $env:TMP = $env:TEMP
        $proc = Start-Process -FilePath "$dist\SilverPalace\SilverPalace.exe" -ArgumentList 'selftest' -PassThru
        if (-not $proc.WaitForExit(60000)) { $proc.Kill(); throw 'Selftest timed out' }
    } finally { $env:TEMP = $oldTemp; $env:TMP = $oldTmp }
    if (-not (Test-Path -LiteralPath $report)) { throw 'Selftest wrote no report' }
    $lines = @(Get-Content -LiteralPath $report -Encoding UTF8)
    $lines | ForEach-Object { "selftest: $_" }
    if ($lines -notcontains 'ok') { throw 'Packaged selftest failed' }

    if ($Public) {
        # One shareable file: the launcher (onefile) with the release zip appended.
        # It unpacks to %LOCALAPPDATA%\SilverPalace\<ver> on first run.
        $ver = uv version --short
        if ($LASTEXITCODE -or -not $ver) { throw 'Could not read the version from pyproject.toml' }
        uv run --no-sync pyinstaller --noconfirm --onefile --windowed --name SilverPalace --icon $ico `
            --distpath "$d\build\launch" --workpath "$d\build\lwork" --specpath "$d\build" "$d\packaging\launcher.py"
        if ($LASTEXITCODE) { throw 'Launcher build failed' }
        uv run --no-sync python "$d\packaging\package_release.py" $ver
        if ($LASTEXITCODE) { throw 'Release packaging failed' }
    }
} finally { Pop-Location }
