import urllib.request
import json

# First login to get auth token
import ssl
ssl_context = ssl.create_default_context()

# Test prediction endpoint - this may require auth, let's just check the response
r = urllib.request.urlopen('http://127.0.0.1:5050/api/screenings/list')
data = json.loads(r.read())
print('Screenings list response:')
print(f'  Status: {data.get("status", "unknown")}')
print(f'  Count: {data.get("count", "unknown")}')

# Try a prediction if there are screenings
if data.get('screenings') and len(data['screenings']) > 0:
    screening_id = data['screenings'][0]['id']
    print(f'\nGetting prediction for screening ID: {screening_id}')
    r = urllib.request.urlopen(f'http://127.0.0.1:5050/api/screenings/{screening_id}/prediction')
    pred = json.loads(r.read())
    print(f'\nPrediction result:')
    print(f'  predictedClass: {pred.get("predictedClass")}')
    print(f'  classLabel: {pred.get("classLabel")}')
    print(f'  confidence: {pred.get("confidence")}')
    print(f'  modelArch: {pred.get("modelArch")}')
    print(f'  probabilities: {pred.get("probabilities")}')
    print(f'  inferenceTimeMs: {pred.get("inferenceTimeMs")} ms')
    print(f'  modelVersion: {pred.get("modelVersion")}')
    
    # Verify RETFound is being used
    model_arch = pred.get('modelArch', '')
    if 'RETFound' in str(model_arch):
        print('\n✅ SUCCESS: RETFound is the active model for prediction!')
    else:
        print(f'\n⚠️  Model arch is: {model_arch}')
else:
    print('\nNo screenings found - would need to upload an image first')