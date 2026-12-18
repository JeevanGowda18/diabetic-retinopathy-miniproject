import torch

ckpt = torch.load(
    'C:\\Users\\druva\\OneDrive\\Desktop\\mini\\diabetic-retinopathy-miniproject\\data\\model\\runs\\baseline_cnn_20261218_114043\\checkpoint_best.pth',
    map_location='cpu'
)

print('Checkpoint keys:', list(ckpt.keys()))

state_dict = ckpt.get('state_dict', ckpt)
print('\nAll state_dict keys and shapes:')
for k, v in state_dict.items():
    print(f'  {k}: {v.shape}')

print('\n\nClassifier-related keys:')
for k in state_dict.keys():
    if 'classifier' in k.lower():
        print(f'  {k}: {state_dict[k].shape}')

print('\n\nFeatures-related keys (first 20):')
feat_keys = [k for k in state_dict.keys() if 'features' in k.lower() or 'conv' in k.lower()][:20]
for k in feat_keys:
    print(f'  {k}: {state_dict[k].shape}')

# Check if it's a simple dict or has other structure
print('\n\nCheckpoint type:', type(ckpt))
if isinstance(ckpt, dict):
    for k, v in ckpt.items():
        print(f'  Key: {k}, Type: {type(v)}')