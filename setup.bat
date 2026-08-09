@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  Blockchain-Social-Reputation setup
echo ============================================================

echo [1/3] Creating Python virtual environment (.venv) ...
if not exist ".venv\Scripts\activate.bat" (
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: failed to create venv. Is Python 3.9+ installed and on PATH?
        exit /b 1
    )
)

echo [2/3] Installing Python dependencies ...
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: pip install failed.
    exit /b 1
)

echo [3/3] Installing Node.js dependencies (Hardhat + frontend) ...
call npm install
if errorlevel 1 (
    echo ERROR: npm install failed at project root.
    exit /b 1
)
pushd frontend
call npm install
if errorlevel 1 (
    echo ERROR: npm install failed in frontend/.
    popd
    exit /b 1
)
popd

echo.
echo Setup complete.
echo   - Start everything:       start.bat
echo   - Compile contracts:      npx hardhat compile
echo   - Run analysis pipeline:  python -m analysis.run_pipeline
echo   - Generate report:        python tools/generate_report.py
pause
