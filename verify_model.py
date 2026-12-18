"""Verify the model file and configuration."""
import os
os.environ["KERAS_BACKEND"] = "torch"
import sys
sys.path.insert(0, ".")

from pathlib import Path
import hashlib

# Check model file
p = Path('dr_448.keras')
print("=" * 60)
print("MODEL FILE CHECK")
print("=" * 60)
print("File exists (project root):", p.exists())
if p.exists():
    print("Size:", p.stat().st_size)
    data = p.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    print("SHA256:", sha)
    print("Expected: 188FBFF67476DB7EA795A498C9F164DBAC47D6668BF2A8662BCB853502E68813")
    print("Match:", sha.upper() == '188FBFF67476DB7EA795A498C9F164DBAC47D6668BF2A8662BCB853502E68813')

print()

# Check .env
print("=" * 60)
print(".ENV CONFIGURATION")
print("=" * 60)
env_content = Path('.env').read_text()
for line in env_content.splitlines():
    line = line.strip()
    if line and not line.startswith('#'):
        parts = line.split('=', 1)
        if len(parts) == 2:
            print(f"{parts[0]}: {parts[1]}")

print()

# Try to import and test the model
print("=" * 60)
print("MODEL LOAD TEST")
print("=" * 60)
import os
os.environ["KERAS_BACKEND"] = "torch"

try:
    from app.ai.inference import predict
    img = r'..\data\datasets\idrid\B. Disease Grading\1. Original Images\b. Testing Set\IDRiD_041.jpg'
    res = predict(img)
    print("Predicted class:", res["predictedClass"])
    print("Class label:", res["classLabel"])
    print("Confidence:", round(res["confidence"], 4))
    print("Probabilities:", [round(x, 4) for x in res["probabilities"]])
    print("Model path:", res["modelPath"])
    print("Model arch:", res["modelArch"])
    print("Num classes:", res["numClasses"])
    print("Probabilities sum:", sum(res["probabilities"]))
except Exception as e:
    import traceback
    print("ERROR:", type(e).__name__, e)
    traceback.print_exc()