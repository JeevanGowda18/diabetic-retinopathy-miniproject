#!/usr/bin/env python3
"""RETFound availability check - outputs HTTP-ready status."""
import os
import sys
import json
import time

os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'app'))

from retfound_service import is_ret_found_available, get_ret_found_model_info

available = is_ret_found_available()

if available:
    info = get_ret_found_model_info()
    model_arch = info.get('modelArch', 'unknown')
    num_classes = info.get('numClasses', 'unknown')
    input_size = info.get('inputSize', 'unknown')
    
    # Build status JSON
    status = {
        "status": "ready",
        "modelArch": model_arch,
        "numClasses": num_classes,
        "inputSize": input_size,
        "framework": "PyTorch + Transformers"
    }
    print(json.dumps(status))
else:
    status = {
        "status": "unavailable",
        "error": "RETFound model could not be loaded"
    }
    print(json.dumps(status))