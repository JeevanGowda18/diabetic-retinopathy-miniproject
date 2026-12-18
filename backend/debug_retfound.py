import os
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')

# Test RETFound availability
from retfound_service import is_ret_found_available, _load_ret_found_model

try:
    available = is_ret_found_available()
    print(f'RETFound available: {available}')
except Exception as e:
    print(f'Error calling is_ret_found_available(): {type(e).__name__}: {e}')
    import traceback
    traceback.print_exc()

# Try loading directly
print()
print('Trying direct load...')
try:
    model, fe = _load_ret_found_model()
    print('Direct load succeeded!')
    print(f'Model: {model.config.num_labels} labels')
except Exception as e:
    print(f'Direct load failed: {type(e).__name__}: {e}')
    import traceback
    traceback.print_exc()