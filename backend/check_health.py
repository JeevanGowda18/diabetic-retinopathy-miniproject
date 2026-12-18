import os
import json
os.chdir(r'C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend')
os.environ['KERAS_BACKEND'] = 'torch'

from app import create_app
app = create_app()
with app.test_client() as client:
    r = client.get('/api/health/ready')
    data = json.loads(r.data)
    print('Health ready data:')
    for k in ['model_arch', 'model_input_size', 'ret_found_status']:
        print(f'  {k}: {data.get(k, "N/A")}')