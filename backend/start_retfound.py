import os
import sys

os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

# Clear any cached model state
for mod in list(sys.modules.keys()):
    if 'app' in mod or 'retfound' in mod.lower():
        del sys.modules[mod]

# Force fresh import of retfound service
from importlib import reload
import app.retfound_service
reload(app.retfound_service)

from app import create_app
app = create_app()

print('Flask app created successfully')
model_arch = app.config.get('MODEL_ARCH', 'unknown')
print(f'Model: {model_arch}')

# Test the health endpoint
with app.test_client() as client:
    r = client.get('/api/health/ready')
    data = {}
    try:
        data = json.loads(r.data)
    except:
        pass
    print()
    print('HEALTH ENDPOINT RESULTS:')
    print(f'  model_arch: {data.get("model_arch")}')
    print(f'  model_input_size: {data.get("model_input_size")}')
    print(f'  ret_found_status: {data.get("ret_found_status")}')
    print(f'  ai_model: {data.get("ai_model")}')
    
    # Check if RETFound is the primary model
    if data.get('model_arch') and 'RETFound' in str(data.get('model_arch')):
        print()
        print('SUCCESS: RETFound is the primary model in health endpoint')
    else:
        print()
        print('WARNING: RETFound may not be the primary model')

# Test prediction endpoint with a dummy image
from PIL import Image
import numpy as np

with app.test_client() as client:
    # Create a test image
    test_img = Image.fromarray(
        np.random.randint(0, 255, (512, 512, 3), dtype=np.uint8)
    )
    
    # Upload and predict
    r = client.post('/api/screenings/upload', data={'file': (test_img, 'test.jpg')}, content_type='multipart/form-data')
    
    if r.status_code == 201:
        result = json.loads(r.data)
        print()
        print('PREDICTION RESULT:')
        print(f'  predictedClass: {result.get("predictedClass")}')
        print(f'  classLabel: {result.get("classLabel")}')
        print(f'  confidence: {result.get("confidence")}')
        print(f'  modelArch: {result.get("modelArch")}')
        print(f'  probabilities: {result.get("probabilities")}')
        
        # Check if RETFound was used
        if result.get('modelArch') and 'RETFound' in str(result.get('modelArch')):
            print()
            print('SUCCESS: RETFound was used for prediction')
        else:
            print()
            print('WARNING: EfficientNet or other model was used for prediction')
    else:
        print(f'Upload failed: {r.status_code}, {r.data}')