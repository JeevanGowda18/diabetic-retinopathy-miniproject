import urllib.request
import json

r = urllib.request.urlopen('http://127.0.0.1:5050/api/health/ready')
data = json.loads(r.read())
print(json.dumps(data, indent=2))