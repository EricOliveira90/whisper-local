@echo off
:: ============================================================================
:: Whisper Local — Build Script
:: Creates the Windows executable and installer.
::
:: Prerequisites:
::   1. Python venv with dependencies: pip install -r requirements.txt
::   2. PyInstaller: pip install pyinstaller
::   3. Inno Setup 6: winget install --id JRSoftware.InnoSetup -e
::
:: Usage: build.bat
:: Output: dist\WhisperLocalSetup.exe
:: ============================================================================

setlocal enabledelayedexpansion

echo.
echo ========================================
echo   Whisper Local — Build Script
echo ========================================
echo.

:: ── Step 0: Activate venv if available ──────────────────────────────────────
if exist "venv\Scripts\activate.bat" (
    echo [1/5] Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo [1/5] No venv found, using system Python...
)

:: ── Step 1: Check prerequisites ─────────────────────────────────────────────
echo [2/5] Checking prerequisites...

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.9+.
    exit /b 1
)

python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo PyInstaller not found. Installing...
    pip install pyinstaller
    if errorlevel 1 (
        echo ERROR: Failed to install PyInstaller.
        exit /b 1
    )
)

:: Check for Inno Setup
set "ISCC="
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
) else if exist "C:\Program Files\Inno Setup 6\ISCC.exe" (
    set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"
) else if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" (
    set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)

if "!ISCC!"=="" (
    echo WARNING: Inno Setup not found. Will build exe only, no installer.
    echo Install with: winget install --id JRSoftware.InnoSetup -e
    set "SKIP_INSTALLER=1"
) else (
    echo Found Inno Setup: !ISCC!
    set "SKIP_INSTALLER=0"
)

:: ── Step 2: Generate icon ───────────────────────────────────────────────────
echo [3/5] Generating application icon...

if not exist "icon.ico" (
    python create_icon.py
    if errorlevel 1 (
        echo ERROR: Failed to generate icon.
        exit /b 1
    )
) else (
    echo icon.ico already exists, skipping.
)

:: ── Step 3: Build with PyInstaller ──────────────────────────────────────────
echo [4/5] Building executable with PyInstaller...
echo This may take a few minutes...

:: Clean previous build
if exist "build" rmdir /s /q "build"
if exist "dist\WhisperLocal" rmdir /s /q "dist\WhisperLocal"

pyinstaller whisper_local.spec --noconfirm
if errorlevel 1 (
    echo ERROR: PyInstaller build failed.
    exit /b 1
)

echo PyInstaller build complete!

:: ── Step 4: Build installer with Inno Setup ─────────────────────────────────
if "!SKIP_INSTALLER!"=="1" (
    echo [5/5] Skipping installer (Inno Setup not found).
    echo.
    echo ========================================
    echo   Build Complete (exe only)
    echo ========================================
    echo   Executable: dist\WhisperLocal\WhisperLocal.exe
    echo ========================================
) else (
    echo [5/5] Building installer with Inno Setup...
    "!ISCC!" installer.iss
    if errorlevel 1 (
        echo ERROR: Inno Setup build failed.
        exit /b 1
    )
    echo.
    echo ========================================
    echo   Build Complete!
    echo ========================================
    echo   Executable: dist\WhisperLocal\WhisperLocal.exe
    echo   Installer:  dist\WhisperLocalSetup.exe
    echo ========================================
)

echo.
pause
