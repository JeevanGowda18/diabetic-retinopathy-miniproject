import torch

ckpt = torch.load(
    'C:\\Users\\druva\\OneDrive\\Desktop\\mini\\diabetic-retinopathy-miniproject\\data\\model\\runs\\baseline_cnn_20261218_114043\\checkpoint_best.pth',
    map_location='cpu'
)
sd = ckpt['state_dict']

# All keys with 'features' but without 'bn'
feat_keys = [k for k in sd.keys() if 'features' in k and 'bn' not in k.lower()]
print('Feature keys (without BN):')
for k in feat_keys:
    print(f'  {k}: {sd[k].shape}')

# Non-bn, non-running stats keys
non_bn_keys = [k for k in sd.keys() if 'bn' not in k.lower() and 'running' not in k.lower() and 'num_batches' not in k.lower()]
print('\nNon-BN, non-running keys:')
for k in non_bn_keys:
    print(f'  {k}: {sd[k].shape}')