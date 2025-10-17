#!/usr/bin/env python3
"""
Simple test to isolate the qualification bug
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from database import get_db
from models import Lead, Campaign, UserCredential
from auth import decrypt_credential
from anthropic import Anthropic
import json

# Get database session
db = next(get_db())

# Get first campaign
campaign = db.query(Campaign).first()
if not campaign:
    print("ERROR: No campaign found")
    sys.exit(1)

print(f"✓ Found campaign: {campaign.name}")

# Get leads for this campaign
leads = db.query(Lead).filter(Lead.campaign_id == campaign.id).all()
print(f"✓ Found {len(leads)} leads for campaign {campaign.id}")

if len(leads) == 0:
    print("ERROR: No leads found")
    sys.exit(1)

# Get Anthropic API key
cred = db.query(UserCredential).filter(
    UserCredential.service_name == "anthropic"
).first()

if not cred:
    print("ERROR: No Anthropic API key found")
    sys.exit(1)

api_key = decrypt_credential(cred.encrypted_value)
print("✓ Got Anthropic API key")

# Test with first lead
lead = leads[0]
print(f"\n{'='*80}")
print(f"Testing with lead: {lead.email}")
print(f"{'='*80}")

# Build lead context
lead_context = lead.raw_data if lead.raw_data else {
    "email": lead.email,
    "title": lead.title,
    "company_name": lead.company_name
}

print(f"\nLead context:")
print(json.dumps(lead_context, indent=2))

# Build campaign context
campaign_context = f"""Product: {campaign.product_name}
Product Description: {campaign.product_description}
Target Market: {campaign.target_market}
Campaign Goals: {campaign.campaign_description}"""

print(f"\nCampaign context:")
print(campaign_context)

# Build prompt
prompt = f"""You are a sales qualification AI. Analyze this lead and provide a qualification assessment.

Campaign Context:
{campaign_context}

Lead Data:
{lead_context}

IMPORTANT: Respond with ONLY a JSON object, no other text or explanation. The JSON must have this exact structure:
{{
  "summary": "Brief 2-3 sentence summary of why this lead is/isn't a good fit",
  "fit_score": 75,
  "confidence": 80,
  "key_insights": ["insight1", "insight2", "insight3"]
}}

Focus on: company size match, industry relevance, job title alignment, and potential budget/authority.

Return ONLY the JSON object, nothing else."""

print(f"\n{'='*80}")
print("FULL PROMPT:")
print(f"{'='*80}")
print(prompt)
print(f"{'='*80}\n")

# Call Claude
print("Calling Claude API...")
client = Anthropic(api_key=api_key)

try:
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": prompt
        }]
    )

    print(f"✓ Got response from Claude")
    print(f"Response type: {type(response)}")
    print(f"Content type: {type(response.content)}")
    print(f"Content length: {len(response.content)}")

    if len(response.content) > 0:
        first_block = response.content[0]
        print(f"First block type: {type(first_block)}")

        if hasattr(first_block, 'text'):
            content_text = first_block.text.strip()
            print(f"\n{'='*80}")
            print("RAW RESPONSE TEXT:")
            print(f"{'='*80}")
            print(repr(content_text))
            print(f"\n{'='*80}")
            print("FORMATTED RESPONSE:")
            print(f"{'='*80}")
            print(content_text)
            print(f"{'='*80}\n")

            # Try to parse JSON
            print("Attempting to parse JSON...")
            try:
                result = json.loads(content_text)
                print("✓✓✓ SUCCESS! Parsed JSON:")
                print(json.dumps(result, indent=2))
                print(f"\nSummary: {result.get('summary')}")
                print(f"Fit Score: {result.get('fit_score')}")
                print(f"Confidence: {result.get('confidence')}")
            except json.JSONDecodeError as e:
                print(f"✗✗✗ JSON PARSE ERROR: {e}")
                print(f"Error at position {e.pos}")
                print(f"Error message: {e.msg}")
        else:
            print("✗ First block has no 'text' attribute")
    else:
        print("✗ Response content is empty")

except Exception as e:
    print(f"✗✗✗ ERROR: {type(e).__name__}: {str(e)}")
    import traceback
    traceback.print_exc()
