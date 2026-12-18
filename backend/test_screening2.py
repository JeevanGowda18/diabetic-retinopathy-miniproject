import urllib.request
import urllib.parse
import json

# Test uploading a screening image
test_image = r"C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend\data\uploads\p1_img3_20261218_042500.jpeg"

try:
    # Read the image file
    with open(test_image, "rb") as f:
        image_data = f.read()
    
    # Build multipart form data
    boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
    body = []
    body.append(f"--{boundary}\r\n".encode("utf-8"))
    body.append('Content-Disposition: form-data; name="file"; filename="test.jpeg"\r\n'.encode("utf-8"))
    body.append("Content-Type: image/jpeg\r\n\r\n".encode("utf-8"))
    body.append(image_data)
    body.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(body)
    
    req = urllib.request.Request(
        "http://127.0.0.1:5050/api/screenings/upload",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}
    )
    r = urllib.request.urlopen(req, timeout=10)
    result = json.loads(r.read())
    print("Upload result:", json.dumps(result, indent=2))
except Exception as e:
    print(f"Error: {e}")