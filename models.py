from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, Text, JSON, Boolean, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base
import enum


class SubscriptionPlan(str, enum.Enum):
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    subscription_plan = Column(Enum(SubscriptionPlan), default=SubscriptionPlan.STARTER)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_login = Column(DateTime(timezone=True))

    # Relationships
    credentials = relationship("UserCredential", back_populates="user")


class UserCredential(Base):
    __tablename__ = "user_credentials"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    service_name = Column(String, nullable=False)  # clay, salesforce, anthropic
    credential_type = Column(String)  # api_key, oauth, password
    encrypted_value = Column(Text, nullable=False)
    credential_metadata = Column(JSON)  # Store additional info like username, etc.
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="credentials")


class LeadStatus(str, enum.Enum):
    NEW = "new"
    ENRICHED = "enriched"
    ASSIGNED = "assigned"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    DISQUALIFIED = "disqualified"


class AssignmentStatus(str, enum.Enum):
    PENDING = "pending"
    ACTIVE = "active"
    COMPLETED = "completed"


class SDR(Base):
    __tablename__ = "sdrs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    timezone = Column(String, default="UTC")
    capacity = Column(Integer, default=50)  # Max leads per SDR
    specialization = Column(String)  # Industry or segment specialization
    performance_score = Column(Float, default=0.0)  # ML feature for assignment
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    assignments = relationship("AccountAssignment", back_populates="sdr")


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)

    # Basic Info
    first_name = Column(String)
    last_name = Column(String)
    email = Column(String, index=True)
    phone = Column(String)
    title = Column(String)

    # Company Info
    company_name = Column(String, index=True)
    company_domain = Column(String)
    company_size = Column(String)
    industry = Column(String)

    # Enrichment Data from Clay
    linkedin_url = Column(String)
    company_linkedin = Column(String)
    location = Column(String)
    technologies = Column(JSON)  # Array of technologies used
    funding_stage = Column(String)
    annual_revenue = Column(String)

    # AI-generated insights
    research_blurb = Column(Text)  # AI-generated personalized research
    outreach_snippet = Column(Text)  # AI-generated outreach message
    fit_score = Column(Float)  # ML-calculated fit score (0-100)

    # Qualification results (from Claude)
    qualification_summary = Column(Text)  # AI summary of lead qualification
    qualification_confidence = Column(Float)  # Confidence score (0-100)
    last_qualified_at = Column(DateTime(timezone=True))

    # Raw data from CSV import (stores all columns)
    raw_data = Column(JSON)  # Store all CSV columns as JSON

    # Campaign association
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=True, index=True)

    # Metadata
    status = Column(Enum(LeadStatus), default=LeadStatus.NEW)
    source = Column(String)  # clay, salesforce, manual, etc.
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_enriched_at = Column(DateTime(timezone=True))

    # Relationships
    assignment = relationship("AccountAssignment", back_populates="lead", uselist=False)
    campaign = relationship("Campaign", foreign_keys=[campaign_id])


class AccountAssignment(Base):
    __tablename__ = "account_assignments"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), unique=True)
    sdr_id = Column(Integer, ForeignKey("sdrs.id"))

    status = Column(Enum(AssignmentStatus), default=AssignmentStatus.PENDING)
    assignment_reason = Column(Text)  # ML explanation for assignment
    confidence_score = Column(Float)  # ML confidence in assignment

    assigned_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))

    # Relationships
    lead = relationship("Lead", back_populates="assignment")
    sdr = relationship("SDR", back_populates="assignments")


class APIKey(Base):
    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True, index=True)
    service_name = Column(String, nullable=False)  # clay, salesforce, anthropic
    key_name = Column(String)  # Description/nickname
    encrypted_key = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_used_at = Column(DateTime(timezone=True))


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, index=True)  # Group messages by conversation
    role = Column(String, nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    tool_calls = Column(JSON)  # Store tool calls made by Claude
    tool_results = Column(JSON)  # Store tool results
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    product_name = Column(String)
    product_description = Column(Text)
    target_market = Column(String)  # e.g., "Intercom's mid market"
    campaign_description = Column(Text)

    # Campaign metadata
    status = Column(String, default="active")  # active, paused, completed
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Additional campaign settings
    campaign_metadata = Column(JSON)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(Integer, primary_key=True, index=True)
    workflow_type = Column(String)  # enrichment, assignment, outreach
    status = Column(String)  # running, completed, failed
    leads_processed = Column(Integer, default=0)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))
    error_message = Column(Text)
    workflow_metadata = Column(JSON)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=True)
