@echo off
setlocal
pushd "%~dp0" || exit /b 1
where.exe uv.exe >nul 2>nul
if errorlevel 1 (
    echo Piano Scribe needs uv to start. Open PowerShell and run: winget install -e --id astral-sh.uv
    echo Follow the Windows instructions in README.md for Git, FFmpeg and Deno, then reopen this launcher.
    pause
    popd
    exit /b 1
)
echo Opening Piano Scribe in your browser. The first launch may take a few minutes.
uv.exe run --frozen piano-scribe-gui %*
set "result=%errorlevel%"
if not "%result%"=="0" pause
popd
exit /b %result%
