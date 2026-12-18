import os, sys, json
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')

# Get file listing from the model repo
try:
    import urllib.request
    r = urllib.request.urlopen('https://huggingface.co/api/bitfount/RETFound_DR_IDRID/git/revisions/main', timeout=15)
    print('Got response, length:', len(r.read()))
except Exception as e:
    print(f'Error: {type(e).__name__}: {e}')

# Try the tags API
try:
    import urllib.request
    r = urllib.request.urlopen('https://huggingface.co/api/bitfount/RETFound_DR_IDRID', timeout=15)
    content = r.read().decode()
    # Look for file information
    print('Response length:', len(content))
    # Search for .pth files
    import re
    pth_files = re.findall(r'[^"]+\.pth["\']', content)
    print(f'.pth files found: {pth_files[:5]}')
except Exception as e:
    print(f'Error: {type(e).__name__}: {e}')