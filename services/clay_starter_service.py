"""
Clay Starter Plan Service

This service is designed for Clay's Starter plan which provides:
- Create Unlimited Tables
- Export to CSV
- Use Your Own API Keys
- Up to 5,000 people/companies per search

Key workflow for Starter plan:
- Searches are created manually in Clay dashboard
- Results are exported to CSV
- CSV is uploaded to backend via API
"""

import csv
import io
from typing import Optional, Dict, List, Any
from config import get_settings

settings = get_settings()


class ClayStarterService:
    """
    Service for Clay Starter plan integration.

    Workflow:
    1. Create searches/campaigns in Clay dashboard UI
    2. Export results to CSV from Clay
    3. Upload CSV file to API endpoint
    4. This service parses and processes the CSV data
    5. Data is stored and made available to your AI agent/API
    """

    def __init__(self):
        self.api_key = settings.clay_api_key

    def parse_csv_people(self, csv_content: str) -> Dict[str, Any]:
        """
        Parse CSV file containing people data from Clay.

        Expected CSV columns (flexible - maps common Clay export fields):
        - First Name, Last Name
        - Email, LinkedIn URL
        - Title, Seniority, Department
        - Company, Company Domain, Company LinkedIn
        - Location, City, State, Country
        - Phone

        Args:
            csv_content: CSV file content as string

        Returns:
            Dict containing parsed people data and statistics
        """
        try:
            csv_file = io.StringIO(csv_content)
            reader = csv.DictReader(csv_file)

            people = []
            errors = []
            row_num = 0

            for row in reader:
                row_num += 1
                try:
                    person = self._map_person_row(row)
                    if person.get("email") or person.get("linkedin_url"):
                        people.append(person)
                    else:
                        errors.append({
                            "row": row_num,
                            "error": "Missing both email and LinkedIn URL"
                        })
                except Exception as e:
                    errors.append({
                        "row": row_num,
                        "error": str(e)
                    })

            return {
                "success": True,
                "data_type": "people",
                "people": people,
                "count": len(people),
                "total_rows": row_num,
                "errors": errors,
                "error_count": len(errors)
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to parse CSV: {str(e)}",
                "data_type": "people"
            }

    def parse_csv_companies(self, csv_content: str) -> Dict[str, Any]:
        """
        Parse CSV file containing company data from Clay.

        Expected CSV columns (flexible):
        - Company Name, Domain, Website
        - Industry, Sub-Industry
        - Employee Count, Employee Range
        - Revenue, Revenue Range
        - Founded Year, Company Type
        - Location, City, State, Country
        - Technologies, Funding Stage

        Args:
            csv_content: CSV file content as string

        Returns:
            Dict containing parsed company data and statistics
        """
        try:
            csv_file = io.StringIO(csv_content)
            reader = csv.DictReader(csv_file)

            companies = []
            errors = []
            row_num = 0

            for row in reader:
                row_num += 1
                try:
                    company = self._map_company_row(row)
                    if company.get("domain") or company.get("name"):
                        companies.append(company)
                    else:
                        errors.append({
                            "row": row_num,
                            "error": "Missing both company name and domain"
                        })
                except Exception as e:
                    errors.append({
                        "row": row_num,
                        "error": str(e)
                    })

            return {
                "success": True,
                "data_type": "companies",
                "companies": companies,
                "count": len(companies),
                "total_rows": row_num,
                "errors": errors,
                "error_count": len(errors)
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to parse CSV: {str(e)}",
                "data_type": "companies"
            }

    def _map_person_row(self, row: Dict[str, str]) -> Dict[str, Any]:
        """
        Map CSV row to person data structure.
        Handles various column name formats from Clay exports.
        """
        # Helper to get value from row with multiple possible column names
        def get_field(*possible_names):
            for name in possible_names:
                if name in row and row[name]:
                    return row[name].strip()
            return None

        person = {
            "first_name": get_field("First Name", "first_name", "firstName", "First"),
            "last_name": get_field("Last Name", "last_name", "lastName", "Last"),
            "email": get_field("Email", "email", "Email Address"),
            "linkedin_url": get_field("LinkedIn URL", "linkedin_url", "LinkedIn", "Person LinkedIn URL"),
            "title": get_field("Title", "title", "Job Title", "Current Title"),
            "seniority": get_field("Seniority", "seniority", "Seniority Level"),
            "department": get_field("Department", "department", "Function"),
            "company_name": get_field("Company", "company_name", "Company Name", "Current Company"),
            "company_domain": get_field("Company Domain", "company_domain", "Domain", "Website"),
            "company_linkedin": get_field("Company LinkedIn", "company_linkedin_url", "Company LinkedIn URL"),
            "location": get_field("Location", "location", "Person Location"),
            "city": get_field("City", "city", "Person City"),
            "state": get_field("State", "state", "Person State"),
            "country": get_field("Country", "country", "Person Country"),
            "phone": get_field("Phone", "phone", "Phone Number", "Mobile Phone"),
            "headline": get_field("Headline", "headline", "LinkedIn Headline"),
            "summary": get_field("Summary", "summary", "About"),
            "years_experience": get_field("Years of Experience", "years_experience", "Total Experience")
        }

        # Build full name
        if person["first_name"] and person["last_name"]:
            person["full_name"] = f"{person['first_name']} {person['last_name']}"
        elif person["first_name"]:
            person["full_name"] = person["first_name"]
        elif person["last_name"]:
            person["full_name"] = person["last_name"]

        return person

    def _map_company_row(self, row: Dict[str, str]) -> Dict[str, Any]:
        """
        Map CSV row to company data structure.
        Handles various column name formats from Clay exports.
        """
        def get_field(*possible_names):
            for name in possible_names:
                if name in row and row[name]:
                    return row[name].strip()
            return None

        def get_int_field(*possible_names):
            value = get_field(*possible_names)
            if value:
                try:
                    # Remove commas and convert to int
                    return int(value.replace(',', ''))
                except:
                    pass
            return None

        def get_list_field(*possible_names, delimiter=','):
            value = get_field(*possible_names)
            if value:
                return [item.strip() for item in value.split(delimiter) if item.strip()]
            return []

        company = {
            "name": get_field("Company Name", "name", "Company", "Name"),
            "domain": get_field("Domain", "domain", "Company Domain", "Website"),
            "linkedin_url": get_field("LinkedIn URL", "linkedin_url", "Company LinkedIn URL", "LinkedIn"),
            "website": get_field("Website", "website", "Company Website"),
            "industry": get_field("Industry", "industry", "Primary Industry"),
            "sub_industry": get_field("Sub-Industry", "sub_industry", "Secondary Industry"),
            "employee_count": get_int_field("Employee Count", "employee_count", "# Employees", "Size"),
            "employee_range": get_field("Employee Range", "employee_range", "Company Size", "Size Range"),
            "revenue": get_int_field("Revenue", "revenue", "Annual Revenue", "Estimated Revenue"),
            "revenue_range": get_field("Revenue Range", "revenue_range", "Estimated Revenue Range"),
            "founded_year": get_int_field("Founded Year", "founded_year", "Year Founded", "Founded"),
            "company_type": get_field("Company Type", "company_type", "Type", "Organization Type"),
            "location": get_field("Location", "location", "HQ Location", "Headquarters"),
            "city": get_field("City", "city", "HQ City", "Headquarters City"),
            "state": get_field("State", "state", "HQ State", "Headquarters State"),
            "country": get_field("Country", "country", "HQ Country", "Headquarters Country"),
            "technologies": get_list_field("Technologies", "technologies", "Tech Stack", "Technology"),
            "funding_stage": get_field("Funding Stage", "funding_stage", "Latest Funding Stage"),
            "total_funding": get_int_field("Total Funding", "total_funding", "Funding Amount"),
            "description": get_field("Description", "description", "Company Description", "About"),
            "keywords": get_list_field("Keywords", "keywords", "Tags")
        }

        return company

    def get_csv_template(self, data_type: str = "person") -> str:
        """
        Get CSV template for uploading data.

        Args:
            data_type: Either "person" or "company"

        Returns:
            CSV template string
        """
        if data_type == "person":
            headers = [
                "First Name", "Last Name", "Email", "LinkedIn URL",
                "Title", "Seniority", "Department",
                "Company", "Company Domain", "Company LinkedIn",
                "Location", "City", "State", "Country",
                "Phone", "Headline"
            ]
        else:  # company
            headers = [
                "Company Name", "Domain", "LinkedIn URL", "Website",
                "Industry", "Sub-Industry",
                "Employee Count", "Employee Range",
                "Revenue", "Revenue Range",
                "Founded Year", "Company Type",
                "Location", "City", "State", "Country",
                "Technologies", "Funding Stage", "Description"
            ]

        return ",".join(headers) + "\n"

    def get_search_instructions(self) -> Dict[str, Any]:
        """
        Get instructions for creating searches in Clay dashboard and exporting to CSV.

        Returns step-by-step guide for manual search creation.
        """
        return {
            "platform": "Clay Starter Plan",
            "instructions": {
                "search_people": [
                    "1. Go to Clay dashboard (clay.com)",
                    "2. Click 'Create Table' or open existing table",
                    "3. Click 'Add Data' → 'Find People'",
                    "4. Configure filters:",
                    "   - Industries (Software development, Financial Services, etc.)",
                    "   - Job titles (VP, Director, Head of, etc.)",
                    "   - Seniority levels (VP, Director, C-Level, etc.)",
                    "   - Departments (Sales, Marketing, Engineering, etc.)",
                    "   - Company size (employee count ranges)",
                    "   - Location (Countries, States, Cities)",
                    "5. Set limit (max 5,000 for Starter plan)",
                    "6. Click 'Find People'",
                    "7. Wait for results to populate",
                    "8. Add enrichment columns if needed (email, phone, etc.)",
                    "9. Click 'Export' → 'Export to CSV'",
                    "10. Upload CSV to API: POST /api/clay/upload-csv"
                ],
                "search_companies": [
                    "1. Go to Clay dashboard (clay.com)",
                    "2. Click 'Create Table' or open existing table",
                    "3. Click 'Add Data' → 'Find Companies'",
                    "4. Configure filters:",
                    "   - Industries",
                    "   - Company size (employee count)",
                    "   - Revenue ranges",
                    "   - Location (Countries, States, Cities)",
                    "   - Technologies used",
                    "   - Funding stage",
                    "5. Set limit (max 5,000 for Starter plan)",
                    "6. Click 'Find Companies'",
                    "7. Wait for results to populate",
                    "8. Add enrichment columns if needed",
                    "9. Click 'Export' → 'Export to CSV'",
                    "10. Upload CSV to API: POST /api/clay/upload-csv"
                ],
                "csv_export": [
                    "1. In Clay table, click the 'Export' button (top right)",
                    "2. Select 'Export to CSV'",
                    "3. Choose which columns to include",
                    "4. Click 'Download CSV'",
                    "5. Save file to your computer",
                    "6. Upload to API using /api/clay/upload-csv endpoint"
                ]
            },
            "limits": {
                "max_results_per_search": 5000,
                "tables": "unlimited",
                "csv_export": "enabled",
                "api_keys": "bring your own (for enrichments)"
            },
            "api_endpoints": {
                "upload_csv": "POST /api/clay/upload-csv",
                "get_instructions": "GET /api/clay-starter/instructions",
                "get_template": "GET /api/clay-starter/template/{type}"
            },
            "notes": [
                "Starter plan requires manual search creation in Clay UI",
                "No API available to programmatically trigger searches",
                "Export results to CSV after search completes",
                "Upload CSV to backend API for processing",
                "Each search limited to 5,000 results",
                "Can create unlimited tables and run unlimited searches"
            ]
        }
