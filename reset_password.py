"""Reset user password"""
import os
import sys
from database import SessionLocal
import models
from auth import get_password_hash

db = SessionLocal()

# Get user
user = db.query(models.User).filter(models.User.email == "yrafati@gmail.com").first()

if not user:
    print("User not found")
    sys.exit(1)

# Reset password
new_password = "kN42QBbcQTUnejX"
user.hashed_password = get_password_hash(new_password)

db.commit()
print(f"✅ Password reset for {user.email}")
print(f"New password: {new_password}")
