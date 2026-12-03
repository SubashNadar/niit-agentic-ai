@echo off
setlocal

set ROOT=%~dp0
cd /d "%ROOT%"

echo ============================================
echo  ResearchHub - starting local dev stack
echo ============================================

echo.
echo [1/5] Starting Postgres (pgvector) via Docker...
docker compose up -d postgres
if errorlevel 1 (
    echo Docker Desktop does not seem to be running. Start it, then re-run this file.
    pause
    exit /b 1
)

echo.
echo [2/5] Waiting for Postgres to become healthy...
:waitloop
for /f "tokens=*" %%h in ('docker inspect -f "{{.State.Health.Status}}" c3-cape-stone-rag-project-postgres-1 2^>nul') do set HEALTH=%%h
if not "%HEALTH%"=="healthy" (
    echo   ...still starting ^(%HEALTH%^), waiting 2s
    timeout /t 2 /nobreak >nul
    goto waitloop
)
echo   Postgres is healthy.

echo.
echo [3/5] Running migrations and seeding sample data...
cd /d "%ROOT%src\backend"
call uv run alembic upgrade head
call uv run python scripts\seed_dev_data.py

echo.
echo [4/5] Starting backend (FastAPI) on http://localhost:8000 ...
start "ResearchHub Backend" cmd /k "cd /d "%ROOT%src\backend" && uv run uvicorn app.main:app --reload --port 8000"

echo.
echo [5/5] Starting frontend (Next.js) on http://localhost:3000 ...
start "ResearchHub Frontend" cmd /k "cd /d "%ROOT%src\frontend" && npm run dev"

echo.
echo Waiting a few seconds for servers to boot before opening the browser...
timeout /t 8 /nobreak >nul
start "" "http://localhost:3000"

echo.
echo ============================================
echo  Backend:  http://localhost:8000/health
echo  Frontend: http://localhost:3000
echo  Two new windows were opened - close them to stop the servers.
echo ============================================
endlocal
