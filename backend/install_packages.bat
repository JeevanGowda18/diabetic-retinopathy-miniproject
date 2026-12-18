@echo off
cd /d "C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend"
C:\Users\druva\AppData\Local\Programs\Python\Python313\python.exe -m pip install transformers torchvision timm 2>&1 > install_output.txt
type install_output.txt
timeout /t 120 >nul