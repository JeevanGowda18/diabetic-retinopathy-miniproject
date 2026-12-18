import os
import sys

os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
sys.path.insert(0, '.')
sys.path.insert(0, 'app')

from app.ai.inference import _load_checkpoint_model, preprocess_image, predict
from PIL import Image
import numpy as np

# Load model
model, meta = _load_checkpoint_model()
print(f'Model: {meta["arch"]}')
print(f'Classes: {meta["numClasses"]}')

# Create a test image as numpy array, convert to PIL
test_img_array = np.random.randint(0, 255, (512, 512, 3), dtype=np.uint8)
test_img = Image.fromarray(test_img_array, mode='RGB')

# Run prediction
result = predict(test_img)
print(f'Predicted class: {result["predictedClass"]}')
print(f'Class label: {result["classLabel"]}')
print(f'Confidence: {result["confidence"]}')
print(f'Probabilities: {result["probabilities"]}')
print(f'Probability sum: {sum(result["probabilities"]):.4f}')
print(f'Model arch: {result["modelArch"]}')
print(f'Inference time: {result["inferenceTimeMs"]} ms')