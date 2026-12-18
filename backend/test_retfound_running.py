import os
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

# Import fresh
import sys
# Remove cached modules
for mod in list(sys.modules.keys()):
    if 'app' in mod.lower() or 'retfound' in mod.lower():
        del sys.modules[mod]

from app.retfound_service import is_ret_found_available, get_ret_found_model_info

available = is_ret_found_available()
print(f'RETFound available: {available}')

if available:
    info = get_ret_found_model_info()
    print(f'Model: {info}')
else:
    print('RETFound not available')
" 2>&1