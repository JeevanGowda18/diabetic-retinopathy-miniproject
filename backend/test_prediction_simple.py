import os
import sys
import json

os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

# Clear cached modules
for mod in list(sys.modules.keys()):
    if 'app' in mod or 'retfound' in mod.lower():
        del sys.modules[mod]

# Load .env
from dotenv import load_dotenv
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)

from app import create_app
from PIL import Image
import numpy as np

app = create_app()

with app.test_client() as client:
    # Test the health endpoint first
    r = client.get('/api/health/ready')
    data = json.loads(r.data)
    print('Health endpoint:')
    print(f'  model_arch: {data.get("model_arch")}')
    print(f'  model_input_size: {data.get("model_input_size")}')
    print(f'  ret_found_status: {data.get("ret_found_status")}')
    print(f'  ai_model: {data.get("ai_model")}')
    print()
    
    # Test prediction using the test route that doesn't require auth
    # Create a test image and try direct prediction
    test_img = Image.fromarray(
        np.random.randint(0, 255, (512, 512, 3), dtype=np.uint8)
    )
    
    # Try uploading without auth (might work for public endpoints)
    data = {'file': (test_img, 'test_fundus.jpg')}
    r = client.post('/api/screenings/upload', data=data, content_type='multipart/form-data')
    print(f'Upload status: {r.status_code}')
    if r.status_code == 201:
        result = json.loads(r.data)
        screening_id = result.get('id')
        print(f'Screening ID: {screening_id}')
        
        # Get prediction
        r = client.get(f'/api/screenings/{screening_id}/prediction')
        print(f'Prediction status: {r.status_code}')
        if r.status_code == 200:
            pred = json.loads(r.data)
            print(f'\nPREDICTION RESULT:')
            print(f'  predictedClass: {pred.get("predictedClass")}')
            print(f'  classLabel: {pred.get("classLabel")}')
            print(f'  confidence: {pred.get("confidence")}')
            print(f'  modelArch: {pred.get("modelArch")}')
            print(f'  probabilities: {pred.get("probabilities")}')
            print(f'  inferenceTimeMs: {pred.get("inferenceTimeMs")} ms')
            print(f'  modelVersion: {pred.get("modelVersion")}')
            print(f'  device: {pred.get("device")}')
            
            # Verify RETFound is being used
            model_arch = pred.get('modelArch', '')
            if 'RETFound' in str(model_arch):
                print('\n✅ SUCCESS: RETFound is the active model for prediction!')
            else:
                print(f'\n⚠️  WARNING: Model arch is "{model_arch}" - expected RETFound')
            
            # Verify 5-class output
            probs = pred.get('probabilities', [])
            if probs and len(probs) == 5:
                prob_sum = sum(probs)
                print(f'\nProbability sum: {prob_sum:.6f}')
                if abs(prob_sum - 1.0) < 0.01:
                    print('✅ Probabilities sum to ~1.0 (valid 5-class output)')
                else:
                    print(f'⚠️  Probabilities sum to {prob_sum:.6f} - unexpected')
        else:
            print(f'Prediction failed: {r.status_code}, {r.data}')
    else:
        print(f'Upload response: {r.data}')