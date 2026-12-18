import os
import sys

# Add backend to path
sys.path.insert(0, os.getcwd())

# Test 1: import torch
print('TEST 1: Import torch')
try:
    import torch
    print('  PASS: torch imported successfully')
    print(f'  Version: {torch.__version__}')
    dev = torch.device("cpu")
    print(f'  Device: {dev}')
except Exception as e:
    print(f'  FAIL: torch import failed: {type(e).__name__}: {e}')

print()

# Test 2: import torchvision
print('TEST 2: Import torchvision')
try:
    import torchvision
    print('  PASS: torchvision imported successfully')
    print(f'  Version: {torchvision.__version__}')
except Exception as e:
    print(f'  FAIL: torchvision import failed: {type(e).__name__}: {e}')

print()

# Test 3: Check if RETFound can import
print('TEST 3: Check retfound_service import')
try:
    from retfound_service import is_ret_found_available, get_ret_found_model_info
    print('  PASS: retfound_service imported successfully')
    
    # Test 4: Check RETFound availability
    print('TEST 4: RETFound availability')
    available = is_ret_found_available()
    print(f'  RETFound available: {available}')
    
    if available:
        info = get_ret_found_model_info()
        model_arch = info.get('modelArch', 'unknown')
        num_classes = info.get('numClasses', 'unknown')
        print(f'  Model: {model_arch}')
        print(f'  Classes: {num_classes}')
except Exception as e:
    print(f'  FAIL: retfound_service import failed: {type(e).__name__}: {e}')
    import traceback
    traceback.print_exc()