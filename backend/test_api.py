import urllib.request
import json

try:
    r = urllib.request.urlopen('http://127.0.0.1:5050/api/health/ready', timeout=5)
    print(json.loads(r.read()))
except Exception as e:
    print(f'Error: {e}')