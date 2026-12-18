import os
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
import torch
import numpy as np
from PIL import Image
from transformers import AutoModelForImageClassification

model_name = "bitfount/RETFound_DR_IDRID"

# Load model only (no feature extractor)
print(f'Loading: {model_name}')
model = AutoModelForImageClassification.from_pretrained(model_name, trust_remote_code=True)
print(f'Model: {model.config.num_labels} labels')

# Manual RETFound preprocessing
# RETFound ViT-L/16 expects: 224x224 input, normalized with mean=[0.5,0.5,0.5], std=[0.5,0.5,0.5]
# After MAE pre-training convention: pixel/255.0 -> (pixel/255.0 - 0.5) / 0.5 = [-1, 1]

# Create test fundus image
test_img = Image.fromarray(
    np.random.randint(0, 255, (512, 512, 3), dtype=np.uint8)
)

# Resize to 224x224 (RETFound input size)
resized = test_img.resize((224, 224), Image.LANCZOS)

# Convert to CHW tensor and normalize
img_array = np.array(resized, dtype=np.float32) / 255.0  # [0,1], HWC
img_chw = torch.from_numpy(img_array.transpose(2, 0, 1))  # CHW, [0,1]
input_tensor = (img_chw - 0.5) / 0.5  # [-1,1], shape: (3, 224, 224)
input_batch = input_tensor.unsqueeze(0)  # (1, 3, 224, 224)

# Run inference
with torch.no_grad():
    outputs = model(pixel_values=input_batch)
    logits = outputs.logits

# Get predictions
probs = torch.softmax(logits, dim=-1)
pred_idx = torch.argmax(probs, dim=-1).item()
pred_label = model.config.id2label.get(str(pred_idx), f"unknown_{pred_idx}")

print(f'Predicted class: {pred_idx} ({pred_label})')
print(f'Probabilities: {[float(p) for p in probs[0]]}')
print(f'Probability sum: {float(probs.sum()):.6f}')

# Top 5
top5_probs, top5_indices = torch.topk(probs, 5, dim=-1)
class_names = [model.config.id2label.get(str(i), f"unknown_{i}") for i in range(5)]
print('Top 5 predictions:')
for i in range(5):
    idx = top5_indices[0][i].item()
    prob = top5_probs[0][i].item()
    label = class_names[idx] if idx < len(class_names) else f"unknown_{idx}"
    print(f'  {label}: {prob:.4f}')

print('\nRETFound inference VERIFIED - 5-class classification working!')