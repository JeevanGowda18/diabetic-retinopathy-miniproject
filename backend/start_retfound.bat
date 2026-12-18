@echo off
title DR Vision AI - RETFound Inference Service
cd /d "C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend"

echo.
echo ============================================
echo DR Vision AI - RETFound Inference Service
echo ============================================
echo.

REM Activate virtual environment
call .venv\Scripts\activate

echo Verifying PyTorch...
python -c "import torch; print(f'torch {torch.__version__} loaded')" 2>&1 | find "loaded" >nul
if errorlevel 1 (
    echo.
    echo Installing PyTorch packages...
    call .venv\Scripts\pip install torch torchvision timm transformers -q 2>&1
)

echo Checking RETFound model...
python backend\retfound_check.py

echo.
echo RETFound inference service is running.
echo Press Ctrl+C to stop this service.
echo.

:SERVICE_LOOP
timeout /t 30 /nobreak >nul
goto SERVICE_LOOP