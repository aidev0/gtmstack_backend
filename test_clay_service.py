"""
Test script for Clay Service
Tests campaign creation, people search, and company search functionality.
Results are saved to the results/ directory.
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from services.clay_service import ClayService


# Create results directory
RESULTS_DIR = Path("results")
RESULTS_DIR.mkdir(exist_ok=True)


def save_result(filename: str, data: dict):
    """Save test results to JSON file"""
    filepath = RESULTS_DIR / filename
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2, default=str)
    print(f"✓ Saved results to {filepath}")


async def test_search_people():
    """Test Clay people search with comprehensive filters"""
    print("\n" + "="*80)
    print("TEST 1: Search People")
    print("="*80)

    clay_service = ClayService()

    # Test case: Find VPs and Directors at mid-size companies in US
    search_params = {
        "industries": ["Software development", "Financial Services"],
        "employee_count_ranges": ["201-500", "501-1000"],
        "job_titles": ["VP", "Director", "Head of"],
        "seniority_levels": ["VP", "Director"],
        "departments": ["Sales", "Marketing"],
        "countries": ["United States"],
        "limit": 50
    }

    print("\nSearch Parameters:")
    print(json.dumps(search_params, indent=2))

    print("\nExecuting search...")
    result = await clay_service.search_people(**search_params)

    print(f"\n✓ Search request sent!")
    print(f"  - Success: {result.get('success', False)}")
    print(f"  - Status: {result.get('status', 'N/A')}")
    print(f"  - Message: {result.get('message', 'N/A')}")

    if result.get('error'):
        print(f"  ⚠ Error: {result['error']}")

    # Save full results
    save_result(f"search_people_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", {
        "test": "search_people",
        "parameters": search_params,
        "result": result,
        "timestamp": datetime.now().isoformat()
    })

    # Note about webhook approach
    if result.get('success'):
        print("\n📝 Note: Using webhook approach")
        print("   Search criteria has been sent to Clay webhook.")
        print("   Results will be available in your Clay table once processed.")

    return result


async def test_search_companies():
    """Test Clay company search with comprehensive filters"""
    print("\n" + "="*80)
    print("TEST 2: Search Companies")
    print("="*80)

    clay_service = ClayService()

    # Test case: Find B2B SaaS companies in California
    search_params = {
        "industries": ["Software development"],
        "company_size_ranges": ["51-200 employees", "201-500 employees"],
        "employee_count_min": 50,
        "employee_count_max": 500,
        "company_types": ["Privately held"],
        "countries": ["United States"],
        "states": ["California"],
        "cities": ["San Francisco"],
        "company_keywords": ["SaaS", "software", "platform"],
        "ai_business_model": ["B2B"],
        "limit": 100
    }

    print("\nSearch Parameters:")
    print(json.dumps(search_params, indent=2))

    print("\nExecuting search...")
    result = await clay_service.search_companies(**search_params)

    print(f"\n✓ Search request sent!")
    print(f"  - Success: {result.get('success', False)}")
    print(f"  - Status: {result.get('status', 'N/A')}")
    print(f"  - Message: {result.get('message', 'N/A')}")

    if result.get('error'):
        print(f"  ⚠ Error: {result['error']}")

    # Save full results
    save_result(f"search_companies_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", {
        "test": "search_companies",
        "parameters": search_params,
        "result": result,
        "timestamp": datetime.now().isoformat()
    })

    # Note about webhook approach
    if result.get('success'):
        print("\n📝 Note: Using webhook approach")
        print("   Company search criteria has been sent to Clay webhook.")
        print("   Results will be available in your Clay table once processed.")

    return result


async def test_create_campaign():
    """Test Clay campaign creation"""
    print("\n" + "="*80)
    print("TEST 3: Create Campaign")
    print("="*80)

    clay_service = ClayService()

    # First, run a search to get people for the campaign
    print("\nStep 1: Searching for people to add to campaign...")
    search_criteria = {
        "industries": ["Software development"],
        "job_titles": ["VP Sales", "Director of Sales"],
        "seniority_levels": ["VP", "Director"],
        "countries": ["United States"],
        "limit": 25
    }

    # Create campaign with search criteria
    campaign_name = f"Test Outbound Campaign {datetime.now().strftime('%Y-%m-%d %H:%M')}"

    print(f"\nStep 2: Creating campaign: '{campaign_name}'")
    print("\nCampaign Configuration:")
    print(f"  - Name: {campaign_name}")
    print(f"  - Type: outbound")
    print(f"  - Auto-enrich: Yes")
    print(f"  - Search criteria: {json.dumps(search_criteria, indent=4)}")

    result = await clay_service.create_campaign(
        campaign_name=campaign_name,
        search_criteria=search_criteria,
        campaign_type="outbound",
        auto_enrich=True,
        enrich_options={
            "waterfall_email": True,
            "company_data": True,
            "phone_number": True,
            "technologies": True,
            "funding": True
        }
    )

    print(f"\n✓ Campaign request sent!")
    print(f"  - Success: {result.get('success', False)}")
    print(f"  - Status: {result.get('status', 'N/A')}")
    print(f"  - Campaign Name: {result.get('campaign_name', 'N/A')}")
    print(f"  - Message: {result.get('message', 'N/A')}")

    if result.get('error'):
        print(f"  ⚠ Error: {result['error']}")

    # Save full results
    save_result(f"create_campaign_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", {
        "test": "create_campaign",
        "campaign_name": campaign_name,
        "search_criteria": search_criteria,
        "result": result,
        "timestamp": datetime.now().isoformat()
    })

    # Note about webhook approach
    if result.get('success'):
        print("\n📝 Note: Using webhook approach")
        print("   Campaign creation request has been sent to Clay webhook.")
        print("   Campaign table will be set up in Clay once processed.")

    return result


async def test_send_to_webhook():
    """Test sending data to Clay webhook"""
    print("\n" + "="*80)
    print("TEST 4: Send to Webhook (Optional)")
    print("="*80)

    print("\n⚠ Skipping webhook test - requires actual webhook URL")
    print("  To test webhooks, configure a webhook URL in Clay and update this test.")

    # Example of how to use it:
    example_data = {
        "first_name": "John",
        "last_name": "Doe",
        "email": "john.doe@example.com",
        "company": "Example Corp",
        "title": "VP Sales"
    }

    print("\n📝 Example webhook data structure:")
    print(json.dumps(example_data, indent=2))

    return {"skipped": True, "reason": "No webhook URL configured"}


async def run_all_tests():
    """Run all Clay service tests"""
    print("\n" + "="*80)
    print("CLAY SERVICE TEST SUITE")
    print("="*80)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Results will be saved to: {RESULTS_DIR.absolute()}")

    results = {
        "test_suite": "clay_service",
        "started_at": datetime.now().isoformat(),
        "tests": {}
    }

    try:
        # Test 1: Search People
        people_result = await test_search_people()
        results["tests"]["search_people"] = {
            "status": "passed" if people_result.get('success') else "failed",
            "success": people_result.get('success', False)
        }

        # Test 2: Search Companies
        companies_result = await test_search_companies()
        results["tests"]["search_companies"] = {
            "status": "passed" if companies_result.get('success') else "failed",
            "success": companies_result.get('success', False)
        }

        # Test 3: Create Campaign
        campaign_result = await test_create_campaign()
        results["tests"]["create_campaign"] = {
            "status": "passed" if campaign_result.get('success') else "failed",
            "success": campaign_result.get('success', False)
        }

        # Test 4: Webhook (optional)
        webhook_result = await test_send_to_webhook()
        results["tests"]["send_to_webhook"] = {
            "status": "skipped",
            "reason": webhook_result.get('reason')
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
        status_icon = "✓" if status == "passed" else "⚠" if status == "skipped" else "❌"
        print(f"  {status_icon} {test_name}: {status.upper()}")

        if test_result.get("success") is not None:
            print(f"      Webhook success: {test_result['success']}")

    print(f"\n📁 All results saved to: {RESULTS_DIR.absolute()}")
    print("\n" + "="*80)


if __name__ == "__main__":
    print("\n🚀 Starting Clay Service Tests...\n")
    asyncio.run(run_all_tests())
    print("\n✨ Tests completed!\n")
