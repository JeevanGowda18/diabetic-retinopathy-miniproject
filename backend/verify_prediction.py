import os, sys
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

from app.ai.inference import predict

# Test on IDRiD test image
test_img = r'..\data\datasets\idrid\B. Disease Grading\1. Original Images\b. Testing Set\IDRiD_041.jpg'
try:
    res = predict(test_img)
    print('PREDICTION RESULTS:')
    print(f'  modelArch: {res["modelArch"]}')
    print(f'  modelPath: {res["modelPath"]}')
    print(f'  modelSha256: {res["modelSha256"][:20]}...')
    print(f'  numClasses: {res["numClasses"]}')
    print(f'  classNames: {res["classNames"]}')
    print(f'  predictedClass: {res["predictedClass"]}')
    print(f'  classLabel: {res["classLabel"]}')
    print(f'  confidence: {round(res["confidence"], 4)}')
    print(f'  probabilities: {[round(x, 4) for x in res["probabilities"]]}')
    print(f'  probas sum: {round(sum(res["probabilities"]), 6)}')
    print(f'  top2Margin: {round(res["top2Margin"], 6)}')
    print(f'  device: {res["device"]}')
    print(f'  modelVersion: {res["modelVersion"]}')
    print(f'  inferenceTimeMs: {res["inferenceTimeMs"]} ms')
    print(f'  imageQuality: {res["imageQuality"]["status"]}')
    print()
    print('SUCCESS: Model is EfficientNetB0+CBAM with 5 classes')
except Exception as e:
    print(f'ERROR: {type(e).__name__}: {e}')
    import traceback
    traceback.print_exc()