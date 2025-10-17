from pydantic import BaseModel, EmailStr, Field, model_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from models import LeadStatus, AssignmentStatus, SubscriptionPlan


# User & Auth Schemas
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: Optional[str] = None
    is_active: bool
    is_admin: bool
    subscription_plan: SubscriptionPlan
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class CredentialCreate(BaseModel):
    service_name: str
    credential_type: str
    value: str
    metadata: Optional[Dict[str, Any]] = None


class CredentialUpdate(BaseModel):
    value: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class CredentialResponse(BaseModel):
    id: int
    service_name: str
    credential_type: str
    metadata: Optional[Dict[str, Any]] = None
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    @model_validator(mode='before')
    @classmethod
    def handle_credential_metadata(cls, data: Any) -> Any:
        # Handle SQLAlchemy model
        if hasattr(data, 'credential_metadata'):
            if isinstance(data, dict):
                data['metadata'] = data.get('credential_metadata')
            else:
                # It's a SQLAlchemy model
                metadata_val = getattr(data, 'credential_metadata', None)
                # Convert to dict for Pydantic
                return {
                    'id': data.id,
                    'service_name': data.service_name,
                    'credential_type': data.credential_type,
                    'metadata': metadata_val,
                    'is_active': data.is_active,
                    'created_at': data.created_at,
                    'updated_at': data.updated_at
                }
        return data

    class Config:
        from_attributes = True


# SDR Schemas
class SDRBase(BaseModel):
    name: str
    email: EmailStr
    timezone: str = "UTC"
    capacity: int = 50
    specialization: Optional[str] = None


class SDRCreate(SDRBase):
    pass


class SDRResponse(SDRBase):
    id: int
    performance_score: float
    active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# Lead Schemas
class LeadBase(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    title: Optional[str] = None
    company_name: Optional[str] = None
    company_domain: Optional[str] = None
    company_size: Optional[str] = None
    industry: Optional[str] = None


class LeadCreate(LeadBase):
    source: str = "manual"


class LeadEnrich(BaseModel):
    linkedin_url: Optional[str] = None
    company_linkedin: Optional[str] = None
    location: Optional[str] = None
    technologies: Optional[List[str]] = None
    funding_stage: Optional[str] = None
    annual_revenue: Optional[str] = None
    research_blurb: Optional[str] = None
    outreach_snippet: Optional[str] = None
    fit_score: Optional[float] = None


class LeadResponse(LeadBase):
    id: int
    status: LeadStatus
    linkedin_url: Optional[str] = None
    company_linkedin: Optional[str] = None
    location: Optional[str] = None
    technologies: Optional[List[str]] = None
    funding_stage: Optional[str] = None
    annual_revenue: Optional[str] = None
    research_blurb: Optional[str] = None
    outreach_snippet: Optional[str] = None
    fit_score: Optional[float] = None
    qualification_summary: Optional[str] = None
    qualification_confidence: Optional[float] = None
    last_qualified_at: Optional[datetime] = None
    raw_data: Optional[Dict[str, Any]] = None
    source: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Assignment Schemas
class AssignmentCreate(BaseModel):
    lead_id: int
    sdr_id: int


class AssignmentResponse(BaseModel):
    id: int
    lead_id: int
    sdr_id: int
    status: AssignmentStatus
    assignment_reason: Optional[str] = None
    confidence_score: Optional[float] = None
    assigned_at: datetime
    sdr: Optional[SDRResponse] = None
    lead: Optional[LeadResponse] = None

    class Config:
        from_attributes = True


# Chat Schemas
class ChatMessageCreate(BaseModel):
    session_id: str
    role: str
    content: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_results: Optional[List[Dict[str, Any]]] = None


class ChatMessageResponse(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_results: Optional[List[Dict[str, Any]]] = None
    created_at: datetime

    class Config:
        from_attributes = True


# Workflow Schemas
class WorkflowRunResponse(BaseModel):
    id: int
    workflow_type: str
    status: str
    leads_processed: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


# Clay Integration Schemas
class ClayEnrichRequest(BaseModel):
    company_domain: Optional[str] = None
    company_name: Optional[str] = None
    person_name: Optional[str] = None
    email: Optional[str] = None


class ClaySearchPeopleRequest(BaseModel):
    # Company filters
    industries: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    employee_count_ranges: Optional[List[str]] = None
    company_keywords: Optional[List[str]] = None

    # Job title filters
    job_titles: Optional[List[str]] = None
    job_title_keywords: Optional[List[str]] = None
    seniority_levels: Optional[List[str]] = None
    departments: Optional[List[str]] = None
    exact_title_match: bool = False

    # Experience filters
    min_years_experience: Optional[int] = None
    max_years_experience: Optional[int] = None
    min_years_in_position: Optional[int] = None
    max_years_in_position: Optional[int] = None
    experience_keywords: Optional[List[str]] = None

    # Location filters
    countries: Optional[List[str]] = None
    regions: Optional[List[str]] = None
    states: Optional[List[str]] = None
    cities: Optional[List[str]] = None
    metro_areas: Optional[List[str]] = None

    # Profile filters
    person_names: Optional[List[str]] = None
    profile_keywords: Optional[List[str]] = None
    skills: Optional[List[str]] = None
    headline_keywords: Optional[List[str]] = None
    summary_keywords: Optional[List[str]] = None
    min_connections: Optional[int] = None
    max_connections: Optional[int] = None
    certifications: Optional[List[str]] = None
    languages: Optional[List[str]] = None
    schools: Optional[List[str]] = None

    # Companies filters
    current_companies: Optional[List[str]] = None
    past_companies: Optional[List[str]] = None
    exclude_people: Optional[List[str]] = None

    # Search options
    include_past_experiences: bool = False
    limit: int = Field(default=1000, le=1000)
    max_per_company: int = 10


class ClaySearchPeopleResponse(BaseModel):
    people: List[Dict[str, Any]]
    count: int
    search_id: Optional[str] = None
    credits_used: int = 0
    error: Optional[str] = None


class ClayCampaignRequest(BaseModel):
    campaign_name: str
    search_criteria: Optional[Dict[str, Any]] = None
    people_list: Optional[List[Dict[str, Any]]] = None
    campaign_type: str = "outbound"
    auto_enrich: bool = True
    enrich_options: Optional[Dict[str, Any]] = None


class ClayCampaignResponse(BaseModel):
    success: bool
    campaign_id: Optional[str] = None
    campaign_name: Optional[str] = None
    table_url: Optional[str] = None
    webhook_url: Optional[str] = None
    people_count: int = 0
    status: Optional[str] = None
    enrichment_status: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None


class ClayWebhookRequest(BaseModel):
    data: Dict[str, Any]
    webhook_url: Optional[str] = None


class ClaySearchCompaniesRequest(BaseModel):
    # Company attributes
    industries: Optional[List[str]] = None
    company_size_ranges: Optional[List[str]] = None
    revenue_ranges: Optional[List[str]] = None
    employee_count_min: Optional[int] = None
    employee_count_max: Optional[int] = None
    company_types: Optional[List[str]] = None
    company_keywords: Optional[List[str]] = None
    company_name_keywords: Optional[List[str]] = None
    founded_year_min: Optional[int] = None
    founded_year_max: Optional[int] = None

    # Location filters
    countries: Optional[List[str]] = None
    regions: Optional[List[str]] = None
    states: Optional[List[str]] = None
    cities: Optional[List[str]] = None

    # Exclusions
    exclude_companies: Optional[List[str]] = None

    # Lookalike companies
    lookalike_company_urls: Optional[List[str]] = None

    # Products & services
    products_services: Optional[List[str]] = None

    # AI filters
    ai_industry_tags: Optional[List[str]] = None
    ai_category_tags: Optional[List[str]] = None
    ai_business_model: Optional[List[str]] = None

    # Search options
    limit: int = Field(default=1000, le=1000)


class ClaySearchCompaniesResponse(BaseModel):
    companies: List[Dict[str, Any]]
    count: int
    search_id: Optional[str] = None
    credits_used: int = 0
    error: Optional[str] = None


# Campaign Schemas
class CampaignCreate(BaseModel):
    name: str
    product_name: Optional[str] = None
    product_description: Optional[str] = None
    target_market: Optional[str] = None
    campaign_description: Optional[str] = None
    campaign_metadata: Optional[Dict[str, Any]] = None


class CampaignResponse(BaseModel):
    id: int
    name: str
    product_name: Optional[str] = None
    product_description: Optional[str] = None
    target_market: Optional[str] = None
    campaign_description: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    campaign_metadata: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class LeadContentGeneration(BaseModel):
    subject: str
    body: str
    lead_id: int
    campaign_id: Optional[int] = None


# Dashboard Schemas
class DashboardStats(BaseModel):
    total_leads: int
    new_leads: int
    enriched_leads: int
    assigned_leads: int
    total_sdrs: int
    active_sdrs: int
    avg_fit_score: float
