import urllib.request
import json

# Try to login
try:
    # Login request
    values = {
        "email": "test@test.com",
        "password": "testpass"
    }
    data = urllib.parse.urlencode(values).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:5050/api/auth/login",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    r = urllib.request.urlopen(req, timeout=5)
    result = json.loads(r.read())
    print("Login result:", json.dumps(result, indent=2))
    token = result.get("access_token", result.get("token", ""))
    print(f"Got token: {token[:20]}...")
except Exception as e:
    print(f"Login error: {e}")

# Try health without auth
try:
    req = urllib.request.Request("http://127.0.0.1:5050/api/health")
    r = urllib.request.urlopen(req, timeout=5)
    result = json.loads(r.read())
    print("Health result:", json.dumps(result, indent=2))
except Exception as e:
    print(f"Health error: {e}")