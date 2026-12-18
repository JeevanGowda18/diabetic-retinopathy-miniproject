import torch

ckpt = torch.load(
    'C:\\Users\\druva\\OneDrive\\Desktop\\mini\\diabetic-retinopathy-miniproject\\data\\model\\runs\\baseline_cnn_20261218_114043\\checkpoint_best.pth',
    map_location='cpu'
)
sd = ckpt['state_dict']

classifier_keys = [k for k in sd.keys() if 'classifier' in k]
print('Classifier keys:')
for k in classifier_keys:
    print(f'  {k}: {sd[k].shape}')

# Also check all keys that contain 'classifier'
print('\nAll keys containing classifier:')
for k in sd.keys():
    if 'classifier' in k.lower():
        print(f'  {k}: {sd[k].shape}')