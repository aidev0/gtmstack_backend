"""Add OpenAI credential"""
from database import SessionLocal
import models
from auth import encrypt_credential

db = SessionLocal()

# Get user
user = db.query(models.User).filter(models.User.email == "yrafati@gmail.com").first()

if not user:
    print("User not found")
    exit(1)

# Check if OpenAI credential already exists
existing = db.query(models.UserCredential).filter(
    models.UserCredential.user_id == user.id,
    models.UserCredential.service_name == "openai"
).first()

import os
openai_key = os.getenv("OPENAI_API_KEY", "your-openai-api-key-here")

if existing:
    existing.encrypted_value = encrypt_credential(openai_key)
    existing.is_active = True
    print(f"✅ Updated OpenAI credential for {user.email}")
else:
    cred = models.UserCredential(
        user_id=user.id,
        service_name="openai",
        credential_type="api_key",
        encrypted_value=encrypt_credential(openai_key),
        credential_metadata={"description": "OpenAI API for content creation"},
        is_active=True
    )
    db.add(cred)
    print(f"✅ Added OpenAI credential for {user.email}")

db.commit()
db.close()
