"""Test chat endpoint"""
import requests
from database import SessionLocal
from models import User
from auth import create_access_token

# Get user token
db = SessionLocal()
user = db.query(User).filter(User.email == "yrafati@gmail.com").first()
if not user:
    print("❌ User not found")
    exit(1)

token = create_access_token({"sub": user.email})
print(f"✅ Got token for user: {user.email}")

# Test chat endpoint
url = "http://localhost:8000/api/chat/completion"
headers = {
    "Authorization": f"Bearer {token}"
}
params = {
    "session_id": "test-session-123",
    "message": "hi"
}

print(f"\n🔍 Testing: POST {url}")
print(f"   Params: {params}")

response = requests.post(url, headers=headers, params=params)
print(f"\n   Status: {response.status_code}")
print(f"   Response: {response.text[:500]}")

if response.status_code != 200:
    print(f"\n❌ Error!")
    try:
        error_detail = response.json()
        print(f"   Detail: {error_detail}")
    except:
        pass

db.close()
