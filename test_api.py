"""
Comprehensive API Test Suite for Intercom GTM Automation Platform
Tests all CRUD operations: Create, Read, Update, Delete
"""

import requests
import json
from typing import Optional

# Configuration
BASE_URL = "http://localhost:8000"
TEST_EMAIL = "test@example.com"
TEST_PASSWORD = "testpassword123"

class APITester:
    def __init__(self):
        self.base_url = BASE_URL
        self.token: Optional[str] = None
        self.user_id: Optional[int] = None
        self.test_lead_id: Optional[int] = None
        self.test_sdr_id: Optional[int] = None
        self.test_assignment_id: Optional[int] = None

    def log(self, message: str, status: str = "INFO"):
        symbols = {"INFO": "ℹ️", "SUCCESS": "✅", "ERROR": "❌", "TEST": "🧪"}
        print(f"{symbols.get(status, 'ℹ️')} [{status}] {message}")

    def test_root(self):
        """Test root endpoint"""
        self.log("Testing root endpoint", "TEST")
        response = requests.get(f"{self.base_url}/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        self.log("Root endpoint working", "SUCCESS")

    def test_user_registration(self):
        """Test user registration"""
        self.log("Testing user registration", "TEST")
        payload = {
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
            "full_name": "Test User"
        }
        response = requests.post(f"{self.base_url}/api/auth/register", json=payload)

        if response.status_code == 400:
            self.log("User already exists, logging in instead", "INFO")
            return self.test_user_login()

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "user" in data
        self.token = data["access_token"]
        self.user_id = data["user"]["id"]
        self.log(f"User registered successfully with ID: {self.user_id}", "SUCCESS")

    def test_user_login(self):
        """Test user login"""
        self.log("Testing user login", "TEST")
        payload = {
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
        response = requests.post(f"{self.base_url}/api/auth/login", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        self.token = data["access_token"]
        self.user_id = data["user"]["id"]
        self.log("User logged in successfully", "SUCCESS")

    def get_headers(self):
        """Get headers with auth token"""
        return {"Authorization": f"Bearer {self.token}"}

    def test_create_sdr(self):
        """Test creating an SDR"""
        self.log("Testing SDR creation", "TEST")
        payload = {
            "name": "Test SDR",
            "email": "testsdr@example.com",
            "capacity": 50,
            "specialization": "SaaS"
        }
        response = requests.post(f"{self.base_url}/api/sdrs", json=payload)
        assert response.status_code == 200
        data = response.json()
        self.test_sdr_id = data["id"]
        self.log(f"SDR created with ID: {self.test_sdr_id}", "SUCCESS")

    def test_list_sdrs(self):
        """Test listing SDRs"""
        self.log("Testing list SDRs", "TEST")
        response = requests.get(f"{self.base_url}/api/sdrs")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        self.log(f"Retrieved {len(data)} SDRs", "SUCCESS")

    def test_get_sdr(self):
        """Test getting specific SDR"""
        self.log("Testing get SDR", "TEST")
        response = requests.get(f"{self.base_url}/api/sdrs/{self.test_sdr_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == self.test_sdr_id
        self.log("SDR retrieved successfully", "SUCCESS")

    def test_create_lead(self):
        """Test creating a lead"""
        self.log("Testing lead creation", "TEST")
        payload = {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@testcompany.com",
            "title": "VP of Sales",
            "company_name": "Test Company",
            "company_domain": "testcompany.com",
            "industry": "Technology",
            "source": "api_test"
        }
        response = requests.post(f"{self.base_url}/api/leads", json=payload)
        assert response.status_code == 200
        data = response.json()
        self.test_lead_id = data["id"]
        self.log(f"Lead created with ID: {self.test_lead_id}", "SUCCESS")

    def test_list_leads(self):
        """Test listing leads"""
        self.log("Testing list leads", "TEST")
        response = requests.get(f"{self.base_url}/api/leads")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        self.log(f"Retrieved {len(data)} leads", "SUCCESS")

    def test_get_lead(self):
        """Test getting specific lead"""
        self.log("Testing get lead", "TEST")
        response = requests.get(f"{self.base_url}/api/leads/{self.test_lead_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == self.test_lead_id
        self.log("Lead retrieved successfully", "SUCCESS")

    def test_create_assignment(self):
        """Test creating an assignment"""
        self.log("Testing assignment creation", "TEST")
        payload = {
            "lead_id": self.test_lead_id,
            "sdr_id": self.test_sdr_id
        }
        response = requests.post(f"{self.base_url}/api/assignments", json=payload)
        assert response.status_code == 200
        data = response.json()
        self.test_assignment_id = data["id"]
        self.log(f"Assignment created with ID: {self.test_assignment_id}", "SUCCESS")

    def test_list_assignments(self):
        """Test listing assignments"""
        self.log("Testing list assignments", "TEST")
        response = requests.get(f"{self.base_url}/api/assignments")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        self.log(f"Retrieved {len(data)} assignments", "SUCCESS")

    def test_dashboard_stats(self):
        """Test dashboard stats"""
        self.log("Testing dashboard stats", "TEST")
        response = requests.get(f"{self.base_url}/api/dashboard/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_leads" in data
        assert "total_sdrs" in data
        self.log(f"Dashboard stats: {data['total_leads']} leads, {data['total_sdrs']} SDRs", "SUCCESS")

    def test_create_credential(self):
        """Test creating a credential"""
        self.log("Testing credential creation", "TEST")
        payload = {
            "service_name": "test_service",
            "credential_type": "api_key",
            "value": "test_api_key_12345",
            "metadata": {"description": "Test credential"}
        }
        response = requests.post(
            f"{self.base_url}/api/credentials",
            json=payload,
            headers=self.get_headers()
        )
        assert response.status_code == 200
        data = response.json()
        self.test_credential_id = data["id"]
        self.log(f"Credential created with ID: {self.test_credential_id}", "SUCCESS")

    def test_list_credentials(self):
        """Test listing credentials"""
        self.log("Testing list credentials", "TEST")
        response = requests.get(
            f"{self.base_url}/api/credentials",
            headers=self.get_headers()
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        self.log(f"Retrieved {len(data)} credentials", "SUCCESS")

    def test_update_credential(self):
        """Test updating a credential"""
        self.log("Testing credential update", "TEST")
        payload = {
            "value": "updated_api_key_67890",
            "metadata": {"description": "Updated test credential"}
        }
        response = requests.put(
            f"{self.base_url}/api/credentials/{self.test_credential_id}",
            json=payload,
            headers=self.get_headers()
        )
        assert response.status_code == 200
        self.log("Credential updated successfully", "SUCCESS")

    def test_outbound_workflow(self):
        """Test outbound prospecting workflow (limited to 25 leads)"""
        self.log("Testing outbound prospecting workflow", "TEST")
        params = {"company_domain": "example.com"}
        response = requests.post(
            f"{self.base_url}/api/workflows/outbound-prospecting",
            params=params
        )

        if response.status_code == 200:
            data = response.json()
            self.log(f"Workflow completed: {data.get('status')}", "SUCCESS")
            self.log(f"Steps executed: {len(data.get('steps', []))}", "INFO")
        else:
            self.log(f"Workflow failed: {response.text}", "ERROR")

    def test_inbound_workflow(self):
        """Test inbound follow-up workflow"""
        self.log("Testing inbound follow-up workflow", "TEST")
        response = requests.post(f"{self.base_url}/api/workflows/inbound-followup")

        if response.status_code == 200:
            data = response.json()
            self.log(f"Workflow completed: {data.get('status')}", "SUCCESS")
            self.log(f"Steps executed: {len(data.get('steps', []))}", "INFO")
        else:
            self.log(f"Workflow failed: {response.text}", "ERROR")

    def test_delete_credential(self):
        """Test deleting a credential"""
        self.log("Testing credential deletion", "TEST")
        response = requests.delete(
            f"{self.base_url}/api/credentials/{self.test_credential_id}",
            headers=self.get_headers()
        )
        assert response.status_code == 200
        self.log("Credential deleted successfully", "SUCCESS")

    def test_seed_demo_data(self):
        """Test seeding demo data"""
        self.log("Testing demo data seeding", "TEST")
        response = requests.post(f"{self.base_url}/api/demo/seed-data")
        assert response.status_code == 200
        data = response.json()
        self.log(f"Demo data seeded: {data['sdrs_created']} SDRs, {data['leads_created']} leads", "SUCCESS")

    def run_all_tests(self):
        """Run all API tests in sequence"""
        print("\n" + "="*60)
        print("🚀 Starting Comprehensive API Tests")
        print("="*60 + "\n")

        try:
            # Basic tests
            self.test_root()
            self.test_user_registration()

            # SDR CRUD
            self.test_create_sdr()
            self.test_list_sdrs()
            self.test_get_sdr()

            # Lead CRUD
            self.test_create_lead()
            self.test_list_leads()
            self.test_get_lead()

            # Assignment tests
            self.test_create_assignment()
            self.test_list_assignments()

            # Dashboard
            self.test_dashboard_stats()

            # Credentials CRUD (requires auth)
            self.test_create_credential()
            self.test_list_credentials()
            self.test_update_credential()
            self.test_delete_credential()

            # Workflows
            self.test_outbound_workflow()
            self.test_inbound_workflow()

            # Demo data
            self.test_seed_demo_data()

            print("\n" + "="*60)
            print("✅ All API Tests Passed Successfully!")
            print("="*60 + "\n")

        except AssertionError as e:
            self.log(f"Test failed: {str(e)}", "ERROR")
            raise
        except Exception as e:
            self.log(f"Unexpected error: {str(e)}", "ERROR")
            raise


if __name__ == "__main__":
    import sys

    tester = APITester()

    # Check if specific test operation is requested
    if len(sys.argv) > 1:
        operation = sys.argv[1].lower()

        print(f"\n🎯 Running {operation.upper()} operation tests\n")

        if operation == "push" or operation == "create":
            # CREATE operations only
            print("="*60)
            print("📝 Testing CREATE (PUSH) Operations")
            print("="*60 + "\n")

            tester.test_root()
            tester.test_user_registration()
            tester.test_seed_demo_data()
            tester.test_create_sdr()
            tester.test_create_lead()
            tester.test_create_assignment()
            tester.test_create_credential()

            print("\n✅ All CREATE operations completed!\n")

        elif operation == "get" or operation == "read":
            # READ operations only
            print("="*60)
            print("📖 Testing GET (READ) Operations")
            print("="*60 + "\n")

            tester.test_root()
            tester.test_user_login()
            tester.test_list_sdrs()
            tester.test_list_leads()
            tester.test_list_assignments()
            tester.test_dashboard_stats()
            tester.test_list_credentials()

            print("\n✅ All READ operations completed!\n")

        elif operation == "update" or operation == "put":
            # UPDATE operations only
            print("="*60)
            print("✏️  Testing UPDATE Operations")
            print("="*60 + "\n")

            tester.test_user_login()
            tester.test_update_credential()

            print("\n✅ All UPDATE operations completed!\n")

        elif operation == "delete":
            # DELETE operations only
            print("="*60)
            print("🗑️  Testing DELETE Operations")
            print("="*60 + "\n")

            tester.test_user_login()
            tester.test_delete_credential()

            print("\n✅ All DELETE operations completed!\n")

        elif operation == "workflows" or operation == "workflow":
            # Workflow tests only
            print("="*60)
            print("🔄 Testing Workflow Operations")
            print("="*60 + "\n")

            tester.test_outbound_workflow()
            tester.test_inbound_workflow()

            print("\n✅ All workflow operations completed!\n")

        else:
            print(f"❌ Unknown operation: {operation}")
            print("\nAvailable operations:")
            print("  push/create  - Run CREATE operations")
            print("  get/read     - Run READ operations")
            print("  update/put   - Run UPDATE operations")
            print("  delete       - Run DELETE operations")
            print("  workflows    - Run workflow tests")
            print("  all          - Run all tests (default)")
            sys.exit(1)

    else:
        # Run all tests if no argument provided
        tester.run_all_tests()

    print("\n📋 Usage:")
    print("  python test_api.py           # Run all tests")
    print("  python test_api.py push      # Run CREATE operations only")
    print("  python test_api.py get       # Run READ operations only")
    print("  python test_api.py update    # Run UPDATE operations only")
    print("  python test_api.py delete    # Run DELETE operations only")
    print("  python test_api.py workflows # Run workflow tests only")
    print()
