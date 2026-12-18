import os, sys, json
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

print('='*60)
print('RETFound Loading Test')
print('='*60)

# Check Python and package versions
print(f'\nPython: {sys.version}')
import torch
print(f'PyTorch: {torch.__version__}')
print(f'CUDA available: {torch.cuda.is_available()}')

# Check if transformers is available
try:
    import transformers
    print(f'Transformers: {transformers.__version__}')
except ImportError:
    print('Transformers not installed')

# Check if torchvision is available
try:
    import torchvision
    print(f'TorchVision: {torchvision.__version__}')
except ImportError:
    print('TorchVision not installed')

# Check if timm is available
try:
    import timm
    print(f'timm: {timm.__version__}')
except ImportError:
    print('timm not installed')

print('\n' + '='*60)
print('Attempting to load RETFound_DR_IDRID model...')
print('='*60)

# Try loading the model using HuggingFace transformers
try:
    from transformers import AutoModelForImageClassification, AutoFeatureExtractor
    model_name = "bitfount/RETFound_DR_IDRID"
    print(f'\nLoading model: {model_name}')
    
    # Try to download and load just the config first
    config = AutoModelForImageClassification.from_pretrained(
        model_name,
        torch_dtype=torch.float32,
        low_cpu_mem_usage=True,
        trust_remote_code=True
    )
    print(f'Config loaded successfully!')
    print(f'  Model type: {config.model_type}')
    print(f'  Num classes: {config.num_labels if hasattr(config, "num_labels") else "N/A"}')
    print(f'  Label names: {getattr(config, "id2label", {}).get("0", "N/A")}')
    
    # Try loading the full model (this may take a while and use memory)
    try:
        model = AutoModelForImageClassification.from_pretrained(
            model_name,
            torch_dtype=torch.float32,
            low_cpu_mem_usage=True,
            trust_remote_code=True
        )
        print(f'Model loaded successfully!')
        print(f'  Model dtype: {model.dtype}')
        print(f'  Model params: {sum(p.numel() for p in model.parameters()):,}')
        
        # Test inference with a dummy image
        import numpy as np
        from PIL import Image
        
        # Create a dummy fundus-like image (640x480 roughly, retinal fundus)
        # RETFound expects 224x224 input
        dummy_image = Image.fromarray(np.random.randint(0, 255, (448, 448, 3), dtype=np.uint8))
        
        # Extract features
        features = model(**model.feature_extractor(dummy_image, return_tensors="pt"))
        print(f'Dummy inference output shape: {features.logits.shape}')
        print(f'  Logits: {features.logits}')
        
        # Get predictions
        probs = torch.softmax(features.logits, dim=-1)
        pred_idx = torch.argmax(probs, dim=-1).item()
        print(f'  Predicted class index: {pred_idx}')
        print(f'  Probabilities: {probs[0].tolist()}')
        print(f'  Prob sum: {probs.sum().item():.6f}')
        
    except Exception as e:
        print(f'Model inference error: {type(e).__name__}: {e}')
        import traceback
        traceback.print_exc()
        
except Exception as e:
    print(f'Model loading error: {type(e).__name__}: {e}')
    import traceback
    traceback.print_exc()

print('\n' + '='*60)
print('Test Complete')
print('='*60)