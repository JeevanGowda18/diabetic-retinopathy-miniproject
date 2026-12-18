import os, sys, json
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

# Test if we can access HuggingFace and check for RETFound models
try:
    import urllib.request
    r = urllib.request.urlopen('https://huggingface.co/api/models?sort=downloads&direction=-1&limit=5', timeout=10)
    data = json.loads(r.read().decode())
    print('HuggingFace API accessible')
    print(f'Total models returned: {len(data)}')
    for m in data[:5]:
        mid = m.get('id', 'unknown')
        downloads = m.get('downloads', 'N/A')
        tags = m.get('tags', [])
        print(f'  {mid} - Downloads: {downloads} - Tags: {str(tags)[:80]}')
except Exception as e:
    print(f'HuggingFace API error: {type(e).__name__}: {e}')

# Check if RETFound models are available
try:
    r = urllib.request.urlopen('https://huggingface.co/api/models/bitfount/RETFound_DR_IDRID', timeout=10)
    data = json.loads(r.read().decode())
    print(f'bitfount/RETFound_DR_IDRID found!')
    print(f'  Tags: {data.get("tags", [])}')
    print(f'  Pipeline tag: {data.get("pipeline_tag", "N/A")}')
    print(f'  Library: {data.get("library", "N/A")}')
except Exception as e:
    print(f'bitfount/RETFound_DR_IDRID check: {type(e).__name__}: {e}')

try:
    r = urllib.request.urlopen('https://huggingface.co/api/models/open-eye/RETFound_MAE', timeout=10)
    data = json.loads(r.read().decode())
    print(f'open-eye/RETFound_MAE found!')
    print(f'  Tags: {data.get("tags", [])}')
    print(f'  Pipeline tag: {data.get("pipeline_tag", "N/A")}')
    print(f'  Library: {data.get("library", "N/A")}')
except Exception as e:
    print(f'open-eye/RETFound_MAE check: {type(e).__name__}: {e}')