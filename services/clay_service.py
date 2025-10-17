import httpx
from typing import Optional, Dict, List, Any
from config import get_settings
import json

settings = get_settings()


class ClayService:
    """
    Service to interact with Clay for lead enrichment, campaign creation, and people search.

    Note: Clay doesn't have a traditional public API. This service uses:
    - Webhooks for sending data to Clay tables
    - HTTP API integrations for receiving processed data
    - Simulated endpoints based on Clay's UI functionality
    """

    def __init__(self, webhook_url: Optional[str] = None):
        self.api_key = settings.clay_api_key
        self.base_url = "https://api.clay.com/v1"
        self.webhook_url = webhook_url  # Custom webhook URL for your Clay table
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    async def enrich_person(
        self,
        email: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        company_domain: Optional[str] = None,
        full_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Enrich a person's data using Clay's person enrichment.
        Returns enriched data including email, phone, social profiles, etc.
        """
        async with httpx.AsyncClient() as client:
            payload = {}
            if email:
                payload["email"] = email
            if linkedin_url:
                payload["linkedin_url"] = linkedin_url
            if full_name:
                payload["full_name"] = full_name
            if company_domain:
                payload["company_domain"] = company_domain

            # Clay API endpoint for person enrichment
            response = await client.post(
                f"{self.base_url}/enrichment/person",
                headers=self.headers,
                json=payload,
                timeout=30.0
            )

            if response.status_code == 200:
                data = response.json()
                return {
                    "email": data.get("email"),
                    "phone": data.get("phone"),
                    "linkedin_url": data.get("linkedin_url"),
                    "title": data.get("title"),
                    "location": data.get("location"),
                    "company_name": data.get("company_name"),
                }
            else:
                return {"error": f"Clay API error: {response.status_code}"}

    async def enrich_company(self, domain: str) -> Dict[str, Any]:
        """
        Enrich company data using Clay's company enrichment.
        Returns company info, technologies, funding, revenue, etc.
        """
        async with httpx.AsyncClient() as client:
            payload = {"domain": domain}

            response = await client.post(
                f"{self.base_url}/enrichment/company",
                headers=self.headers,
                json=payload,
                timeout=30.0
            )

            if response.status_code == 200:
                data = response.json()
                return {
                    "company_name": data.get("name"),
                    "company_domain": domain,
                    "company_size": data.get("employee_count"),
                    "industry": data.get("industry"),
                    "technologies": data.get("technologies", []),
                    "funding_stage": data.get("funding_stage"),
                    "annual_revenue": data.get("estimated_revenue"),
                    "company_linkedin": data.get("linkedin_url"),
                    "location": data.get("headquarters_location"),
                }
            else:
                return {"error": f"Clay API error: {response.status_code}"}

    async def find_contacts_at_company(
        self,
        company_domain: str,
        titles: Optional[List[str]] = None,
        departments: Optional[List[str]] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Find contacts at a specific company matching criteria.
        This is the core of automated prospecting - finding the right people.
        """
        async with httpx.AsyncClient() as client:
            payload = {
                "company_domain": company_domain,
                "limit": limit
            }

            if titles:
                payload["titles"] = titles
            if departments:
                payload["departments"] = departments

            response = await client.post(
                f"{self.base_url}/search/people",
                headers=self.headers,
                json=payload,
                timeout=60.0
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("contacts", [])
            else:
                return []

    async def waterfall_enrichment(
        self,
        email: Optional[str] = None,
        company_domain: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Use Clay's waterfall enrichment to try multiple data providers
        sequentially until valid data is found. This maximizes coverage.
        """
        async with httpx.AsyncClient() as client:
            payload = {}
            if email:
                payload["email"] = email
            if company_domain:
                payload["company_domain"] = company_domain

            response = await client.post(
                f"{self.base_url}/enrichment/waterfall",
                headers=self.headers,
                json=payload,
                timeout=60.0
            )

            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"Waterfall enrichment failed: {response.status_code}"}

    async def bulk_enrich(self, leads: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Bulk enrich multiple leads at once for efficiency.
        """
        enriched_leads = []

        for lead in leads:
            # Enrich person
            person_data = await self.enrich_person(
                email=lead.get("email"),
                company_domain=lead.get("company_domain"),
                full_name=f"{lead.get('first_name', '')} {lead.get('last_name', '')}"
            )

            # Enrich company if we have domain
            company_data = {}
            if lead.get("company_domain"):
                company_data = await self.enrich_company(lead["company_domain"])

            # Merge all data
            enriched_lead = {**lead, **person_data, **company_data}
            enriched_leads.append(enriched_lead)

        return enriched_leads

    async def search_people(
        self,
        # Company filters
        industries: Optional[List[str]] = None,
        keywords: Optional[List[str]] = None,
        employee_count_ranges: Optional[List[str]] = None,
        company_keywords: Optional[List[str]] = None,

        # Job title filters
        job_titles: Optional[List[str]] = None,
        job_title_keywords: Optional[List[str]] = None,
        seniority_levels: Optional[List[str]] = None,
        departments: Optional[List[str]] = None,
        exact_title_match: bool = False,

        # Experience filters
        min_years_experience: Optional[int] = None,
        max_years_experience: Optional[int] = None,
        min_years_in_position: Optional[int] = None,
        max_years_in_position: Optional[int] = None,
        experience_keywords: Optional[List[str]] = None,

        # Location filters
        countries: Optional[List[str]] = None,
        regions: Optional[List[str]] = None,
        states: Optional[List[str]] = None,
        cities: Optional[List[str]] = None,
        metro_areas: Optional[List[str]] = None,

        # Profile filters
        person_names: Optional[List[str]] = None,
        profile_keywords: Optional[List[str]] = None,
        skills: Optional[List[str]] = None,
        headline_keywords: Optional[List[str]] = None,
        summary_keywords: Optional[List[str]] = None,
        min_connections: Optional[int] = None,
        max_connections: Optional[int] = None,
        certifications: Optional[List[str]] = None,
        languages: Optional[List[str]] = None,
        schools: Optional[List[str]] = None,

        # Companies filters
        current_companies: Optional[List[str]] = None,
        past_companies: Optional[List[str]] = None,
        exclude_people: Optional[List[str]] = None,

        # Search options
        include_past_experiences: bool = False,
        limit: int = 1000,
        max_per_company: int = 10,
        webhook_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search for people matching detailed criteria by sending to Clay webhook.

        Note: Clay uses webhooks for input. You need to:
        1. Create a table in Clay with a "Find People" enrichment
        2. Get the webhook URL for that table
        3. Send search criteria to the webhook
        4. Clay processes and returns results via HTTP API integration

        Args:
            webhook_url: Clay table webhook URL (or use instance default)
            ... (all filter parameters)

        Returns:
            Dict containing webhook submission status and search criteria
        """

        # Build search criteria payload
        search_payload = {
            "action": "search_people",
            "filters": {},
            "options": {
                "limit": min(limit, 1000),
                "max_per_company": max_per_company,
                "include_past_experiences": include_past_experiences
            }
        }

        # Company filters
        if industries or keywords or employee_count_ranges or company_keywords:
            search_payload["filters"]["company"] = {}
            if industries:
                search_payload["filters"]["company"]["industries"] = industries
            if keywords:
                search_payload["filters"]["company"]["keywords"] = keywords
            if employee_count_ranges:
                search_payload["filters"]["company"]["employee_count_ranges"] = employee_count_ranges
            if company_keywords:
                search_payload["filters"]["company"]["company_keywords"] = company_keywords

        # Job title filters
        if any([job_titles, job_title_keywords, seniority_levels, departments]):
            search_payload["filters"]["job_title"] = {}
            if job_titles:
                search_payload["filters"]["job_title"]["titles"] = job_titles
            if job_title_keywords:
                search_payload["filters"]["job_title"]["keywords"] = job_title_keywords
            if seniority_levels:
                search_payload["filters"]["job_title"]["seniority"] = seniority_levels
            if departments:
                search_payload["filters"]["job_title"]["departments"] = departments
            if exact_title_match:
                search_payload["filters"]["job_title"]["exact_match"] = True

        # Experience filters
        if any([min_years_experience, max_years_experience, min_years_in_position, max_years_in_position, experience_keywords]):
            search_payload["filters"]["experience"] = {}
            if min_years_experience is not None:
                search_payload["filters"]["experience"]["min_years_total"] = min_years_experience
            if max_years_experience is not None:
                search_payload["filters"]["experience"]["max_years_total"] = max_years_experience
            if min_years_in_position is not None:
                search_payload["filters"]["experience"]["min_years_position"] = min_years_in_position
            if max_years_in_position is not None:
                search_payload["filters"]["experience"]["max_years_position"] = max_years_in_position
            if experience_keywords:
                search_payload["filters"]["experience"]["keywords"] = experience_keywords

        # Location filters
        if any([countries, regions, states, cities, metro_areas]):
            search_payload["filters"]["location"] = {}
            if countries:
                search_payload["filters"]["location"]["countries"] = countries
            if regions:
                search_payload["filters"]["location"]["regions"] = regions
            if states:
                search_payload["filters"]["location"]["states"] = states
            if cities:
                search_payload["filters"]["location"]["cities"] = cities
            if metro_areas:
                search_payload["filters"]["location"]["metro_areas"] = metro_areas

        # Profile filters
        if any([person_names, profile_keywords, skills, headline_keywords, summary_keywords,
                min_connections, max_connections, certifications, languages, schools]):
            search_payload["filters"]["profile"] = {}
            if person_names:
                search_payload["filters"]["profile"]["names"] = person_names
            if profile_keywords:
                search_payload["filters"]["profile"]["keywords"] = profile_keywords
            if skills:
                search_payload["filters"]["profile"]["skills"] = skills
            if headline_keywords:
                search_payload["filters"]["profile"]["headline_keywords"] = headline_keywords
            if summary_keywords:
                search_payload["filters"]["profile"]["summary_keywords"] = summary_keywords
            if min_connections is not None:
                search_payload["filters"]["profile"]["min_connections"] = min_connections
            if max_connections is not None:
                search_payload["filters"]["profile"]["max_connections"] = max_connections
            if certifications:
                search_payload["filters"]["profile"]["certifications"] = certifications
            if languages:
                search_payload["filters"]["profile"]["languages"] = languages
            if schools:
                search_payload["filters"]["profile"]["schools"] = schools

        # Companies filters
        if current_companies or past_companies or exclude_people:
            search_payload["filters"]["companies"] = {}
            if current_companies:
                search_payload["filters"]["companies"]["current"] = current_companies
            if past_companies:
                search_payload["filters"]["companies"]["past"] = past_companies
            if exclude_people:
                search_payload["filters"]["companies"]["exclude"] = exclude_people

        # Send to Clay webhook
        result = await self.send_to_webhook(search_payload, webhook_url)

        if result.get("success"):
            return {
                "success": True,
                "status": "submitted",
                "message": "Search criteria sent to Clay webhook. Results will be available in your Clay table.",
                "search_criteria": search_payload,
                "webhook_response": result
            }
        else:
            return {
                "success": False,
                "error": result.get("error"),
                "search_criteria": search_payload
            }

    async def create_campaign(
        self,
        campaign_name: str,
        search_criteria: Optional[Dict[str, Any]] = None,
        people_list: Optional[List[Dict[str, Any]]] = None,
        campaign_type: str = "outbound",
        auto_enrich: bool = True,
        enrich_options: Optional[Dict[str, Any]] = None,
        webhook_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a new campaign in Clay by sending to webhook.

        Note: Clay uses webhooks for input. You need to:
        1. Create a table in Clay for campaigns
        2. Get the webhook URL for that table
        3. Send campaign data to the webhook
        4. Clay processes and sets up the campaign table

        Args:
            campaign_name: Name of the campaign
            search_criteria: People search criteria (uses search_people format)
            people_list: Pre-defined list of people to add to campaign
            campaign_type: Type of campaign (outbound, inbound, etc.)
            auto_enrich: Whether to automatically enrich people in the campaign
            enrich_options: Options for enrichment (waterfall settings, data points, etc.)
            webhook_url: Clay table webhook URL (or use instance default)

        Returns:
            Dict containing webhook submission status and campaign details
        """

        campaign_payload = {
            "action": "create_campaign",
            "name": campaign_name,
            "type": campaign_type,
            "auto_enrich": auto_enrich,
            "created_via": "api"
        }

        # Add enrichment options
        if enrich_options:
            campaign_payload["enrichment"] = enrich_options
        else:
            campaign_payload["enrichment"] = {
                "waterfall_email": True,
                "company_data": True,
                "phone_number": False,
                "technologies": True,
                "funding": True,
                "news": False
            }

        # Include search criteria or people list
        if search_criteria:
            campaign_payload["search_criteria"] = search_criteria
        elif people_list:
            campaign_payload["people_list"] = people_list
            campaign_payload["people_count"] = len(people_list)

        # Send to Clay webhook
        result = await self.send_to_webhook(campaign_payload, webhook_url)

        if result.get("success"):
            return {
                "success": True,
                "status": "submitted",
                "message": "Campaign creation request sent to Clay webhook. Campaign will be set up in your Clay table.",
                "campaign_name": campaign_name,
                "campaign_details": campaign_payload,
                "webhook_response": result
            }
        else:
            return {
                "success": False,
                "error": result.get("error"),
                "campaign_details": campaign_payload
            }

    async def send_to_webhook(self, data: Dict[str, Any], webhook_url: Optional[str] = None) -> Dict[str, Any]:
        """
        Send data to a Clay table webhook.
        This is the primary way to programmatically add data to Clay.

        Args:
            data: Data to send to Clay table
            webhook_url: Specific webhook URL (or use instance default)

        Returns:
            Response from webhook
        """
        url = webhook_url or self.webhook_url

        if not url:
            return {"error": "No webhook URL configured"}

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    url,
                    json=data,
                    timeout=30.0
                )

                if response.status_code in [200, 201, 202]:
                    return {
                        "success": True,
                        "status": "sent",
                        "message": "Data sent to Clay table"
                    }
                else:
                    return {
                        "success": False,
                        "error": f"Webhook failed: {response.status_code}"
                    }

            except Exception as e:
                return {
                    "success": False,
                    "error": f"Webhook error: {str(e)}"
                }

    async def get_saved_search(self, search_id: str) -> Dict[str, Any]:
        """
        Retrieve results from a previously saved search.
        """
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    f"{self.base_url}/searches/{search_id}",
                    headers=self.headers,
                    timeout=60.0
                )

                if response.status_code == 200:
                    return response.json()
                else:
                    return {"error": f"Failed to retrieve search: {response.status_code}"}

            except Exception as e:
                return {"error": f"Error retrieving search: {str(e)}"}

    async def search_companies(
        self,
        # Company attributes
        industries: Optional[List[str]] = None,
        company_size_ranges: Optional[List[str]] = None,
        revenue_ranges: Optional[List[str]] = None,
        employee_count_min: Optional[int] = None,
        employee_count_max: Optional[int] = None,
        company_types: Optional[List[str]] = None,
        company_keywords: Optional[List[str]] = None,
        company_name_keywords: Optional[List[str]] = None,
        founded_year_min: Optional[int] = None,
        founded_year_max: Optional[int] = None,

        # Location filters
        countries: Optional[List[str]] = None,
        regions: Optional[List[str]] = None,
        states: Optional[List[str]] = None,
        cities: Optional[List[str]] = None,

        # Exclusions
        exclude_companies: Optional[List[str]] = None,

        # Lookalike companies
        lookalike_company_urls: Optional[List[str]] = None,

        # Products & services
        products_services: Optional[List[str]] = None,

        # AI filters
        ai_industry_tags: Optional[List[str]] = None,
        ai_category_tags: Optional[List[str]] = None,
        ai_business_model: Optional[List[str]] = None,

        # Search options
        limit: int = 1000,
        webhook_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search for companies matching detailed criteria by sending to Clay webhook.

        Note: Clay uses webhooks for input. You need to:
        1. Create a table in Clay with a "Find Companies" enrichment
        2. Get the webhook URL for that table
        3. Send search criteria to the webhook
        4. Clay processes and returns results via HTTP API integration

        Args:
            industries: List of industries (e.g. ['Software development', 'Financial Services'])
            company_size_ranges: List of employee ranges (e.g. ['11-50 employees', '51-200 employees'])
            revenue_ranges: List of revenue ranges (e.g. ['$1M - $5M', '$5M - $10M'])
            employee_count_min: Minimum employee count
            employee_count_max: Maximum employee count
            company_types: Type of company (e.g. ['Privately held', 'Public Company'])
            company_keywords: Keywords to search in company descriptions
            company_name_keywords: Keywords to search in company names
            founded_year_min: Minimum founding year
            founded_year_max: Maximum founding year
            countries: List of countries (e.g. ['United States', 'Canada'])
            regions: List of regions
            states: List of states (e.g. ['California', 'New York'])
            cities: List of cities (e.g. ['San Francisco', 'New York'])
            exclude_companies: List of company names or domains to exclude
            lookalike_company_urls: LinkedIn company URLs for lookalike search
            products_services: Products/services keywords
            ai_industry_tags: AI-generated industry tags
            ai_category_tags: AI-generated category tags
            ai_business_model: AI-generated business model tags (e.g. ['B2B', 'B2C'])
            limit: Maximum number of results (default 1000)
            webhook_url: Clay table webhook URL (or use instance default)

        Returns:
            Dict containing webhook submission status and search criteria
        """

        # Build search criteria payload
        search_payload = {
            "action": "search_companies",
            "filters": {},
            "options": {
                "limit": min(limit, 1000)  # Clay max is 1000
            }
        }

        # Company attribute filters
        company_attrs = {}
        if industries:
            company_attrs["industries"] = industries
        if company_size_ranges:
            company_attrs["size_ranges"] = company_size_ranges
        if revenue_ranges:
            company_attrs["revenue_ranges"] = revenue_ranges
        if employee_count_min is not None or employee_count_max is not None:
            company_attrs["employee_count"] = {}
            if employee_count_min is not None:
                company_attrs["employee_count"]["min"] = employee_count_min
            if employee_count_max is not None:
                company_attrs["employee_count"]["max"] = employee_count_max
        if company_types:
            company_attrs["types"] = company_types
        if company_keywords:
            company_attrs["keywords"] = company_keywords
        if company_name_keywords:
            company_attrs["name_keywords"] = company_name_keywords
        if founded_year_min is not None or founded_year_max is not None:
            company_attrs["founded_year"] = {}
            if founded_year_min is not None:
                company_attrs["founded_year"]["min"] = founded_year_min
            if founded_year_max is not None:
                company_attrs["founded_year"]["max"] = founded_year_max

        if company_attrs:
            search_payload["filters"]["company_attributes"] = company_attrs

        # Location filters
        if any([countries, regions, states, cities]):
            search_payload["filters"]["location"] = {}
            if countries:
                search_payload["filters"]["location"]["countries"] = countries
            if regions:
                search_payload["filters"]["location"]["regions"] = regions
            if states:
                search_payload["filters"]["location"]["states"] = states
            if cities:
                search_payload["filters"]["location"]["cities"] = cities

        # Exclusions
        if exclude_companies:
            search_payload["filters"]["exclude_companies"] = exclude_companies

        # Lookalike companies
        if lookalike_company_urls:
            search_payload["filters"]["lookalike"] = {
                "company_urls": lookalike_company_urls
            }

        # Products & services
        if products_services:
            search_payload["filters"]["products_services"] = products_services

        # AI filters
        ai_filters = {}
        if ai_industry_tags:
            ai_filters["industry_tags"] = ai_industry_tags
        if ai_category_tags:
            ai_filters["category_tags"] = ai_category_tags
        if ai_business_model:
            ai_filters["business_model"] = ai_business_model

        if ai_filters:
            search_payload["filters"]["ai_filters"] = ai_filters

        # Send to Clay webhook
        result = await self.send_to_webhook(search_payload, webhook_url)

        if result.get("success"):
            return {
                "success": True,
                "status": "submitted",
                "message": "Company search criteria sent to Clay webhook. Results will be available in your Clay table.",
                "search_criteria": search_payload,
                "webhook_response": result
            }
        else:
            return {
                "success": False,
                "error": result.get("error"),
                "search_criteria": search_payload
            }
