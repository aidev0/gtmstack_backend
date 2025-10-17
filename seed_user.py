"""
Seed initial user and credentials
Run this once to create the initial user account
"""
import os
import sys
from database import SessionLocal, engine
import models
from auth import get_password_hash, encrypt_credential
from dotenv import load_dotenv

load_dotenv()

# Create tables
models.Base.metadata.create_all(bind=engine)

def seed_initial_user():
    """Create initial user with credentials from environment variables"""
    db = SessionLocal()

    try:
        # Get credentials from environment
        user_email = os.getenv("SEED_USER_EMAIL")
        user_password = os.getenv("SEED_USER_PASSWORD")

        if not user_email or not user_password:
            print("❌ Error: SEED_USER_EMAIL and SEED_USER_PASSWORD must be set in environment")
            print("Please run: export SEED_USER_EMAIL=your@email.com")
            print("Please run: export SEED_USER_PASSWORD=yourpassword")
            sys.exit(1)

        # Check if user already exists
        existing_user = db.query(models.User).filter(models.User.email == user_email).first()

        if existing_user:
            print(f"ℹ️  User {user_email} already exists")
            return

        # Create user
        user = models.User(
            email=user_email,
            hashed_password=get_password_hash(user_password),
            full_name="Admin User",
            is_active=True,
            is_admin=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        print(f"✅ Created user: {user_email}")

        # Add credentials from .env if they exist
        clay_api_key = os.getenv("CLAY_API_KEY")
        if clay_api_key:
            cred = models.UserCredential(
                user_id=user.id,
                service_name="clay",
                credential_type="api_key",
                encrypted_value=encrypt_credential(clay_api_key),
                credential_metadata={"description": "Clay API for lead enrichment"},
                is_active=True
            )
            db.add(cred)
            print("✅ Added Clay API credential")

        sf_username = os.getenv("SALESFORCE_USERNAME")
        sf_password = os.getenv("SALESFORCE_PASSWORD")
        sf_token = os.getenv("SALESFORCE_SECURITY_TOKEN")

        if sf_username and sf_password:
            cred = models.UserCredential(
                user_id=user.id,
                service_name="salesforce",
                credential_type="password",
                encrypted_value=encrypt_credential(sf_password),
                credential_metadata={
                    "username": sf_username,
                    "security_token": sf_token or "",
                    "description": "Salesforce CRM integration"
                },
                is_active=True
            )
            db.add(cred)
            print("✅ Added Salesforce credential")

        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_key:
            cred = models.UserCredential(
                user_id=user.id,
                service_name="anthropic",
                credential_type="api_key",
                encrypted_value=encrypt_credential(anthropic_key),
                credential_metadata={"description": "Claude AI for content generation"},
                is_active=True
            )
            db.add(cred)
            print("✅ Added Anthropic/Claude credential")

        db.commit()
        print("\n✅ All done! User and credentials created successfully")

    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    seed_initial_user()
