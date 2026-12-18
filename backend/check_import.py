import os
import sys

# Add paths
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), 'app'))

# Test import
print('sys.path:', sys.path[:3])
print()

try:
    from retfound_service import is_ret_found_available, get_ret_found_model_info
    print('PASS: retfound_service imported successfully')
    
    available = is_ret_found_available()
    print(f'RETFound available: {available}')
    
    if available:
        info = get_ret_found_model_info()
        print(f'Model arch: {info.get("modelArch")}')
        print(f'Num classes: {info.get("numClasses")}')
except Exception as e:
    print(f'FAIL: {type(e).__name__}: {e}')
    import traceback
    traceback.print_exc()