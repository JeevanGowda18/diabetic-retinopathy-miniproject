#!/usr/bin/env python
import os
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
import torch
from transformers import AutoModelForImageClassification

model_name = "bitfount/RETFound_DR_IDRID"
print(f'Loading: {model_name}')

model = AutoModelForImageClassification.from_pretrained(
    model_name,
    trust_remote_code=True
)

print(f'SUCCESS: Model loaded')
print(f'  Labels: {model.config.num_labels}')
print(f'  Label map keys: {list(model.config.id2label.keys())[:5]}')
print(f'  Label 0: {model.config.id2label.get(0)}')
print(f'  Label 4: {model.config.id2label.get(4)}')

# Verify these are the DR classes we expect
expected_classes = ['No DR', 'Mild NPDR', 'Moderate NPDR', 'Severe NPDR', 'Proliferative DR']
actual_labels = [model.config.id2label.get(i, f'UNKNOWN_{i}') for i in range(5)]
print(f'  Actual labels: {actual_labels}')
print(f'  Match expected: {actual_labels == expected_classes}')