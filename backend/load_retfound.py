import os, sys
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

import torch
import numpy as np
from PIL import Image

model_name = "bitfount/RETFound_DR_IDRID"
print(f'Loading RETFound model: {model_name}')

# Load model directly
print('Loading model...')
model = AutoModelForImageClassification.from_pretrained(
    model_name,
    trust_remote_code=True
)
print('Model loaded!')

print(f'Number of labels: {model.config.num_labels}')
print(f'Label mapping: {model.config.id2label}')

# Manually preprocess image for RETFound ViT
# RETFound expects 224x224 input, normalized as per MAE pre-training
# Standard ViT preprocessing: resize to 224x224, convert to CHW, normalize with mean=[0.5,0.5,0.5], std=[0.5,0.5,0.5]

print('Testing with dummy fundus image...')
# Create a realistic-ish fundus image
dummy_image_array = np.random.randint(0, 255, (512, 512, 3), dtype=np.uint8)
dummy_pil = Image.fromarray(dummy_image_array)

# Resize to 224x224 (RETFound input size)
resized = dummy_pil.resize((224, 224))  # PIL resize

# Convert to torch tensor CHW format and normalize
img_array = np.array(resized, dtype=np.float32)  # HWC, [0, 255]
img_tensor = torch.from_numpy(img_array.transpose(2, 0, 1))  # CHW, [0, 255] as tensor

# Normalize to [-1, 1] as Vision Transformers typically expect
# (This matches MAE pre-training normalization)
img_normalized = (img_tensor / 255.0 - 0.5) / 0.5  # [0,1] -> [-1, 1], shape: (3, 224, 224)

# Add batch dimension: (1, 3, 224, 224)
input_tensor = img_normalized.unsqueeze(0)

print(f'Input tensor shape: {input_tensor.shape}')
print(f'Input tensor range: [{input_tensor.min().item():.4f}, {input_tensor.max().item():.4f}]')

# Run inference
print('Running inference...')
with torch.no_grad():
    outputs = model(pixel_values=input_tensor)
    logits = outputs.logits if hasattr(outputs, 'logits') else outputs
    print(f'Logits shape: {logits.shape}')

# Get predictions
if logits is not None:
    probs = torch.softmax(logits, dim=-1)
    pred_idx = torch.argmax(probs, dim=-1).item()
    print(f'Predicted class index: {pred_idx}')
    print(f'Predicted class label: {model.config.id2label.get(str(pred_idx), "unknown")}')
    print(f'Probabilities: {[float(p) for p in probs[0]]}')
    print(f'Probability sum: {float(probs.sum()):.6f}')
    
    # Show top 5
    top5_probs, top5_indices = torch.topk(probs, 5, dim=-1)
    class_names = [model.config.id2label.get(str(i), f"unknown_{i}") for i in range(5)]
    print(f'Top 5 predictions:')
    for i in range(5):
        idx = top5_indices[0][i].item()
        prob = top5_probs[0][i].item()
        label = class_names[idx] if idx < len(class_names) else f"unknown_{idx}"
        print(f'  {label}: {prob:.4f}')

print('\nRETFound inference TEST COMPLETE')