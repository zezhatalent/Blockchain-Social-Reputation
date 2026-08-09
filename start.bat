@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  Starting Bot-Resistant Social Reputation system
echo ============================================================

call ".venv\Scripts\activate.bat" 2>nul
if errorlevel 1 (
    echo WARNING: .venv not found - run setup.bat first.
)

echo Starting FastAPI backend on http://127.0.0.1:8000 ...
start "SocialReputation API" cmd /k "cd /d "%~dp0" && call ".venv\Scripts\activate.bat" && uvicorn server.app:app --host 127.0.0.1 --port 8000 --reload"

echo Starting React dashboard on http://127.0.0.1:5173 ...
start "SocialReputation Dashboard" cmd /k "cd /d "%~dp0\frontend" && call "..\.venv\Scripts\activate.bat" 2>nul && npm run dev"

echo.
echo Services launched:
echo   API        : http://127.0.0.1:8000   (docs: /docs)
echo   Dashboard  : http://127.0.0.1:5173
echo.
echo Optional: start a local chain with: npx hardhat node
echo Optional: deploy contract with:     npx hardhat run scripts/deploy.js --network localhost
