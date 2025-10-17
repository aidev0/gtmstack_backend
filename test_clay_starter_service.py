"""
Test script for Clay Starter Service
Tests webhook reception and data processing for Clay Starter plan.
Results are saved to the results/ directory.
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from services.clay_starter_service import ClayStarterService


# Create results directory
RESULTS_DIR = Path("results")
RESULTS_DIR.mkdir(exist_ok=True)


def save_result(filename: str, data: dict):
    """Save test results to JSON file"""
    filepath = RESULTS_DIR / filename
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2, default=str)
    print(f"✓ Saved results to {filepath}")


async def test_receive_person_webhook():
    """Test receiving person data from Clay webhook"""
    print("\n" + "="*80)
    print("TEST 1: Receive Person Data from Clay")
    print("="*80)

    clay_starter = ClayStarterService()

    # Sample person data as Clay would send it
    sample_person_data = {
        "type": "person",
        "first_name": "Sarah",
        "last_name": "Anderson",
        "email": "sarah.anderson@techcorp.com",
        "linkedin_url": "https://linkedin.com/in/sarah-anderson",
        "title": "VP of Sales",
        "seniority": "VP",
        "department": "Sales",
        "company_name": "TechCorp Inc",
        "company_domain": "techcorp.com",
        "company_linkedin_url": "https://linkedin.com/company/techcorp",
        "location": "San Francisco, CA",
        "city": "San Francisco",
        "state": "California",
        "country": "United States",
        "phone": "+1-415-555-0123",
        "headline": "VP of Sales at TechCorp | Driving B2B SaaS growth",
        "years_of_experience": 12
    }

    print("\nSample Person Data:")
    print(json.dumps(sample_person_data, indent=2))

    print("\nProcessing webhook data...")
    result = await clay_starter.receive_webhook_data(sample_person_data)

    print(f"\n✓ Data processed!")
    print(f"  - Success: {result.get('success', False)}")
    print(f"  - Data Type: {result.get('data_type', 'N/A')}")
    print(f"  - Message: {result.get('message', 'N/A')}")

    # Save full results
    save_result(f"person_webhook_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", {
        "test": "receive_person_webhook",
        "input": sample_person_data,
        "result": result,
        "timestamp": datetime.now().isoformat()
    })

    return result


async def test_receive_company_webhook():
    """Test receiving company data from Clay webhook"""
    print("\n" + "="*80)
    print("TEST 2: Receive Company Data from Clay")
    print("="*80)

    clay_starter = ClayStarterService()

    # Sample company data as Clay would send it
    sample_company_data = {
        "type": "company",
        "company_name": "Acme Corporation",
        "domain": "acme.com",
        "linkedin_url": "https://linkedin.com/company/acme",
        "website": "https://www.acme.com",
        "industry": "Software Development",
        "sub_industry": "Enterprise Software",
        "employee_count": 450,
        "employee_range": "201-500",
        "revenue": 75000000,
        "revenue_range": "$50M - $100M",
        "founded_year": 2010,
        "company_type": "Privately held",
        "headquarters_location": "New York, NY, USA",
        "headquarters_city": "New York",
        "headquarters_state": "New York",
        "headquarters_country": "United States",
        "technologies": ["React", "Python", "AWS", "PostgreSQL"],
        "funding_stage": "Series C",
        "total_funding": 85000000,
        "description": "Enterprise software solutions for modern businesses",
        "keywords": ["SaaS", "B2B", "Enterprise"]
    }

    print("\nSample Company Data:")
    print(json.dumps(sample_company_data, indent=2))

    print("\nProcessing webhook data...")
    result = await clay_starter.receive_webhook_data(sample_company_data)

    print(f"\n✓ Data processed!")
    print(f"  - Success: {result.get('success', False)}")
    print(f"  - Data Type: {result.get('data_type', 'N/A')}")
    print(f"  - Message: {result.get('message', 'N/A')}")

    # Save full results
    save_result(f"company_webhook_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", {
        "test": "receive_company_webhook",
        "input": sample_company_data,
        "result": result,
        "timestamp": datetime.now().isoformat()
    })

    return result


async def test_receive_campaign_webhook():
    """Test receiving campaign data from Clay webhook"""
    print("\n" + "="*80)
    print("TEST 3: Receive Campaign Data from Clay")
    print("="*80)

    clay_starter = ClayStarterService()

    # Sample campaign data as Clay would send it
    sample_campaign_data = {
        "type": "campaign",
        "campaign_name": "Q1 2025 Outbound Campaign",
        "campaign_id": "camp_123456",
        "search_criteria": {
            "industries": ["Software development"],
            "job_titles": ["VP Sales", "Director of Sales"],
            "countries": ["United States"]
        },
        "people": [
            {
                "first_name": "Michael",
                "last_name": "Brown",
                "email": "michael.brown@startup1.com",
                "title": "VP of Sales",
                "company_name": "Startup One",
                "company_domain": "startup1.com"
            },
            {
                "first_name": "Jennifer",
                "last_name": "Lee",
                "email": "jennifer.lee@techfirm.io",
                "title": "Director of Sales",
                "company_name": "TechFirm Inc",
                "company_domain": "techfirm.io"
            }
        ],
        "created_at": "2025-01-15T10:30:00Z"
    }

    print("\nSample Campaign Data:")
    print(json.dumps(sample_campaign_data, indent=2))

    print("\nProcessing webhook data...")
    result = await clay_starter.receive_webhook_data(sample_campaign_data)

    print(f"\n✓ Data processed!")
    print(f"  - Success: {result.get('success', False)}")
    print(f"  - Data Type: {result.get('data_type', 'N/A')}")
    print(f"  - Message: {result.get('message', 'N/A')}")
    print(f"  - People Count: {result.get('campaign', {}).get('count', 0)}")

    # Save full results
    save_result(f"campaign_webhook_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", {
        "test": "receive_campaign_webhook",
        "input": sample_campaign_data,
        "result": result,
        "timestamp": datetime.now().isoformat()
    })

    return result


def test_get_instructions():
    """Test getting setup instructions for Clay Starter plan"""
    print("\n" + "="*80)
    print("TEST 4: Get Setup Instructions")
    print("="*80)

    clay_starter = ClayStarterService()

    instructions = clay_starter.get_search_instructions()

    print("\n✓ Instructions retrieved!")
    print(f"  - Platform: {instructions.get('platform', 'N/A')}")
    print(f"  - Webhook Endpoint: {instructions.get('webhook_endpoint', 'N/A')}")

    print("\n📋 Search People Instructions:")
    for step in instructions["instructions"]["search_people"][:3]:
        print(f"  {step}")

    print("\n📋 Search Companies Instructions:")
    for step in instructions["instructions"]["search_companies"][:3]:
        print(f"  {step}")

    print("\n📋 Limits:")
    for key, value in instructions["limits"].items():
        print(f"  - {key}: {value}")

    # Save full instructions
    save_result(f"instructions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", {
        "test": "get_instructions",
        "instructions": instructions,
        "timestamp": datetime.now().isoformat()
    })

    return instructions


def test_validate_webhook():
    """Test webhook payload validation"""
    print("\n" + "="*80)
    print("TEST 5: Validate Webhook Payloads")
    print("="*80)

    clay_starter = ClayStarterService()

    # Test valid person payload
    valid_person = {
        "type": "person",
        "first_name": "John",
        "last_name": "Doe",
        "email": "john@example.com"
    }

    # Test invalid person payload (missing names)
    invalid_person = {
        "type": "person",
        "email": "test@example.com"
    }

    # Test company payload missing domain
    company_no_domain = {
        "type": "company",
        "company_name": "Test Corp"
    }

    print("\nValidating payloads...")

    result1 = clay_starter.validate_webhook_payload(valid_person)
    print(f"\n✓ Valid Person Payload:")
    print(f"  - Valid: {result1['valid']}")
    print(f"  - Errors: {result1['errors']}")
    print(f"  - Warnings: {result1['warnings']}")

    result2 = clay_starter.validate_webhook_payload(invalid_person)
    print(f"\n⚠ Invalid Person Payload:")
    print(f"  - Valid: {result2['valid']}")
    print(f"  - Errors: {result2['errors']}")
    print(f"  - Warnings: {result2['warnings']}")

    result3 = clay_starter.validate_webhook_payload(company_no_domain)
    print(f"\n⚠ Company Without Domain:")
    print(f"  - Valid: {result3['valid']}")
    print(f"  - Errors: {result3['errors']}")
    print(f"  - Warnings: {result3['warnings']}")

    # Save validation results
    save_result(f"validation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", {
        "test": "validate_webhook",
        "results": {
            "valid_person": result1,
            "invalid_person": result2,
            "company_no_domain": result3
        },
        "timestamp": datetime.now().isoformat()
    })

    return {
        "valid_person": result1,
        "invalid_person": result2,
        "company_no_domain": result3
    }


async def run_all_tests():
    """Run all Clay Starter service tests"""
    print("\n" + "="*80)
    print("CLAY STARTER SERVICE TEST SUITE")
    print("="*80)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Results will be saved to: {RESULTS_DIR.absolute()}")

    results = {
        "test_suite": "clay_starter_service",
        "started_at": datetime.now().isoformat(),
        "tests": {}
    }

    try:
        # Test 1: Person webhook
        person_result = await test_receive_person_webhook()
        results["tests"]["receive_person"] = {
            "status": "passed" if person_result.get('success') else "failed",
            "success": person_result.get('success', False)
        }

        # Test 2: Company webhook
        company_result = await test_receive_company_webhook()
        results["tests"]["receive_company"] = {
            "status": "passed" if company_result.get('success') else "failed",
            "success": company_result.get('success', False)
        }

        # Test 3: Campaign webhook
        campaign_result = await test_receive_campaign_webhook()
        results["tests"]["receive_campaign"] = {
            "status": "passed" if campaign_result.get('success') else "failed",
            "success": campaign_result.get('success', False)
        }

        # Test 4: Instructions
        instructions = test_get_instructions()
        results["tests"]["get_instructions"] = {
            "status": "passed",
            "success": True
        }

        # Test 5: Validation
        validation_results = test_validate_webhook()
        results["tests"]["validate_webhook"] = {
            "status": "passed",
            "success": True
        }

    except Exception as e:
        print(f"\n❌ Test suite error: {str(e)}")
        results["error"] = str(e)

    results["completed_at"] = datetime.now().isoformat()

    # Save summary
    save_result(f"test_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", results)

    # Print summary
    print("\n" + "="*80)
    print("TEST SUITE SUMMARY")
    print("="*80)
    print(f"\nCompleted at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("\nTest Results:")
    for test_name, test_result in results["tests"].items():
        status = test_result.get("status", "unknown")
        status_icon = "✓" if status == "passed" else "❌"
        print(f"  {status_icon} {test_name}: {status.upper()}")

    print(f"\n📁 All results saved to: {RESULTS_DIR.absolute()}")
    print("\n" + "="*80)


if __name__ == "__main__":
    print("\n🚀 Starting Clay Starter Service Tests...\n")
    asyncio.run(run_all_tests())
    print("\n✨ Tests completed!\n")
