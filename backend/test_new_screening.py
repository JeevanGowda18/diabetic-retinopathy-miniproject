import os, sys
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

import urllib.request, json, urllib.parse

# Test: check screenings and model
print('=== Testing New Screening Model ===\\n')

# Check health
r = urllib.request.urlopen('http://127.0.0.1:5050/api/health')
data = json.loads(r.read().decode())
print('1. Health:', data)

# Check ready
r = urllib.request.urlopen('http://127.0.0.1:5050/api/health/ready')
data = json.loads(r.read().decode())
print('2. Ready: model_arch =', data.get('model_arch'), ', input_size =', data.get('model_input_size'))

# List screenings to see existing ones
try:
    r = urllib.request.urlopen('http://127.0.0.1:5050/api/screenings/list')
    screenings = json.loads(r.read().decode())
    items = screenings.get('items', [])
    print(f'\\n3. Total screenings: {len(items)}')
    for s in items[:5]:
        pred = s.get('prediction')
        pred_data = pred.get('modelArch') if pred else None
        print(f'   {s["screeningId"]}: status={s["status"]}, modelArch={pred_data}, classLabel={pred.get("classLabel") if pred else None}')
except Exception as e:
    print(f'\\n3. Error listing screenings: {e}')

# Check the database directly for model arch
print('\\n4. Checking if new screenings have correct model arch...')