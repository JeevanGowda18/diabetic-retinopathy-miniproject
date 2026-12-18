import os, sys, json
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')

# Check model info on HuggingFace
try:
    import urllib.request
    r = urllib.request.urlopen('https://huggingface.co/api/models/bitfount/RETFound_DR_IDRID', timeout=15)
    data = json.loads(r.read().decode())
    print('Model card found!')
    print(f'  ID: {data.get("id", "N/A")}')
    print(f'  Downloads: {data.get("downloads", "N/A")}')
    print(f'  Likes: {data.get("likes", "N/A")}')
    print(f'  Tags: {data.get("tags", [])}')
    print(f'  Pipeline tag: {data.get("pipeline_tag", "N/A")}')
    print(f'  Library: {data.get("library", "N/A")}')
    print(f'  Model type: {data.get("model_type", "N/A")}')
    
    # Check if it has a repo_url
    print(f'  Repo URL: {data.get("repo_url", "N/A")}')
    
    # Check tags for more info
    for tag in data.get("tags", []):
        print(f'  Tag: {tag}')
except Exception as e:
    print(f'Error checking model: {type(e).__name__}: {e}')

# Try to get file listing
try:
    r = urllib.request.urlopen('https://huggingface.co/api/models/bitfount/RETFound_DR_IDRID/refs', timeout=15)
    data = json.loads(r.read().decode())
    print(f'\nRefs: {len(data)}')
    for item in data[:10]:
        print(f'  {item.get("sha", "N/A")[:12]}... {item.get("path", "N/A")}')
except Exception as e:
    print(f'Error getting refs: {type(e).__name__}: {e}')