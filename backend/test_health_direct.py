import os
import sys

os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

# Clear cached modules
for mod in list(sys.modules.keys()):
    if 'app' in mod or 'retfound' in mod.lower():
        del sys.modules[mod]

# Load .env manually first
from dotenv import load_dotenv
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)

# Now import the app
from app import create_app

app = create_app()

with app.test_client() as client:
    r = client.get('/api/health/ready')
    data = {}
    try:
        data = json.loads(r.data)
        print('Health endpoint response:')
        for key in ['model_arch', 'model_input_size', 'ret_found_status', 'ai_model']:
            print(f'  {key}: {data.get(key, "MISSING")}')
    except Exception as e:
        print(f'Error parsing response: {e}')
        print(f'Raw response: {r.data}')