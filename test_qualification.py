#!/usr/bin/env python3
"""
Test script to debug Claude qualification response parsing
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from anthropic import Anthropic

# Test prompt
prompt = """You are a sales qualification AI. Analyze this lead and provide a qualification assessment.

Campaign Context:
Product: Test Product
Product Description: A great product
Target Market: SMBs
Campaign Goals: Qualify leads

Lead Data:
{'email': 'test@example.com', 'title': 'VP Sales', 'company_name': 'Test Corp'}

IMPORTANT: Respond with ONLY a JSON object, no other text or explanation. The JSON must have this exact structure:
{
  "summary": "Brief 2-3 sentence summary of why this lead is/isn't a good fit",
  "fit_score": <number 0-100>,
  "confidence": <number 0-100>,
  "key_insights": ["insight1", "insight2", "insight3"]
}

Focus on: company size match, industry relevance, job title alignment, and potential budget/authority.

Return ONLY the JSON object, nothing else."""

# Get API key
from database import get_db
from models import UserCredential
from auth import decrypt_credential

db = next(get_db())
cred = db.query(UserCredential).filter(
    UserCredential.service_name == "anthropic"
).first()

if not cred:
    print("ERROR: No Anthropic API key found")
    sys.exit(1)

api_key = decrypt_credential(cred.encrypted_value)

print("=" * 80)
print("Testing Claude qualification response...")
print("=" * 80)

# Call Claude
client = Anthropic(api_key=api_key)

response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    messages=[{
        "role": "user",
        "content": prompt
    }]
)

print(f"\nResponse type: {type(response)}")
print(f"Response content type: {type(response.content)}")
print(f"Response content length: {len(response.content)}")

if len(response.content) > 0:
    first_content = response.content[0]
    print(f"\nFirst content block type: {type(first_content)}")
    print(f"Has 'text' attribute: {hasattr(first_content, 'text')}")

    if hasattr(first_content, 'text'):
        content_text = first_content.text
        print(f"\n{'=' * 80}")
        print("RAW RESPONSE:")
        print(f"{'=' * 80}")
        print(repr(content_text))
        print(f"\n{'=' * 80}")
        print("FORMATTED RESPONSE:")
        print(f"{'=' * 80}")
        print(content_text)
        print(f"{'=' * 80}\n")

        # Try to parse
        import json
        try:
            parsed = json.loads(content_text.strip())
            print("✓ SUCCESS: Parsed JSON directly")
            print(f"Parsed result: {json.dumps(parsed, indent=2)}")
        except json.JSONDecodeError as e:
            print(f"✗ ERROR: JSON parsing failed: {e}")
            print(f"\nAttempting to extract JSON...")

            if "{" in content_text and "}" in content_text:
                start = content_text.index("{")
                end = content_text.rindex("}") + 1
                json_str = content_text[start:end]
                print(f"Extracted JSON: {repr(json_str)}")

                try:
                    parsed = json.loads(json_str)
                    print("✓ SUCCESS: Parsed extracted JSON")
                    print(f"Parsed result: {json.dumps(parsed, indent=2)}")
                except json.JSONDecodeError as e2:
                    print(f"✗ ERROR: Still failed: {e2}")
            else:
                print("✗ ERROR: No JSON markers found in response")
