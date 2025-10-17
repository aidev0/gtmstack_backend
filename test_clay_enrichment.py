"""Test Clay API enrichment"""
import requests
from database import SessionLocal
import models
from auth import decrypt_credential
import json

# Get Clay API key from database
db = SessionLocal()
user = db.query(models.User).filter(models.User.email == "yrafati@gmail.com").first()
if not user:
    print("❌ User not found")
    exit(1)

clay_cred = db.query(models.UserCredential).filter(
    models.UserCredential.user_id == user.id,
    models.UserCredential.service_name == "clay"
).first()

if not clay_cred:
    print("❌ Clay credential not found")
    exit(1)

clay_api_key = decrypt_credential(clay_cred.encrypted_value)
print(f"✅ Found Clay API key: {clay_api_key}")
print(f"   Key length: {len(clay_api_key)} characters")

# Test different Clay API versions and endpoints
print("\n🔍 Testing Clay API...")

headers = {
    "X-API-KEY": clay_api_key,
    "Content-Type": "application/json"
}

# Also try with Bearer token format
bearer_headers = {
    "Authorization": f"Bearer {clay_api_key}",
    "Content-Type": "application/json"
}

# Test various potential endpoints
endpoints_to_test = [
    ("https://app.clay.com/api/workspaces", "GET", headers, "Workspaces (X-API-KEY)"),
    ("https://app.clay.com/api/tables", "GET", headers, "Tables (X-API-KEY)"),
    ("https://api.clay.com/api/v1/workspaces", "GET", bearer_headers, "Workspaces v1 (Bearer)"),
    ("https://api.clay.com/api/v1/tables", "GET", bearer_headers, "Tables v1 (Bearer)"),
]

print("\nTesting various endpoints to find the correct API structure...")
for url, method, hdrs, description in endpoints_to_test:
    print(f"\n📍 {description}: {url}")
    try:
        if method == "GET":
            response = requests.get(url, headers=hdrs, timeout=10)
        else:
            response = requests.post(url, headers=hdrs, timeout=10)

        print(f"   Status: {response.status_code}")

        if response.status_code == 200:
            print(f"   ✅ Success!")
            try:
                data = response.json()
                print(f"   Response preview: {json.dumps(data, indent=2)[:200]}...")
            except:
                print(f"   Response: {response.text[:200]}...")
        elif response.status_code == 401:
            print(f"   ❌ Unauthorized - API key format might be incorrect")
        elif response.status_code == 404:
            print(f"   ❌ Not found - endpoint might not exist")
        else:
            print(f"   ⚠️  Response: {response.text[:200]}")

    except requests.exceptions.Timeout:
        print(f"   ⏱️  Request timed out")
    except Exception as e:
        print(f"   ❌ Error: {str(e)[:100]}")

# Summary
print("\n" + "="*60)
print("SUMMARY:")
print("="*60)
print("Clay API Key retrieved successfully from database")
print(f"API Key: {clay_api_key[:15]}... (length: {len(clay_api_key)})")
print("\nNote: Clay's current API structure may require:")
print("  • OAuth authentication instead of API keys")
print("  • Access through their web app/UI for enrichment")
print("  • Webhook-based integration")
print("\nFor production integration, consider:")
print("  1. Check Clay's latest API documentation")
print("  2. Use Clay's official SDKs if available")
print("  3. Implement OAuth flow for proper authentication")

db.close()
print("\n✅ Clay API testing completed")
