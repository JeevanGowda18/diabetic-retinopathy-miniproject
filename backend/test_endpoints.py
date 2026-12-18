"""Test the API endpoints after config fix."""
import sys
sys.path.insert(0, ".")

from flask import Flask
from app import create_app

app = create_app()

with app.test_client() as client:
    # Test health endpoint
    r = client.get('/api/health')
    print('=== /api/health ===')
    print(r.status_code, r.get_json())
    print()
    
    # Test model info endpoint  
    r = client.get('/api/admin/model-info')
    print('=== /api/admin/model-info ===')
    print(r.status_code, r.get_json())
    print()
    
    # Test gmail status
    r = client.get('/api/admin/gmail-status')
    print('=== /api/admin/gmail-status ===')
    print(r.status_code, r.get_json())