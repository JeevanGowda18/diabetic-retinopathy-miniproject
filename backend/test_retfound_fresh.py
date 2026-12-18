import sys
import os

# Add the app directory to path
sys.path.insert(0, r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend\app')

# Clear any cached modules that might interfere
for mod in list(sys.modules.keys()):
    if 'app' in mod or 'retfound' in mod.lower():
        del sys.modules[mod]

# Now import fresh - directly from the service module (app.retfound_service)
from retfound_service import is_ret_found_available, get_ret_found_model_info

available = is_ret_found_available()
print(f'RETFound available: {available}')

if available:
    info = get_ret_found_model_info()
    print(f'Model info: {info}')
else:
    print('RETFound not available')