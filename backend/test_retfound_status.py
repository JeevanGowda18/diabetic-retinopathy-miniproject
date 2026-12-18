import os
import sys
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
sys.path.insert(0, r'..\..\')  # Add parent to path for app import

from app.retfound_service import is_ret_found_available, is_efficientnet_fallback_needed

available = is_ret_found_available()
fallback_needed = is_efficientnet_fallback_needed()

print(f'RETFound available: {available}')
print(f'EfficientNet fallback needed: {fallback_needed}')
print()
print('Logic analysis:')
if available and not fallback_needed:
    print('  -> Should use RETFound primary (correct)')
elif not available and fallback_needed:
    print('  -> Should use EfficientNet fallback (correct)')
else:
    print('  -> Unexpected combination')