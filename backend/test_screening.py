import urllib.request
import json

# Test simple POST to screening endpoint
test_image = r"C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend\data\uploads\p1_img3_20261218_042500.jpeg"

try:
    # Try simple POST with image path
    req = urllib.request.Request(
        "http://127.0.0.1:5050/api/screenings/start",
        data=f"image_path={test_image}".encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    r = urllib.request.urlopen(req, timeout=10)
    result = json.loads(r.read())
    print("Start screening result:", json.dumps(result, indent=2))
except Exception as e:
    print(f"Error: {e}")