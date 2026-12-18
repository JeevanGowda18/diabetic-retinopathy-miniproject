import os
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')

# Clear the loading error by reimporting
import importlib
import retfound_service
importlib.reload(retfound_service)

# Now try to check availability
from retfound_service import is_ret_found_available
available = is_ret_found_available()
print(f'RETFound available: {available}')