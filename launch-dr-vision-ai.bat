@echo off
setlocal
REM ============================================================
REM  DR Vision AI - Local Offline Launcher
REM
REM  Starts the existing Flask backend on 127.0.0.1:5050 using the
REM  project's own .venv, verifies the real DRVisionAICNN checkpoint,
REM  waits for /api/health and /api/health/ready, then opens the
REM  local website. Works with Wi-Fi / internet disabled.
REM
REM  Nothing is ever downloaded: if a dependency or the model is
REM  missing, this script reports it clearly and stops.
REM ============================================================

REM --- 1. Locate the project directory reliably (this file's folder) ---
set "PROJECT_ROOT=%~dp0"
if "%PROJECT_ROOT:~-1%"=="\" set "PROJECT_ROOT=%PROJECT_ROOT:~0,-1%"
set "BACKEND_DIR=%PROJECT_ROOT%\backend"
set "FRONTEND_DIR=%PROJECT_ROOT%\frontend"
set "BACKEND_PY=%BACKEND_DIR%\.venv\Scripts\python.exe"
set "BACKEND_PORT=5050"
set "APP_URL=http://127.0.0.1:%BACKEND_PORT%"
set "HEALTH_URL=%APP_URL%/api/health"
set "READY_URL=%APP_URL%/api/health/ready"
set "KERAS_BACKEND=torch"

cls
echo.
echo ============================================================
echo  DR Vision AI - Local Offline Launcher
echo ============================================================
echo   Project : %PROJECT_ROOT%
echo   Backend : %APP_URL%
echo.

REM --- 2. Verify the existing virtual environment ---
if exist "%BACKEND_PY%" goto VENV_OK
echo [ERROR] Virtual environment not found:
echo         %BACKEND_PY%
echo.
echo         Create it once (while online):
echo           cd backend
echo           python -m venv .venv
echo           .venv\Scripts\pip install -r requirements.txt
echo.
pause
exit /b 1
:VENV_OK
echo [OK] Virtual environment: backend\.venv

REM --- 3. Verify required dependencies and the model checkpoint (offline) ---
echo.
echo [1/4] Running offline preflight (dependencies + model checkpoint)...
"%BACKEND_PY%" "%BACKEND_DIR%\scripts\offline_preflight.py"
if errorlevel 1 (
    echo.
    echo [ERROR] Preflight failed - see the [ERROR] lines above.
    echo         Nothing was downloaded. Fix the reported issue and run this
    echo         launcher again.
    echo.
    pause
    exit /b 1
)

REM --- 4. Reuse an already-running backend if it answers ---
echo.
echo [2/4] Checking whether the backend is already running...
powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri '%HEALTH_URL%' -TimeoutSec 2 -ErrorAction Stop; if ($r.status -eq 'ok') { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 (
    echo [OK] Backend already running on port %BACKEND_PORT% - reusing it.
    goto WAIT_READY
)

REM --- 5. Start the Flask backend locally (no internet required) ---
echo.
echo [3/4] Starting Flask backend on port %BACKEND_PORT%...
start "DR Vision AI - Backend" /min "%BACKEND_PY%" "%BACKEND_DIR%\run.py" --port %BACKEND_PORT%
if errorlevel 1 (
    echo [ERROR] Could not start the backend process.
    pause
    exit /b 1
)

:WAIT_READY
REM --- 6. Wait for /api/health, then for /api/health/ready ---
echo.
echo [4/4] Waiting for %HEALTH_URL% ...
set "health_ok=0"
for /L %%i in (1,1,60) do (
    powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri '%HEALTH_URL%' -TimeoutSec 2 -ErrorAction Stop; if ($r.status -eq 'ok') { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 (
        set "health_ok=1"
        goto HEALTH_OK
    )
    timeout /t 2 >nul
)
:HEALTH_OK
if "%health_ok%"=="0" (
    echo.
    echo [ERROR] /api/health did not respond within 2 minutes.
    echo         Open the "DR Vision AI - Backend" window to see the error.
    echo         Common causes: port %BACKEND_PORT% blocked, or a broken dependency.
    echo.
    pause
    exit /b 1
)
echo [OK] /api/health responded.

echo   Waiting for %READY_URL% (database + AI model)...
set "ready_ok=0"
for /L %%i in (1,1,90) do (
    powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri '%READY_URL%' -TimeoutSec 3 -ErrorAction Stop; if ($r.status -eq 'ready') { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 (
        set "ready_ok=1"
        goto READY_OK
    )
    timeout /t 2 >nul
)
:READY_OK
if "%ready_ok%"=="0" (
    echo.
    echo [WARNING] /api/health/ready is not ready yet.
    echo           The server is up but a dependency reports not-ready
    echo           (database or AI model). The "Backend" window shows which.
    echo           The site will still open; screening may be unavailable.
) else (
    echo [OK] /api/health/ready reports status=ready (database + DRVisionAICNN).
)

REM --- 7. Verify the built frontend exists (served by the backend) ---
echo.
if exist "%BACKEND_DIR%\dist\index.html" (
    echo [OK] Frontend build found: backend\dist
) else (
    echo [WARNING] Frontend build missing: backend\dist\index.html
    echo           The API works, but the UI will not be served.
    echo           Rebuild once: cd frontend ^&^& npm.cmd run build
)

REM --- 8. Open the local website ---
echo.
echo Opening %APP_URL% ...
start "" "%APP_URL%"

echo.
echo ============================================================
echo  DR Vision AI is running locally (internet not required).
echo ============================================================
echo   App URL     : %APP_URL%
echo   Health      : %HEALTH_URL%
echo   Readiness   : %READY_URL%
echo   AI Model    : DRVisionAICNN (384x384, CPU, 5 classes)
echo.
echo   Internet is only needed for: email delivery and remote sync.
echo   To stop: close the "DR Vision AI - Backend" window.
echo ============================================================
echo.
pause
endlocal
