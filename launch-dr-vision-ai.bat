@echo off
setlocal disabledelayedexpansion

REM ============================================================
REM  DR Vision AI - Launcher (DRVisionAICNN Primary)
REM  Starts the Flask backend which loads DRVisionAICNN as the primary AI model.
REM  Then starts the frontend and opens the application.
REM ============================================================

REM Get project root
set "FULL_PATH=%~f0"
set "PROJECT_ROOT=%~dp0"
if "%PROJECT_ROOT:~-1%"=="\" set "PROJECT_ROOT=%PROJECT_ROOT:~0,-1%"

set "BACKEND_DIR=%PROJECT_ROOT%\backend"
set "FRONTEND_DIR=%PROJECT_ROOT%\frontend"

set "BACKEND_PORT=5050"
set "FRONTEND_PORT=5173"
set "KERAS_BACKEND=torch"
set "BACKEND_URL=http://127.0.0.1:%BACKEND_PORT%"
set "FRONTEND_URL=http://localhost:%FRONTEND_PORT%"
set "APP_URL=http://127.0.0.1:%BACKEND_PORT%"

cls
echo.
echo DR Vision AI - Launcher (DRVisionAICNN Primary)
echo ------------------------------------------------------
echo   Project: %PROJECT_ROOT%
echo   Backend URL: %BACKEND_URL%
echo.

REM ============================================================
REM STAGE 1: Initialize Python environment
REM ============================================================
echo.
echo [STAGE 1] Initializing Python environment...
echo.

REM Activate virtual environment
if exist "%BACKEND_DIR%\.venv\Scripts\python.exe" (
    call "%BACKEND_DIR%\.venv\Scripts\activate"
    echo   Virtual environment activated.
) else (
    echo [ERROR] Virtual environment not found at %BACKEND_DIR%\.venv
    pause
    exit /b 1
)

REM Verify PyTorch is available
echo   Verifying PyTorch...
python -c "import torch; print(f'torch {torch.__version__} loaded')" 2>nul
if errorlevel 1 (
    echo [WARNING] PyTorch not found, installing...
    call .venv\Scripts\pip install torch torchvision timm transformers -q 2>nul
    if errorlevel 1 (
        echo [ERROR] Failed to install PyTorch packages.
        pause
        exit /b 1
    )
)
echo   PyTorch OK.

REM Change to backend directory
cd /d "%BACKEND_DIR%"

echo.
echo [STAGE 2] Verifying DRVisionAICNN model...
echo   Checking model checkpoint availability...

REM Check if the DRVisionAICNN checkpoint exists
if exist "%BACKEND_DIR%\%MODEL_PATH%" (
    echo   Model checkpoint found: %MODEL_PATH%
) else (
    echo.
    echo [WARNING] Model checkpoint not at default path.
    echo   Looking for any .pth file in data/model...
    dir "%BACKEND_DIR%\data\model\*.pth" /b 2>nul | findstr . && echo   Found alternative checkpoint
)

echo.
echo [STAGE 2] Starting DR Vision AI Flask Backend...
echo   The backend will load DRVisionAICNN as the primary AI model.
echo.

start "DRV-Backend" /min cmd /c "cd /d "%BACKEND_DIR%"" && set KERAS_BACKEND=torch && python run.py --port %BACKEND_PORT%"

REM Wait for backend to become healthy
echo.
echo   Waiting for backend health endpoint...
set "backend_ready=0"
for /L %%i in (1,1,120) do (
    powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:%BACKEND_PORT%/api/health/ready' -TimeoutSec 2 -ErrorAction Stop; exit 0 } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 (
        set "backend_ready=1"
        echo   Backend is healthy and ready!
        goto BACKEND_READY
    )
    if %%i LSS 10 (
        echo   still starting... (%%i/120)
    ) else if %%i LSS 60 (
        echo   waiting... (%%i/120)
    ) else (
        echo   still waiting... (%%i/120)
    )
    timeout /t 3 >nul
)

:BACKEND_READY
if "%backend_ready%"=="0" (
    echo.
    echo [ERROR] Backend did not become healthy within 5 minutes.
    echo         Model may have failed to load.
    echo         Check the backend window for details.
    goto MAIN_FINALIZE
)

echo.
echo   Backend is running with DRVisionAICNN as the primary AI engine.
echo.

REM ============================================================
REM STAGE 3: Start Frontend
REM ============================================================
echo.
echo [STAGE 3] Starting Frontend...
echo.

if exist "%BACKEND_DIR%\dist\index.html" (
    echo   Built frontend found - using backend-served app for fast startup.
    echo   Run npm run dev in frontend folder only if you need hot-reload.
    set "FRONTEND_SKIPPED_BUILT=1"
    goto FRONTEND_DONE
)

echo   Starting frontend dev server...
start "DRV-Frontend" /min cmd /c "cd /d "%FRONTEND_DIR%"" && npm run dev"

REM Wait for frontend
set "frontend_ready=0"
for /L %%i in (1,1,60) do (
    powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:%FRONTEND_PORT%' -TimeoutSec 2 -ErrorAction Stop; exit 0 } catch { exit 1 }" >nul 2>&1
    if not errorlevel 1 (
        set "frontend_ready=1"
        echo   Frontend is ready!
        goto FRONTEND_READY
    )
    if %%i LSS 10 (
        echo   still starting... (%%i/60)
    ) else (
        echo   waiting... (%%i/60)
    )
    timeout /t 2 >nul
)

:FRONTEND_READY
if "%frontend_ready%"=="0" (
    echo [WARNING] Frontend did not respond within 2 minutes.
    echo         It may still be starting - check the frontend window.
)

:FRONTEND_DONE
if defined FRONTEND_ALREADY_RUNNING if not defined FRONTEND_SKIPPED_BUILT echo Frontend already running - skipping startup.

REM ============================================================
REM STAGE 4: Open Browser
REM ============================================================
echo.
echo [STAGE 4] Opening Application...
echo.

echo Opening browser to %APP_URL%...
start "" "%APP_URL%"

REM Wait a moment for browser to open
timeout /t 3 >nul

REM ============================================================
REM FINAL SUMMARY
REM ============================================================
echo.
echo ============================================================
echo DR Vision AI is running!
echo ============================================================
echo.
echo  AI Model: DRVisionAICNN (dr-lightweight-cnn-v1) - PRIMARY
echo  Classes: 5 (No DR, Mild NPDR, Moderate NPDR, Severe NPDR, Proliferative DR)
echo  Inference: CPU ~3-5s per image
echo  Backend:   Running on port %BACKEND_PORT%
echo  Health:    %BACKEND_URL%/api/health/ready
echo  Frontend:  %FRONTEND_URL%
echo  App:       %APP_URL%
echo.
echo  The application uses DRVisionAICNN as the primary AI engine.
echo  EfficientNetB0+CBAM and RETFound are removed from the active prediction path.
echo.
echo  To stop: Close the backend and frontend windows.
echo  The backend window will show DRVisionAICNN startup logs.
echo.
pause
endlocal