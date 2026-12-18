@echo off
cd /d "C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend"
set KERAS_BACKEND=torch
call .venv\Scripts\activate
python run.py --port 5050