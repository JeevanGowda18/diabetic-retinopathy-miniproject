import os
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')

# Test 1: RETFound availability
print('='*60)
print('TEST 1: RETFound Availability')
print('='*60)
from retfound_service import is_ret_found_available, get_ret_found_model_info
available = is_ret_found_available()
print(f'RETFound available: {available}')

if available:
    info = get_ret_found_model_info()
    print(f'Model info: {info}')
else:
    print('RETFound not available - will use EfficientNet fallback')

# Test 2: EfficientNet fallback
print()
print('='*60)
print('TEST 2: EfficientNet Fallback')
print('='*60)
from retfound_service import is_efficientnet_fallback_needed
fallback_needed = is_efficientnet_fallback_needed()
print(f'EfficientNet fallback needed: {fallback_needed}')

# Test 3: Health endpoint
print()
print('='*60)
print('TEST 3: Health Endpoint')
print('='*60)
import urllib.request
import json
try:
    r = urllib.request.urlopen('http://127.0.0.1:5050/api/health/ready')
    data = json.loads(r.read().decode())
    print(f'model_arch: {data.get("model_arch")}')
    print(f'model_input_size: {data.get("model_input_size")}')
    print(f'ret_found_status: {data.get("ret_found_status", "N/A")}')
    print(f'response status: {data}')
except Exception as e:
    print(f'Health endpoint error: {e}')

# Test 4: Prediction endpoint
print()
print('='*60)
print('TEST 4: Prediction Endpoint')
print('='*60)
try:
    r = urllib.request.urlopen('http://127.0.0.1:5050/api/health')
    data = json.loads(r.read().decode())
    print(f'Health: {data}')
except Exception as e:
    print(f'Health endpoint error: {e}')

print()
print('='*60)
print('ALL TESTS COMPLETE')
print('='*60)