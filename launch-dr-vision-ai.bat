@echo off
setlocal enabledelayedexpansion

REM ============================================================
REM  DR Vision AI - One-Click Desktop Launcher (Reliable Startup)
REM ============================================================

REM Determine project root (directory containing this script)
set "PROJECT_ROOT=%~dp0"
if "%PROJECT_ROOT:~-1%"=="\" set "PROJECT_ROOT=%PROJECT_ROOT:~0,-1%"

set "BACKEND_DIR=%PROJECT_ROOT%\backend"
set "FRONTEND_DIR=%PROJECT_ROOT%\frontend"

REM Detect configured ports from project files
set "BACKEND_PORT=5050"
set "FRONTEND_PORT=5173"
set "BACKEND_URL=http://127.0.0.1:%BACKEND_PORT%"
set "FRONTEND_URL=http://localhost:%FRONTEND_PORT%"

cls
echo.
echo DR Vision AI - One-Click Launcher
echo ---------------------------------
echo   Project: %PROJECT_ROOT%
echo   Backend : %BACKEND_URL%
echo   Frontend: %FRONTEND_URL%
echo.

REM ============================================================
REM  Step 1: Prerequisite checks
REM ============================================================
echo [1/6] Checking prerequisites...

where python >nul 2>&1 || (
    echo [ERROR] Python not found in PATH. Please install Python 3.8+.
    pause
    exit /b 1
)
echo       Python found.

where npm >nul 2>&1 || (
    echo [ERROR] Node.js/npm not found in PATH. Please install Node.js.
    pause
    exit /b 1
)
echo       Node.js/npm found.

REM Check required Python packages
echo       Checking Python dependencies...
python -c "import flask, torch, cv2, reportlab; print('       All Python packages OK.')" >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Some Python packages appear to be missing.
    echo           Installing backend requirements...
    cd /d "%BACKEND_DIR%"
    if exist "requirements.txt" (
        python -m pip install -r requirements.txt
        if errorlevel 1 (
            echo [ERROR] Failed to install Python requirements.
            pause
            exit /b 1
        )
    )
    echo.
)

REM ============================================================
REM  Step 2: Port conflict detection
REM ============================================================
echo [2/6] Checking port availability...

REM Check backend port (only TCP LISTENING counts as "in use")
netstat -ano | findstr ":%BACKEND_PORT%" | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [WARNING] Port %BACKEND_PORT% appears to be in use.
    echo           Checking if it's our backend...
    powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:%BACKEND_PORT%/api/health' -TimeoutSec 3 -ErrorAction Stop; if ($r.status -eq 'ok') { Write-Host 'Backend already running.'; exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 (
        echo       Backend is already running on port %BACKEND_PORT%.
        set "BACKEND_ALREADY_RUNNING=1"
    ) else (
        echo [ERROR] Port %BACKEND_PORT% is in use by another application.
        echo           Please close other applications and try again.
        netstat -ano | findstr ":%BACKEND_PORT%"
        pause
        exit /b 1
    )
)
echo       Backend port %BACKEND_PORT% is available.

REM Check frontend port (only TCP LISTENING counts as "in use")
netstat -ano | findstr ":%FRONTEND_PORT%" | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [WARNING] Port %FRONTEND_PORT% appears to be in use.
    powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:%FRONTEND_PORT%' -TimeoutSec 3 -ErrorAction Stop; exit 0 } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 (
        echo       Frontend is already running on port %FRONTEND_PORT%.
        set "FRONTEND_ALREADY_RUNNING=1"
    ) else (
        echo [ERROR] Port %FRONTEND_PORT% is in use by another application.
        echo           Please close other applications and try again.
        netstat -ano | findstr ":%FRONTEND_PORT%"
        pause
        exit /b 1
    )
)
echo       Frontend port %FRONTEND_PORT% is available.

REM ============================================================
REM  Step 3: Start backend (if not already running)
REM ============================================================
if not defined BACKEND_ALREADY_RUNNING (
    echo [3/6] Starting backend on port %BACKEND_PORT%...
    start "DRV-Backend" /min cmd /c "cd /d ""%BACKEND_DIR%"" && python run.py --port %BACKEND_PORT%"

    REM Wait for backend health endpoint
    echo       Waiting for backend to become healthy...
    set "backend_ready=0"
    for /L %%i in (1,1,60) do (
        powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:%BACKEND_PORT%/api/health' -TimeoutSec 2 -ErrorAction Stop; if ($r.status -eq 'ok') { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>&1
        if not errorlevel 1 (
            set "backend_ready=1"
            echo       Backend is healthy!
            goto backend_ready
        )
        if %%i GEQ 10 (
            echo       still starting... (%%i/60)
        )
        timeout /t 2 >nul
    )
    :backend_ready
    if "%backend_ready%"=="0" (
        echo [ERROR] Backend did not become healthy within 2 minutes.
        echo           Check the backend window for errors.
        pause
        exit /b 1
    )
) else (
    echo [3/6] Backend already running - skipping startup.
)

REM ============================================================
REM  Step 4: Start frontend (if not already running)
REM ============================================================
if not defined FRONTEND_ALREADY_RUNNING (
    echo [4/6] Starting frontend on port %FRONTEND_PORT%...
    start "DRV-Frontend" /min cmd /c "cd /d ""%FRONTEND_DIR%"" && npm run dev"

    REM Wait for frontend to be ready
    echo       Waiting for frontend to become ready...
    set "frontend_ready=0"
    for /L %%i in (1,1,60) do (
        powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:%FRONTEND_PORT%' -TimeoutSec 2 -ErrorAction Stop; exit 0 } catch { exit 1 }" >nul 2>&1
        if not errorlevel 1 (
            set "frontend_ready=1"
            echo       Frontend is ready!
            goto frontend_ready
        )
        if %%i GEQ 10 (
            echo       still starting... (%%i/60)
        )
        timeout /t 2 >nul
    )
    :frontend_ready
    if "%frontend_ready%"=="0" (
        echo [WARNING] Frontend did not respond within 2 minutes.
        echo           It may still be starting - check the frontend window.
    )
) else (
    echo [4/6] Frontend already running - skipping startup.
)

REM ============================================================
REM  Step 5: Open browser
REM ============================================================
echo [5/6] Opening application in your default browser...
start "" "%FRONTEND_URL%"

REM ============================================================
REM  Step 6: Summary
REM ============================================================
echo.
echo ============================================================
echo   DR Vision AI is running!
echo ============================================================
echo   Frontend : %FRONTEND_URL%
echo   Backend  : %BACKEND_URL%/api/health
echo   Readiness: %BACKEND_URL%/api/ready
echo.
echo   Backend and frontend are running in separate minimized windows.
echo   You can close this launcher window - the services keep running.
echo   To stop the application, close the backend/frontend windows.
echo.
pause
endlocal
