@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Whisker Photo Scoreboard v2.2.0 - EXE Builder

pushd "%~dp0" || goto :folder_failed
set "SRC=Whisker_Photo_Scoreboard_v2.2.0.py"
set "APP=Whisker_Photo_Scoreboard_v2.2.0"
set "VENV=%CD%\.whisker_build_env"

echo.
echo ==========================================
echo    Whisker Photo Scoreboard v2.2.0 EXE Builder
echo ==========================================
echo.

if not exist "%SRC%" (
    echo ERROR: "%SRC%" was not found.
    echo Put this BAT file beside the Python source file.
    goto :failed
)

if exist "%VENV%\Scripts\python.exe" goto :install

echo [1/4] Creating a build environment...
py -3 -c "import sys; print(sys.version)" >nul 2>&1
if errorlevel 1 goto :use_python
py -3 -m venv "%VENV%"
if errorlevel 1 goto :failed
goto :install

:use_python
python -c "import sys; print(sys.version)" >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python 3 is not installed or not available in PATH.
    echo Install Python from https://www.python.org/downloads/windows/
    goto :failed
)
python -m venv "%VENV%"
if errorlevel 1 goto :failed

:install
set "PY=%VENV%\Scripts\python.exe"
echo [2/4] Installing Pillow and PyInstaller...
"%PY%" -m pip install Pillow PyInstaller
if errorlevel 1 goto :failed

echo [3/4] Checking source and Tkinter...
"%PY%" -m py_compile "%SRC%"
if errorlevel 1 goto :failed
"%PY%" -c "import tkinter; import PIL"
if errorlevel 1 goto :failed

echo [4/4] Building single-file Windows EXE...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name "%APP%" --distpath "%CD%\dist" --workpath "%CD%\build" --specpath "%CD%" "%SRC%"
if errorlevel 1 goto :failed
if not exist "dist\%APP%.exe" goto :failed

echo.
echo SUCCESS!
echo EXE: "%CD%\dist\%APP%.exe"
echo.
pause
popd
endlocal
exit /b 0

:failed
echo.
echo BUILD FAILED. Please review the error messages above.
pause
popd
endlocal
exit /b 1

:folder_failed
echo ERROR: Could not open the BAT file directory.
pause
endlocal
exit /b 1
