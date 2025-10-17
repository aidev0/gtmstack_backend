from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
import csv
import io

from database import engine, get_db, Base
from models import Lead, SDR, AccountAssignment, ChatMessage, WorkflowRun, LeadStatus, User, UserCredential, Campaign
import schemas
from auth import (
    get_password_hash,
    authenticate_user,
    create_access_token,
    get_current_user,
    encrypt_credential,
    decrypt_credential
)
# Optional services - install dependencies if needed
try:
    from services.clay_service import ClayService
    clay_service = ClayService()
except ImportError:
    clay_service = None

try:
    from services.clay_starter_service import ClayStarterService
    clay_starter_service = ClayStarterService()
except ImportError:
    clay_starter_service = None

try:
    from services.salesforce_service import SalesforceService
    salesforce_service = SalesforceService()
except ImportError:
    salesforce_service = None

try:
    from services.ml_assignment_service import MLAssignmentService
    ml_service = MLAssignmentService()
except ImportError:
    ml_service = None

try:
    from services.ai_service import AIService
except ImportError:
    AIService = None

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="GTMStack API", version="1.0.0")

# CORS middleware for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],  # Next.js ports
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============= SDR Endpoints =============

@app.post("/api/sdrs", response_model=schemas.SDRResponse)
def create_sdr(sdr: schemas.SDRCreate, db: Session = Depends(get_db)):
    """Create a new SDR"""
    db_sdr = SDR(**sdr.model_dump())
    db.add(db_sdr)
    db.commit()
    db.refresh(db_sdr)
    return db_sdr


@app.get("/api/sdrs", response_model=List[schemas.SDRResponse])
def list_sdrs(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """List all SDRs"""
    sdrs = db.query(SDR).offset(skip).limit(limit).all()
    return sdrs


@app.get("/api/sdrs/{sdr_id}", response_model=schemas.SDRResponse)
def get_sdr(sdr_id: int, db: Session = Depends(get_db)):
    """Get a specific SDR"""
    sdr = db.query(SDR).filter(SDR.id == sdr_id).first()
    if not sdr:
        raise HTTPException(status_code=404, detail="SDR not found")
    return sdr


# ============= Lead Endpoints =============

@app.post("/api/leads", response_model=schemas.LeadResponse)
def create_lead(lead: schemas.LeadCreate, db: Session = Depends(get_db)):
    """Create a new lead manually"""
    db_lead = Lead(**lead.model_dump())
    db.add(db_lead)
    db.commit()
    db.refresh(db_lead)
    return db_lead


@app.post("/api/leads/import-json")
def import_leads_from_json(data: dict, db: Session = Depends(get_db)):
    """
    Import leads from JSON data (parsed from CSV on frontend).
    Schema-agnostic - accepts ANY columns. Tries to find email from common column names.
    Stores everything in raw_data.
    """
    leads_data = data.get("leads", [])
    campaign_id = data.get("campaign_id")

    if not leads_data:
        raise HTTPException(status_code=400, detail="No leads provided")

    def find_email(lead_dict: dict) -> Optional[str]:
        """Find email field with flexible column name matching"""
        # Common email column names (case-insensitive)
        email_columns = [
            "email", "e-mail", "mail", "email address", "email_address",
            "work email", "work_email", "business email", "business_email",
            "contact email", "contact_email"
        ]

        for key, value in lead_dict.items():
            if key.lower().strip() in email_columns and value:
                return str(value).strip()
        return None

    created_leads = []
    skipped_leads = []
    errors = []

    for idx, lead_data in enumerate(leads_data):
        try:
            # Skip empty rows
            if not lead_data or all(not v for v in lead_data.values()):
                continue

            # Try to find email from data
            email = find_email(lead_data)

            # If no email found, use synthetic email
            if not email:
                email = f"lead_{idx+1}_{hash(str(lead_data))}@imported.local"

            # Check for duplicate email
            existing_lead = db.query(Lead).filter(Lead.email == email).first()
            if existing_lead:
                skipped_leads.append({
                    "row": idx + 1,
                    "email": email,
                    "reason": "Email already exists in database"
                })
                continue

            # Create new lead - store ALL data in raw_data
            new_lead = Lead(
                email=email,
                raw_data=lead_data,  # Store everything from CSV
                campaign_id=campaign_id,  # Link to campaign
                status=LeadStatus.NEW,
                source="csv_import"
            )

            db.add(new_lead)

            # For display: show first non-empty field as identifier
            first_field = next((f"{k}: {v}" for k, v in lead_data.items() if v), "Row " + str(idx + 1))

            created_leads.append({
                "row": idx + 1,
                "identifier": first_field,
                "email": email,
                "columns": len(lead_data)
            })

        except Exception as e:
            errors.append({
                "row": idx + 1,
                "error": str(e),
                "data": lead_data
            })

    # Commit all new leads
    if created_leads:
        db.commit()

    return {
        "success": True,
        "message": f"Successfully imported {len(created_leads)} leads with ALL columns preserved",
        "created_count": len(created_leads),
        "skipped_count": len(skipped_leads),
        "error_count": len(errors),
        "created_leads": created_leads[:10],
        "skipped_leads": skipped_leads[:10],
        "errors": errors[:10]
    }


@app.post("/api/leads/import-csv")
async def import_leads_from_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Import leads from CSV file upload.
    Supports flexible column naming for common lead fields.
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="File must be a CSV file")

    try:
        # Read CSV content
        contents = await file.read()
        csv_text = contents.decode('utf-8')
        csv_file = io.StringIO(csv_text)
        csv_reader = csv.DictReader(csv_file)

        # Field mappings - common variations of field names
        field_mappings = {
            "first_name": ["first_name", "firstname", "first", "given_name"],
            "last_name": ["last_name", "lastname", "last", "family_name", "surname"],
            "email": ["email", "email_address", "mail", "e-mail"],
            "phone": ["phone", "phone_number", "tel", "telephone", "mobile"],
            "title": ["title", "job_title", "position", "role"],
            "company_name": ["company_name", "company", "organization", "org", "company name"],
            "company_domain": ["company_domain", "domain", "website", "company_website", "company domain"],
            "company_size": ["company_size", "company size", "size", "employee_count", "employees"],
            "industry": ["industry", "sector", "vertical"],
            "linkedin_url": ["linkedin_url", "linkedin", "linkedin_profile", "linkedin url"],
            "location": ["location", "city", "region", "country"],
        }

        def get_field_value(row: dict, field_name: str) -> Optional[str]:
            """Get field value from CSV row using flexible field name matching"""
            possible_names = field_mappings.get(field_name, [field_name])
            for name in possible_names:
                for key, value in row.items():
                    if key.lower() == name.lower() and value:
                        return str(value).strip() if value else None
            return None

        created_leads = []
        skipped_leads = []
        errors = []

        for idx, row in enumerate(csv_reader, start=1):
            try:
                email = get_field_value(row, "email")

                # Skip if no email (required field)
                if not email:
                    skipped_leads.append({
                        "row": idx,
                        "reason": "No email address provided"
                    })
                    continue

                # Check if lead already exists
                existing = db.query(Lead).filter(Lead.email == email).first()
                if existing:
                    skipped_leads.append({
                        "row": idx,
                        "reason": "Email already exists in database",
                        "email": email
                    })
                    continue

                # Create new lead with flexible field mapping
                new_lead = Lead(
                    first_name=get_field_value(row, "first_name"),
                    last_name=get_field_value(row, "last_name"),
                    email=email,
                    phone=get_field_value(row, "phone"),
                    title=get_field_value(row, "title"),
                    company_name=get_field_value(row, "company_name"),
                    company_domain=get_field_value(row, "company_domain"),
                    company_size=get_field_value(row, "company_size"),
                    industry=get_field_value(row, "industry"),
                    linkedin_url=get_field_value(row, "linkedin_url"),
                    location=get_field_value(row, "location"),
                    status=LeadStatus.NEW,
                    source="csv_import"
                )

                db.add(new_lead)
                created_leads.append({
                    "email": email,
                    "name": f"{new_lead.first_name or ''} {new_lead.last_name or ''}".strip(),
                    "company": new_lead.company_name
                })

            except Exception as e:
                errors.append({
                    "row": idx,
                    "error": str(e)
                })

        # Commit all new leads
        if created_leads:
            db.commit()

        return {
            "success": True,
            "message": f"Successfully imported {len(created_leads)} leads from CSV",
            "created_count": len(created_leads),
            "skipped_count": len(skipped_leads),
            "error_count": len(errors),
            "created_leads": created_leads[:10],  # Show first 10
            "skipped_leads": skipped_leads[:10],  # Show first 10
            "errors": errors[:10]  # Show first 10
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process CSV file: {str(e)}")


@app.get("/api/leads", response_model=List[schemas.LeadResponse])
def list_leads(
    skip: int = 0,
    limit: int = 100,
    status: Optional[LeadStatus] = None,
    campaign_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """List all leads with optional status and campaign filters"""
    query = db.query(Lead)
    if status:
        query = query.filter(Lead.status == status)
    if campaign_id:
        query = query.filter(Lead.campaign_id == campaign_id)
    leads = query.offset(skip).limit(limit).all()
    return leads


@app.get("/api/leads/{lead_id}", response_model=schemas.LeadResponse)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    """Get a specific lead"""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@app.post("/api/leads/{lead_id}/enrich")
async def enrich_lead(
    lead_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Enrich a lead using Clay and AI"""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    # Enrich with Clay
    enrichment_data = {}
    if lead.company_domain:
        company_data = await clay_service.enrich_company(lead.company_domain)
        enrichment_data.update(company_data)

    if lead.email:
        person_data = await clay_service.enrich_person(email=lead.email)
        enrichment_data.update(person_data)

    # Update lead with enrichment data
    for key, value in enrichment_data.items():
        if hasattr(lead, key) and value:
            setattr(lead, key, value)

    # Calculate fit score
    lead.fit_score = ml_service.calculate_fit_score(lead)

    # Generate AI content using user's Anthropic API key
    if AIService:
        anthropic_cred = db.query(UserCredential).filter(
            UserCredential.user_id == current_user.id,
            UserCredential.service_name == "anthropic"
        ).first()

        if anthropic_cred:
            anthropic_api_key = decrypt_credential(anthropic_cred.encrypted_value)
            ai_service = AIService(api_key=anthropic_api_key)

            lead_dict = {
                "first_name": lead.first_name,
                "last_name": lead.last_name,
                "title": lead.title,
                "company_name": lead.company_name,
                "industry": lead.industry,
                "company_size": lead.company_size,
                "technologies": lead.technologies,
                "funding_stage": lead.funding_stage,
                "location": lead.location
            }

            ai_content = ai_service.enrich_lead_with_ai(lead_dict)
            lead.research_blurb = ai_content["research_blurb"]
            lead.outreach_snippet = ai_content["outreach_snippet"]

    lead.status = LeadStatus.ENRICHED
    lead.last_enriched_at = datetime.now()

    db.commit()
    db.refresh(lead)

    return {"message": "Lead enriched successfully", "lead": lead}


# ============= Assignment Endpoints =============

@app.post("/api/assignments", response_model=schemas.AssignmentResponse)
def create_assignment(assignment: schemas.AssignmentCreate, db: Session = Depends(get_db)):
    """Manually create an assignment"""
    db_assignment = AccountAssignment(**assignment.model_dump())
    db.add(db_assignment)
    db.commit()
    db.refresh(db_assignment)
    return db_assignment


@app.get("/api/assignments", response_model=List[schemas.AssignmentResponse])
def list_assignments(skip: int = 0, limit: int = 100, campaign_id: Optional[int] = None, db: Session = Depends(get_db)):
    """List all assignments with SDR and Lead details"""
    from sqlalchemy.orm import joinedload

    query = db.query(AccountAssignment).options(
        joinedload(AccountAssignment.sdr),
        joinedload(AccountAssignment.lead)
    )

    # Filter by campaign if specified
    if campaign_id:
        query = query.join(Lead).filter(Lead.campaign_id == campaign_id)

    assignments = query.offset(skip).limit(limit).all()
    return assignments


@app.post("/api/leads/{lead_id}/auto-assign")
def auto_assign_lead(lead_id: int, db: Session = Depends(get_db)):
    """Automatically assign a lead to the best SDR using ML"""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    try:
        sdr, confidence, explanation = ml_service.assign_lead_to_sdr(lead, db)

        assignment = AccountAssignment(
            lead_id=lead.id,
            sdr_id=sdr.id,
            assignment_reason=explanation,
            confidence_score=confidence
        )

        db.add(assignment)
        lead.status = LeadStatus.ASSIGNED
        db.commit()
        db.refresh(assignment)

        return {
            "message": "Lead assigned successfully",
            "assignment": assignment,
            "sdr": {"id": sdr.id, "name": sdr.name, "email": sdr.email}
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============= Workflow Endpoints =============

@app.post("/api/workflows/enrich-all")
async def enrich_all_leads(background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Enrich all unenriched leads in the background"""

    def run_enrichment():
        db_session = next(get_db())
        try:
            workflow = WorkflowRun(
                workflow_type="enrichment",
                status="running"
            )
            db_session.add(workflow)
            db_session.commit()

            leads = db_session.query(Lead).filter(
                Lead.status == LeadStatus.NEW
            ).all()

            for lead in leads:
                # This would be async in production
                lead.fit_score = ml_service.calculate_fit_score(lead)
                lead.status = LeadStatus.ENRICHED

            workflow.leads_processed = len(leads)
            workflow.status = "completed"
            workflow.completed_at = datetime.now()
            db_session.commit()

        except Exception as e:
            workflow.status = "failed"
            workflow.error_message = str(e)
            db_session.commit()

        finally:
            db_session.close()

    background_tasks.add_task(run_enrichment)
    return {"message": "Enrichment workflow started"}


@app.post("/api/workflows/auto-assign-all")
def auto_assign_all_leads(db: Session = Depends(get_db)):
    """Auto-assign all enriched, unassigned leads"""
    if not ml_service:
        raise HTTPException(
            status_code=503,
            detail="ML service not available. Install scikit-learn: pip install scikit-learn pandas numpy"
        )

    leads = db.query(Lead).filter(
        Lead.status == LeadStatus.ENRICHED
    ).all()

    results = ml_service.batch_assign_leads(leads, db)

    return {
        "message": f"Assigned {len(results)} leads",
        "assignments": results
    }


@app.post("/api/workflows/push-to-salesforce")
def push_to_salesforce(lead_ids: List[int], db: Session = Depends(get_db)):
    """Push assigned leads to Salesforce"""
    if not salesforce_service:
        # Return mock success if Salesforce service not configured
        results = []
        for lead_id in lead_ids:
            lead = db.query(Lead).filter(Lead.id == lead_id).first()
            if lead:
                results.append({
                    "lead_id": lead_id,
                    "success": True,
                    "salesforce_id": f"mock_{lead_id}",
                    "message": "Salesforce service not configured - mock push successful"
                })
        return {"results": results, "message": "Salesforce service not configured. Install simple-salesforce and configure credentials to enable."}

    results = []

    for lead_id in lead_ids:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            continue

        lead_dict = {
            "first_name": lead.first_name,
            "last_name": lead.last_name,
            "email": lead.email,
            "phone": lead.phone,
            "title": lead.title,
            "company_name": lead.company_name,
            "company_domain": lead.company_domain,
            "industry": lead.industry,
            "research_blurb": lead.research_blurb,
            "source": "Clay Automation",
            "fit_score": lead.fit_score,
            "technologies": lead.technologies
        }

        result = salesforce_service.create_lead(lead_dict)
        results.append({"lead_id": lead_id, **result})

    return {"results": results}


@app.get("/api/salesforce/leads")
def get_salesforce_leads(limit: int = 20):
    """Get leads from Salesforce"""
    if not salesforce_service:
        return {"success": False, "error": "Salesforce service not configured", "leads": []}

    try:
        # Query Salesforce for recent leads
        query = f"SELECT Id, FirstName, LastName, Email, Company, Title, Phone, Industry, Status, LeadSource, CreatedDate FROM Lead ORDER BY CreatedDate DESC LIMIT {limit}"
        result = salesforce_service.sf.query(query)

        leads = []
        for record in result['records']:
            leads.append({
                "salesforce_id": record.get("Id"),
                "first_name": record.get("FirstName"),
                "last_name": record.get("LastName"),
                "email": record.get("Email"),
                "company": record.get("Company"),
                "title": record.get("Title"),
                "phone": record.get("Phone"),
                "industry": record.get("Industry"),
                "status": record.get("Status"),
                "lead_source": record.get("LeadSource"),
                "created_date": record.get("CreatedDate")
            })

        return {
            "success": True,
            "count": len(leads),
            "total": result.get("totalSize", 0),
            "leads": leads
        }
    except Exception as e:
        return {"success": False, "error": str(e), "leads": []}


# ============= Complete Workflow Endpoints =============

@app.post("/api/workflows/outbound-prospecting")
def run_outbound_prospecting_workflow(
    company_domain: str = "example.com",
    db: Session = Depends(get_db)
):
    """
    Execute complete outbound prospecting workflow (demo mode):
    1. Get existing leads or create demo data
    2. Calculate fit scores
    3. Auto-assign to SDRs
    """
    workflow = WorkflowRun(
        workflow_type="outbound_prospecting",
        status="running"
    )
    db.add(workflow)
    db.commit()

    try:
        results = {
            "workflow_id": workflow.id,
            "steps": [],
            "status": "running"
        }

        # Step 1: Get leads (use existing NEW leads)
        leads = db.query(Lead).filter(Lead.status == LeadStatus.NEW).limit(10).all()

        if not leads:
            # Create demo leads if none exist
            demo_leads = [
                Lead(
                    first_name=f"Contact{i}",
                    last_name="Demo",
                    email=f"contact{i}@{company_domain}",
                    title=["VP Sales", "Director Marketing", "CEO", "CTO"][i % 4],
                    company_name=company_domain.split('.')[0].title(),
                    company_domain=company_domain,
                    industry="Technology",
                    company_size="51-200",
                    status=LeadStatus.NEW,
                    source="workflow_demo"
                )
                for i in range(5)
            ]
            for lead in demo_leads:
                db.add(lead)
            db.flush()
            leads = demo_leads

        results["steps"].append({
            "step": "source_contacts",
            "contacts_found": len(leads)
        })

        # Step 2: Calculate fit scores
        if ml_service:
            for lead in leads:
                lead.fit_score = ml_service.calculate_fit_score(lead)
                lead.status = LeadStatus.ENRICHED
                lead.research_blurb = f"Demo research: {lead.company_name} is a {lead.industry} company with {lead.company_size} employees."
                lead.outreach_snippet = f"Hi {lead.first_name}, noticed {lead.company_name} is growing in {lead.industry}..."

        db.commit()
        results["steps"].append({
            "step": "enrich_and_score",
            "leads_enriched": len(leads)
        })

        # Step 3: Auto-assign to SDRs
        if ml_service:
            assignments = ml_service.batch_assign_leads(leads, db)
            results["steps"].append({
                "step": "auto_assign",
                "assignments_created": len(assignments)
            })

        workflow.leads_processed = len(leads)
        workflow.status = "completed"
        workflow.completed_at = datetime.now()
        db.commit()

        results["status"] = "completed"
        return results

    except Exception as e:
        workflow.status = "failed"
        workflow.error_message = str(e)
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/workflows/inbound-followup")
def run_inbound_followup_workflow(
    lead_ids: Optional[List[int]] = None,
    db: Session = Depends(get_db)
):
    """
    Execute warm inbound follow-up workflow (demo mode):
    1. Get leads
    2. Calculate intent + fit scores
    3. Route high-intent leads to SDRs
    """
    workflow = WorkflowRun(
        workflow_type="inbound_followup",
        status="running"
    )
    db.add(workflow)
    db.commit()

    try:
        results = {
            "workflow_id": workflow.id,
            "steps": [],
            "status": "running"
        }

        # Get leads - use provided IDs or get enriched leads
        if lead_ids:
            leads = db.query(Lead).filter(Lead.id.in_(lead_ids)).all()
        else:
            leads = db.query(Lead).filter(Lead.status == LeadStatus.ENRICHED).limit(10).all()

        if not leads:
            # Get any leads
            leads = db.query(Lead).limit(5).all()

        results["steps"].append({
            "step": "capture_inbound",
            "leads_captured": len(leads)
        })

        # Calculate intent + fit scores
        if ml_service:
            for lead in leads:
                if not lead.fit_score:
                    lead.fit_score = ml_service.calculate_fit_score(lead)

                if not lead.research_blurb:
                    lead.research_blurb = f"Inbound lead from {lead.company_name}. Showed interest in our platform."
                if not lead.outreach_snippet:
                    lead.outreach_snippet = f"Hi {lead.first_name}, thanks for your interest! Let's discuss how we can help {lead.company_name}."

                lead.status = LeadStatus.ENRICHED

        db.commit()

        results["steps"].append({
            "step": "enrich_and_score",
            "leads_processed": len(leads)
        })

        # Route high-intent leads (score > 60)
        high_intent_leads = [l for l in leads if l.fit_score and l.fit_score > 60]

        if high_intent_leads and ml_service:
            assignments = ml_service.batch_assign_leads(high_intent_leads, db)
            results["steps"].append({
                "step": "route_high_intent",
                "assignments_created": len(assignments)
            })
        else:
            results["steps"].append({
                "step": "route_high_intent",
                "assignments_created": 0,
                "note": "No high-intent leads found"
            })

        workflow.leads_processed = len(leads)
        workflow.status = "completed"
        workflow.completed_at = datetime.now()
        db.commit()

        results["status"] = "completed"
        return results

    except Exception as e:
        workflow.status = "failed"
        workflow.error_message = str(e)
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))


# ============= Chat Endpoints =============

@app.post("/api/chat/messages", response_model=schemas.ChatMessageResponse)
def create_chat_message(message: schemas.ChatMessageCreate, db: Session = Depends(get_db)):
    """Create a new chat message"""
    db_message = ChatMessage(**message.model_dump())
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    return db_message


@app.get("/api/chat/sessions/{session_id}", response_model=List[schemas.ChatMessageResponse])
def get_chat_history(session_id: str, db: Session = Depends(get_db)):
    """Get chat history for a session"""
    messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == session_id
    ).order_by(ChatMessage.created_at).all()
    return messages


@app.post("/api/chat/completion")
async def chat_completion(
    session_id: str,
    message: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get Claude AI response with tool calling"""

    if not AIService:
        raise HTTPException(
            status_code=503,
            detail="AI service not available. Install anthropic: pip install anthropic"
        )

    # Get Anthropic API key from user credentials
    anthropic_cred = db.query(UserCredential).filter(
        UserCredential.user_id == current_user.id,
        UserCredential.service_name == "anthropic"
    ).first()

    if not anthropic_cred:
        raise HTTPException(
            status_code=400,
            detail="Anthropic API key not configured. Please add it in the Integrations page."
        )

    # Decrypt and create AI service
    anthropic_api_key = decrypt_credential(anthropic_cred.encrypted_value)
    ai_service = AIService(api_key=anthropic_api_key)

    # Define tools that Claude can use
    tools = [
        {
            "name": "get_leads",
            "description": "Get a list of leads from the database, optionally filtered by status",
            "input_schema": {
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "enum": ["new", "enriched", "assigned", "contacted", "qualified", "disqualified"],
                        "description": "Filter leads by status"
                    },
                    "limit": {
                        "type": "number",
                        "description": "Maximum number of leads to return"
                    }
                }
            }
        },
        {
            "name": "search_companies",
            "description": "Search for companies using Clay's comprehensive filters including industry, size, revenue, location, and AI-powered tags",
            "input_schema": {
                "type": "object",
                "properties": {
                    "industries": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Industries to search (e.g. ['Software development', 'Financial Services'])"
                    },
                    "company_size_ranges": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Employee count ranges (e.g. ['51-200 employees', '201-500 employees'])"
                    },
                    "employee_count_min": {
                        "type": "number",
                        "description": "Minimum employee count"
                    },
                    "employee_count_max": {
                        "type": "number",
                        "description": "Maximum employee count"
                    },
                    "revenue_ranges": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Revenue ranges (e.g. ['$1M - $5M', '$10M - $50M'])"
                    },
                    "company_types": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Company types (e.g. ['Privately held', 'Public Company'])"
                    },
                    "countries": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Countries (e.g. ['United States', 'Canada'])"
                    },
                    "states": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "States (e.g. ['California', 'New York'])"
                    },
                    "cities": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Cities (e.g. ['San Francisco', 'New York'])"
                    },
                    "company_keywords": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Keywords to search in company descriptions"
                    },
                    "products_services": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Products/services keywords"
                    },
                    "ai_business_model": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Business model (e.g. ['B2B', 'B2C', 'SaaS'])"
                    },
                    "limit": {
                        "type": "number",
                        "description": "Number of companies to return (max 1000)"
                    }
                }
            }
        },
        {
            "name": "create_leads",
            "description": "Find and create leads using Clay API - searches for contacts at target companies",
            "input_schema": {
                "type": "object",
                "properties": {
                    "count": {
                        "type": "number",
                        "description": "Number of leads to find and create per company"
                    },
                    "company_domains": {
                        "type": "array",
                        "description": "List of company domains to search (e.g. ['acme.com', 'salesforce.com'])",
                        "items": {"type": "string"}
                    },
                    "titles": {
                        "type": "array",
                        "description": "Job titles to search for (e.g. ['VP Sales', 'Head of Marketing', 'CTO'])",
                        "items": {"type": "string"}
                    }
                },
                "required": ["count", "company_domains"]
            }
        },
        {
            "name": "enrich_lead",
            "description": "Enrich a lead with Clay data and AI-generated content",
            "input_schema": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "number",
                        "description": "The ID of the lead to enrich"
                    }
                },
                "required": ["lead_id"]
            }
        },
        {
            "name": "assign_lead",
            "description": "Automatically assign a lead to the best matching SDR using ML",
            "input_schema": {
                "type": "object",
                "properties": {
                    "lead_id": {
                        "type": "number",
                        "description": "The ID of the lead to assign"
                    }
                },
                "required": ["lead_id"]
            }
        },
        {
            "name": "get_sdrs",
            "description": "Get a list of all SDRs (Sales Development Representatives)",
            "input_schema": {
                "type": "object",
                "properties": {
                    "active_only": {
                        "type": "boolean",
                        "description": "Only return active SDRs"
                    }
                }
            }
        },
        {
            "name": "create_sdr",
            "description": "Create a new SDR",
            "input_schema": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "email": {"type": "string"},
                    "timezone": {"type": "string"},
                    "capacity": {"type": "number"},
                    "specialization": {"type": "string"}
                },
                "required": ["name", "email"]
            }
        },
        {
            "name": "get_assignments",
            "description": "Get lead assignments to SDRs",
            "input_schema": {
                "type": "object",
                "properties": {
                    "limit": {"type": "number"}
                }
            }
        },
        {
            "name": "run_enrichment_workflow",
            "description": "Run the enrichment workflow on all new leads",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        },
        {
            "name": "run_assignment_workflow",
            "description": "Run the auto-assignment workflow to assign enriched leads to SDRs",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        },
        {
            "name": "get_dashboard_stats",
            "description": "Get dashboard statistics including total leads, SDRs, and performance metrics",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        },
        {
            "name": "clay_search_people",
            "description": "Search for people using Clay's comprehensive search filters. Supports company, job title, experience, location, and profile filters matching Clay's UI capabilities",
            "input_schema": {
                "type": "object",
                "properties": {
                    "industries": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Industries to search (e.g. ['Software development', 'Financial Services'])"
                    },
                    "employee_count_ranges": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Employee count ranges (e.g. ['51-200', '201-500'])"
                    },
                    "job_titles": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Job titles (e.g. ['VP', 'Director', 'CEO'])"
                    },
                    "seniority_levels": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Seniority levels (e.g. ['VP', 'Director', 'C-Suite'])"
                    },
                    "departments": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Departments (e.g. ['Sales', 'Marketing', 'Engineering'])"
                    },
                    "countries": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Countries (e.g. ['United States', 'Canada'])"
                    },
                    "limit": {
                        "type": "number",
                        "description": "Max results (up to 1000)"
                    }
                }
            }
        },
        {
            "name": "clay_create_campaign",
            "description": "Create a new outbound campaign in Clay with people matching search criteria or from a predefined list",
            "input_schema": {
                "type": "object",
                "properties": {
                    "campaign_name": {
                        "type": "string",
                        "description": "Name of the campaign"
                    },
                    "search_criteria": {
                        "type": "object",
                        "description": "Search criteria to find people for the campaign (uses same format as clay_search_people)"
                    },
                    "auto_enrich": {
                        "type": "boolean",
                        "description": "Whether to automatically enrich people in the campaign (default: true)"
                    }
                },
                "required": ["campaign_name"]
            }
        }
    ]

    # Get chat history
    history = db.query(ChatMessage).filter(
        ChatMessage.session_id == session_id
    ).order_by(ChatMessage.created_at).all()

    # Build messages for Claude
    messages = [{"role": msg.role, "content": msg.content} for msg in history]
    messages.append({"role": "user", "content": message})

    # Save user message
    user_msg = ChatMessage(
        session_id=session_id,
        role="user",
        content=message
    )
    db.add(user_msg)
    db.commit()

    # Get Claude response
    response = await ai_service.chat_with_tools(messages, tools)

    # Process tool calls if any
    assistant_content = ""
    tool_calls = []
    tool_results = []

    for content_block in response["content"]:
        if content_block.type == "text":
            assistant_content += content_block.text
        elif content_block.type == "tool_use":
            tool_call = {
                "id": content_block.id,
                "name": content_block.name,
                "input": content_block.input
            }
            tool_calls.append(tool_call)

            # Execute the tool
            tool_result = None
            if content_block.name == "search_companies":
                # Search for companies using Clay service
                if clay_service:
                    search_params = content_block.input
                    result = await clay_service.search_companies(**search_params)

                    # Format for better readability
                    companies_preview = result.get("companies", [])[:10]  # Show first 10
                    tool_result = {
                        "success": True,
                        "count": result.get("count", 0),
                        "companies": companies_preview,
                        "search_id": result.get("search_id"),
                        "message": f"Found {result.get('count', 0)} matching companies"
                    }
                else:
                    # Fallback to sample data if Clay service not available
                    sample_companies = [
                        {"name": "HubSpot", "domain": "hubspot.com", "industry": "Software Development", "size": "5000+"},
                        {"name": "Segment", "domain": "segment.com", "industry": "Software Development", "size": "500-1000"},
                        {"name": "Zendesk", "domain": "zendesk.com", "industry": "Software Development", "size": "5000+"},
                        {"name": "Mixpanel", "domain": "mixpanel.com", "industry": "Software Development", "size": "200-500"},
                        {"name": "Amplitude", "domain": "amplitude.com", "industry": "Software Development", "size": "500-1000"}
                    ]
                    tool_result = {"success": True, "companies": sample_companies, "count": len(sample_companies), "message": "Using sample data (Clay service not configured)"}

            elif content_block.name == "get_leads":
                status = content_block.input.get("status")
                limit = content_block.input.get("limit", 10)
                query = db.query(Lead)
                if status:
                    query = query.filter(Lead.status == LeadStatus(status))
                leads = query.limit(limit).all()
                tool_result = [{"id": l.id, "first_name": l.first_name, "last_name": l.last_name,
                               "email": l.email, "company_name": l.company_name, "title": l.title,
                               "status": l.status.value} for l in leads]

            elif content_block.name == "create_leads":
                # Call the API endpoint
                count = content_block.input.get("count", 1)
                company_domains = content_block.input.get("company_domains", [])
                titles = content_block.input.get("titles", ["VP Sales", "Head of Marketing", "CTO"])

                created_leads = []
                total_created = 0

                # Use Clay API to find real contacts for each company
                if clay_service:
                    for domain in company_domains:
                        try:
                            contacts = await clay_service.find_contacts_at_company(
                                company_domain=domain,
                                titles=titles,
                                limit=count
                            )

                            for contact in contacts[:count]:
                                new_lead = Lead(
                                    first_name=contact.get("first_name"),
                                    last_name=contact.get("last_name"),
                                    email=contact.get("email"),
                                    company_name=contact.get("company_name"),
                                    title=contact.get("title"),
                                    company_domain=domain,
                                    linkedin_url=contact.get("linkedin_url"),
                                    source="clay_api",
                                    status=LeadStatus.NEW
                                )
                                db.add(new_lead)
                                created_leads.append({
                                    "name": f"{contact.get('first_name')} {contact.get('last_name')}",
                                    "email": contact.get("email"),
                                    "company": contact.get("company_name"),
                                    "title": contact.get("title")
                                })
                                total_created += 1

                        except Exception as e:
                            continue

                    db.commit()
                    tool_result = {"created": total_created, "leads": created_leads[:10], "total_companies": len(company_domains), "source": "clay_api"}
                else:
                    tool_result = {"created": 0, "error": "Clay service not configured"}

            elif content_block.name == "enrich_lead":
                lead_id = content_block.input.get("lead_id")
                lead = db.query(Lead).filter(Lead.id == lead_id).first()
                if lead:
                    # Set basic enrichment data
                    lead.fit_score = 75.0 if ml_service else 50.0
                    lead.status = LeadStatus.ENRICHED
                    lead.last_enriched_at = datetime.now()
                    db.commit()
                    tool_result = {"success": True, "lead_id": lead_id, "status": "enriched"}
                else:
                    tool_result = {"success": False, "error": "Lead not found"}

            elif content_block.name == "assign_lead":
                lead_id = content_block.input.get("lead_id")
                lead = db.query(Lead).filter(Lead.id == lead_id).first()
                if lead:
                    # Find an available SDR
                    sdr = db.query(SDR).filter(SDR.active == True).first()
                    if sdr:
                        assignment = AccountAssignment(
                            lead_id=lead_id,
                            sdr_id=sdr.id,
                            assignment_reason="AI chat assignment",
                            confidence_score=80.0
                        )
                        db.add(assignment)
                        lead.status = LeadStatus.ASSIGNED
                        db.commit()
                        tool_result = {"success": True, "lead_id": lead_id, "sdr_id": sdr.id, "sdr_name": sdr.name}
                    else:
                        tool_result = {"success": False, "error": "No active SDRs available"}
                else:
                    tool_result = {"success": False, "error": "Lead not found"}

            elif content_block.name == "get_sdrs":
                active_only = content_block.input.get("active_only", False)
                query = db.query(SDR)
                if active_only:
                    query = query.filter(SDR.active == True)
                sdrs = query.all()
                tool_result = [{"id": s.id, "name": s.name, "email": s.email, "capacity": s.capacity,
                               "specialization": s.specialization, "active": s.active} for s in sdrs]

            elif content_block.name == "create_sdr":
                new_sdr = SDR(
                    name=content_block.input.get("name"),
                    email=content_block.input.get("email"),
                    timezone=content_block.input.get("timezone", "UTC"),
                    capacity=content_block.input.get("capacity", 50),
                    specialization=content_block.input.get("specialization"),
                    active=True,
                    performance_score=0.0
                )
                db.add(new_sdr)
                db.commit()
                tool_result = {"success": True, "sdr_id": new_sdr.id, "name": new_sdr.name}

            elif content_block.name == "get_assignments":
                limit = content_block.input.get("limit", 10)
                assignments = db.query(AccountAssignment).limit(limit).all()
                tool_result = [{"id": a.id, "lead_id": a.lead_id, "sdr_id": a.sdr_id,
                               "status": a.status.value, "confidence_score": a.confidence_score} for a in assignments]

            elif content_block.name == "run_enrichment_workflow":
                new_leads = db.query(Lead).filter(Lead.status == LeadStatus.NEW).all()
                enriched_count = 0
                for lead in new_leads:
                    lead.fit_score = 75.0
                    lead.status = LeadStatus.ENRICHED
                    lead.last_enriched_at = datetime.now()
                    enriched_count += 1
                db.commit()
                tool_result = {"success": True, "enriched_count": enriched_count}

            elif content_block.name == "run_assignment_workflow":
                enriched_leads = db.query(Lead).filter(Lead.status == LeadStatus.ENRICHED).all()
                sdrs = db.query(SDR).filter(SDR.active == True).all()
                assigned_count = 0
                if sdrs:
                    for i, lead in enumerate(enriched_leads):
                        sdr = sdrs[i % len(sdrs)]  # Round-robin assignment
                        assignment = AccountAssignment(
                            lead_id=lead.id,
                            sdr_id=sdr.id,
                            assignment_reason="Workflow auto-assignment",
                            confidence_score=80.0
                        )
                        db.add(assignment)
                        lead.status = LeadStatus.ASSIGNED
                        assigned_count += 1
                    db.commit()
                tool_result = {"success": True, "assigned_count": assigned_count}

            elif content_block.name == "get_dashboard_stats":
                total_leads = db.query(Lead).count()
                enriched_leads = db.query(Lead).filter(Lead.status == LeadStatus.ENRICHED).count()
                active_sdrs = db.query(SDR).filter(SDR.active == True).count()
                tool_result = {
                    "total_leads": total_leads,
                    "enriched_leads": enriched_leads,
                    "active_sdrs": active_sdrs
                }

            elif content_block.name == "clay_search_people":
                if clay_service:
                    search_params = content_block.input
                    result = await clay_service.search_people(**search_params)
                    tool_result = {
                        "success": True,
                        "people_count": result.get("count", 0),
                        "people": result.get("people", [])[:5],  # Return first 5 for preview
                        "search_id": result.get("search_id"),
                        "message": f"Found {result.get('count', 0)} matching people"
                    }
                else:
                    tool_result = {"success": False, "error": "Clay service not available"}

            elif content_block.name == "clay_create_campaign":
                if clay_service:
                    campaign_name = content_block.input.get("campaign_name")
                    search_criteria = content_block.input.get("search_criteria")
                    auto_enrich = content_block.input.get("auto_enrich", True)

                    result = await clay_service.create_campaign(
                        campaign_name=campaign_name,
                        search_criteria=search_criteria,
                        auto_enrich=auto_enrich
                    )
                    tool_result = result
                else:
                    tool_result = {"success": False, "error": "Clay service not available"}

            tool_results.append({
                "tool_use_id": content_block.id,
                "content": tool_result
            })

    # If there were tool calls, send results back to Claude
    if tool_results:
        messages.append({
            "role": "assistant",
            "content": response["content"]
        })

        # Format tool results correctly for Claude API
        tool_result_content = []
        for result in tool_results:
            tool_result_content.append({
                "type": "tool_result",
                "tool_use_id": result["tool_use_id"],
                "content": str(result["content"])
            })

        messages.append({
            "role": "user",
            "content": tool_result_content
        })

        # Get final response from Claude after tool execution
        final_response = await ai_service.chat_with_tools(messages, tools)
        assistant_content = ""
        for content_block in final_response["content"]:
            if content_block.type == "text":
                assistant_content += content_block.text

    assistant_msg = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=assistant_content,
        tool_calls=tool_calls if tool_calls else None,
        tool_results=tool_results if tool_results else None
    )
    db.add(assistant_msg)
    db.commit()

    return {
        "content": assistant_content,
        "tool_calls": tool_calls,
        "stop_reason": response.get("stop_reason", "end_turn")
    }


# ============= Dashboard Endpoints =============

@app.get("/api/dashboard/stats", response_model=schemas.DashboardStats)
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Get dashboard statistics"""
    total_leads = db.query(Lead).count()
    new_leads = db.query(Lead).filter(Lead.status == LeadStatus.NEW).count()

    # Count leads that are qualified (fit_score >= 70)
    qualified_leads = db.query(Lead).filter(
        Lead.fit_score >= 70
    ).count()

    assigned_leads = db.query(Lead).filter(Lead.status == LeadStatus.ASSIGNED).count()

    total_sdrs = db.query(SDR).count()
    active_sdrs = db.query(SDR).filter(SDR.active == True).count()

    # Calculate avg_fit_score from ALL leads that have a fit_score
    all_scores = db.query(Lead.fit_score).filter(
        Lead.fit_score.isnot(None)
    ).all()
    avg = sum([score[0] for score in all_scores]) / len(all_scores) if all_scores else 0

    return {
        "total_leads": total_leads,
        "new_leads": new_leads,
        "enriched_leads": qualified_leads,
        "assigned_leads": assigned_leads,
        "total_sdrs": total_sdrs,
        "active_sdrs": active_sdrs,
        "avg_fit_score": round(avg, 2)
    }


# ============= Clay Integration Endpoints =============

@app.post("/api/clay/find-contacts")
async def find_contacts_from_clay(
    company_domain: str,
    titles: Optional[List[str]] = None,
    limit: int = 50
):
    """Find contacts at a company using Clay"""
    if not clay_service:
        raise HTTPException(status_code=503, detail="Clay service not available")

    contacts = await clay_service.find_contacts_at_company(
        company_domain=company_domain,
        titles=titles,
        limit=limit
    )
    return {"contacts": contacts, "count": len(contacts)}


@app.post("/api/clay/search-people", response_model=schemas.ClaySearchPeopleResponse)
async def search_people_clay(
    request: schemas.ClaySearchPeopleRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Search for people using Clay's comprehensive search filters.
    Supports all filters from Clay's UI including company, job title, experience, location, and profile filters.
    """
    if not clay_service:
        raise HTTPException(status_code=503, detail="Clay service not available")

    # Convert Pydantic model to dict for the service call
    search_params = request.model_dump(exclude_none=True)

    # Call the Clay service
    result = await clay_service.search_people(**search_params)

    return schemas.ClaySearchPeopleResponse(**result)


@app.post("/api/clay/search-companies", response_model=schemas.ClaySearchCompaniesResponse)
async def search_companies_clay(
    request: schemas.ClaySearchCompaniesRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Search for companies using Clay's comprehensive search filters.
    Supports all filters from Clay's UI including industries, company size, revenue, location, and AI filters.
    """
    if not clay_service:
        raise HTTPException(status_code=503, detail="Clay service not available")

    # Convert Pydantic model to dict for the service call
    search_params = request.model_dump(exclude_none=True)

    # Call the Clay service
    result = await clay_service.search_companies(**search_params)

    return schemas.ClaySearchCompaniesResponse(**result)


@app.post("/api/clay/create-campaign", response_model=schemas.ClayCampaignResponse)
async def create_clay_campaign(
    request: schemas.ClayCampaignRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Create a new campaign in Clay.
    Can be created from search criteria or a pre-defined list of people.
    """
    if not clay_service:
        raise HTTPException(status_code=503, detail="Clay service not available")

    result = await clay_service.create_campaign(
        campaign_name=request.campaign_name,
        search_criteria=request.search_criteria,
        people_list=request.people_list,
        campaign_type=request.campaign_type,
        auto_enrich=request.auto_enrich,
        enrich_options=request.enrich_options
    )

    return schemas.ClayCampaignResponse(**result)


@app.post("/api/clay/webhook")
async def send_to_clay_webhook(
    request: schemas.ClayWebhookRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Send data to a Clay table webhook.
    This is the primary way to programmatically add data to Clay tables.
    """
    if not clay_service:
        raise HTTPException(status_code=503, detail="Clay service not available")

    result = await clay_service.send_to_webhook(
        data=request.data,
        webhook_url=request.webhook_url
    )

    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Webhook failed"))

    return result


@app.get("/api/clay/search/{search_id}")
async def get_clay_saved_search(
    search_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve results from a previously saved Clay search.
    """
    if not clay_service:
        raise HTTPException(status_code=503, detail="Clay service not available")

    result = await clay_service.get_saved_search(search_id)

    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])

    return result


# ============= Clay Starter Plan Endpoints =============

@app.post("/api/clay/upload-csv")
async def upload_clay_csv(
    file: bytes,
    data_type: str = "person",
    db: Session = Depends(get_db)
):
    """
    Upload CSV file exported from Clay (Starter Plan).

    Workflow for Starter Plan:
    1. Create search in Clay dashboard (Find People or Find Companies)
    2. Wait for results to populate (up to 5,000 results)
    3. Click Export → Export to CSV
    4. Upload CSV file to this endpoint

    Args:
        file: CSV file bytes
        data_type: Either "person" or "company"
    """
    if not clay_starter_service:
        raise HTTPException(status_code=503, detail="Clay Starter service not available")

    try:
        # Decode CSV content
        csv_content = file.decode('utf-8')

        # Parse CSV based on type
        if data_type == "person":
            result = clay_starter_service.parse_csv_people(csv_content)
        elif data_type == "company":
            result = clay_starter_service.parse_csv_companies(csv_content)
        else:
            raise HTTPException(status_code=400, detail="data_type must be 'person' or 'company'")

        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error"))

        # Store people as leads in database
        if data_type == "person":
            people = result.get("people", [])
            created_leads = []
            skipped_leads = []

            for person in people:
                if person.get("email"):
                    # Check if lead already exists
                    existing = db.query(Lead).filter(Lead.email == person["email"]).first()

                    if not existing:
                        new_lead = Lead(
                            first_name=person.get("first_name"),
                            last_name=person.get("last_name"),
                            email=person.get("email"),
                            title=person.get("title"),
                            company_name=person.get("company_name"),
                            company_domain=person.get("company_domain"),
                            linkedin_url=person.get("linkedin_url"),
                            phone=person.get("phone"),
                            location=person.get("location"),
                            status=LeadStatus.NEW,
                            source="clay_csv_import"
                        )
                        db.add(new_lead)
                        created_leads.append(person["email"])
                    else:
                        skipped_leads.append({"email": person["email"], "reason": "Already exists"})

            if created_leads:
                db.commit()

            result["leads_created"] = len(created_leads)
            result["leads_skipped"] = len(skipped_leads)
            result["skipped_details"] = skipped_leads[:10]  # First 10 skipped

        # For companies, just return parsed data (could store in Company model)
        elif data_type == "company":
            result["stored"] = False
            result["note"] = "Company data parsed but not stored (no Company model yet)"

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process CSV: {str(e)}")


@app.get("/api/clay-starter/instructions")
def get_clay_starter_instructions():
    """
    Get instructions for setting up Clay Starter plan integration.

    Returns step-by-step guide for:
    - Creating searches in Clay dashboard
    - Exporting to CSV
    - Uploading CSV to this API
    """
    if not clay_starter_service:
        raise HTTPException(status_code=503, detail="Clay Starter service not available")

    return clay_starter_service.get_search_instructions()


@app.get("/api/clay-starter/template/{data_type}")
def get_csv_template(data_type: str):
    """
    Get CSV template for uploading data.

    Args:
        data_type: Either "person" or "company"

    Returns:
        CSV template string with headers
    """
    if not clay_starter_service:
        raise HTTPException(status_code=503, detail="Clay Starter service not available")

    if data_type not in ["person", "company"]:
        raise HTTPException(status_code=400, detail="data_type must be 'person' or 'company'")

    template = clay_starter_service.get_csv_template(data_type)

    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(content=template, media_type="text/csv")


@app.get("/")
def root():
    return {
        "message": "GTMStack API",
        "docs": "/docs",
        "version": "1.0.0"
    }


# ============= Authentication Endpoints =============

@app.post("/api/auth/register", response_model=schemas.Token)
def register(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create new user
    hashed_password = get_password_hash(user_data.password)
    new_user = User(
        email=user_data.email,
        hashed_password=hashed_password,
        full_name=user_data.full_name,
        is_active=True,
        is_admin=False
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Create access token
    access_token = create_access_token(data={"sub": new_user.email})

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": new_user
    }


@app.post("/api/auth/login", response_model=schemas.Token)
def login(credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    """Login with email and password"""
    user = authenticate_user(db, credentials.email, credentials.password)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    # Create access token
    access_token = create_access_token(data={"sub": user.email})

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }


@app.get("/api/auth/me", response_model=schemas.UserResponse)
def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information"""
    return current_user


# ============= Credentials Management Endpoints =============

@app.post("/api/credentials", response_model=schemas.CredentialResponse)
def create_credential(
    credential: schemas.CredentialCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create or update a credential for a service"""
    # Check if credential already exists
    existing = db.query(UserCredential).filter(
        UserCredential.user_id == current_user.id,
        UserCredential.service_name == credential.service_name
    ).first()

    if existing:
        # Update existing credential
        existing.encrypted_value = encrypt_credential(credential.value)
        existing.credential_type = credential.credential_type
        existing.credential_metadata = credential.metadata
        existing.is_active = True
        db.commit()
        db.refresh(existing)
        return existing

    # Create new credential
    new_credential = UserCredential(
        user_id=current_user.id,
        service_name=credential.service_name,
        credential_type=credential.credential_type,
        encrypted_value=encrypt_credential(credential.value),
        credential_metadata=credential.metadata
    )

    db.add(new_credential)
    db.commit()
    db.refresh(new_credential)

    return new_credential


@app.get("/api/credentials", response_model=List[schemas.CredentialResponse])
def list_credentials(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all credentials for current user"""
    credentials = db.query(UserCredential).filter(
        UserCredential.user_id == current_user.id
    ).all()
    return credentials


@app.get("/api/credentials/{service_name}")
def get_credential_value(
    service_name: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get decrypted credential value for a service"""
    credential = db.query(UserCredential).filter(
        UserCredential.user_id == current_user.id,
        UserCredential.service_name == service_name,
        UserCredential.is_active == True
    ).first()

    if not credential:
        raise HTTPException(status_code=404, detail="Credential not found")

    return {
        "service_name": credential.service_name,
        "credential_type": credential.credential_type,
        "value": decrypt_credential(credential.encrypted_value),
        "metadata": credential.credential_metadata
    }


@app.put("/api/credentials/{credential_id}", response_model=schemas.CredentialResponse)
def update_credential(
    credential_id: int,
    update_data: schemas.CredentialUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a credential"""
    credential = db.query(UserCredential).filter(
        UserCredential.id == credential_id,
        UserCredential.user_id == current_user.id
    ).first()

    if not credential:
        raise HTTPException(status_code=404, detail="Credential not found")

    if update_data.value:
        credential.encrypted_value = encrypt_credential(update_data.value)
    if update_data.metadata is not None:
        credential.credential_metadata = update_data.metadata
    if update_data.is_active is not None:
        credential.is_active = update_data.is_active

    db.commit()
    db.refresh(credential)

    return credential


@app.delete("/api/credentials/{credential_id}")
def delete_credential(
    credential_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a credential"""
    credential = db.query(UserCredential).filter(
        UserCredential.id == credential_id,
        UserCredential.user_id == current_user.id
    ).first()

    if not credential:
        raise HTTPException(status_code=404, detail="Credential not found")

    db.delete(credential)
    db.commit()

    return {"message": "Credential deleted successfully"}


# ============= Campaign Endpoints =============

@app.post("/api/campaigns", response_model=schemas.CampaignResponse)
def create_campaign(campaign: schemas.CampaignCreate, db: Session = Depends(get_db)):
    """Create a new campaign"""
    db_campaign = Campaign(**campaign.model_dump())
    db.add(db_campaign)
    db.commit()
    db.refresh(db_campaign)
    return db_campaign


@app.get("/api/campaigns", response_model=List[schemas.CampaignResponse])
def list_campaigns(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """List all campaigns"""
    campaigns = db.query(Campaign).offset(skip).limit(limit).all()
    return campaigns


@app.get("/api/campaigns/{campaign_id}", response_model=schemas.CampaignResponse)
def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    """Get a specific campaign"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign


@app.put("/api/campaigns/{campaign_id}", response_model=schemas.CampaignResponse)
def update_campaign(campaign_id: int, campaign_update: schemas.CampaignCreate, db: Session = Depends(get_db)):
    """Update an existing campaign"""
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    # Update campaign fields
    for field, value in campaign_update.model_dump().items():
        if value is not None:
            setattr(campaign, field, value)

    db.commit()
    db.refresh(campaign)
    return campaign


class QualifyLeadsRequest(BaseModel):
    campaign_id: Optional[int] = None
    prompt_template: Optional[str] = None


@app.post("/api/workflows/qualify-leads")
async def qualify_leads_workflow(
    request: QualifyLeadsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Qualify and score leads using Claude AI with campaign context and custom prompt"""
    print("========== CODE VERSION 2025-10-17 02:22 - FIXED .format() BUG ==========")

    if not AIService:
        raise HTTPException(
            status_code=503,
            detail="AI service not available. Install anthropic: pip install anthropic"
        )

    # Get Anthropic API key
    anthropic_cred = db.query(UserCredential).filter(
        UserCredential.user_id == current_user.id,
        UserCredential.service_name == "anthropic"
    ).first()

    if not anthropic_cred:
        raise HTTPException(
            status_code=400,
            detail="Anthropic API key not configured. Please add it in the Integrations page."
        )

    from auth import decrypt_credential
    anthropic_api_key = decrypt_credential(anthropic_cred.encrypted_value)

    # Get campaign if specified
    campaign = None
    campaign_id = request.campaign_id
    if campaign_id:
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()

    # Get ALL leads for the campaign (regardless of status)
    query = db.query(Lead)
    if campaign_id:
        query = query.filter(Lead.campaign_id == campaign_id)
    leads = query.all()

    qualified_count = 0
    results = []

    # Use custom prompt if provided, otherwise use default
    qualification_prompt_template = request.prompt_template or """You are a sales qualification AI. Analyze this lead and provide a qualification assessment.

Campaign Context:
{campaign_context}

Lead Data:
{lead_data}

CRITICAL INSTRUCTION: Your response must be ONLY valid JSON with NO markdown code blocks, NO comments, NO explanation text, NO extra characters.

Return this exact JSON structure:
{{
  "summary": "Brief 2-3 sentence summary of why this lead is/isn't a good fit",
  "fit_score": <number 0-100>,
  "confidence": <number 0-100>,
  "key_insights": ["insight1", "insight2", "insight3"]
}}

Focus on: company size match, industry relevance, job title alignment, and potential budget/authority.

Do NOT wrap the JSON in ```json``` or any other formatting. Return the raw JSON object only."""

    for lead in leads:
        try:
            print(f">>> ENTERING TRY BLOCK FOR LEAD {lead.id} <<<")
            # Build lead context
            lead_context = lead.raw_data if lead.raw_data else {
                "first_name": lead.first_name,
                "last_name": lead.last_name,
                "email": lead.email,
                "title": lead.title,
                "company_name": lead.company_name,
                "company_size": lead.company_size,
                "industry": lead.industry,
                "location": lead.location
            }

            # Build campaign context
            campaign_context = "No campaign specified"
            if campaign:
                campaign_context = f"""
Product: {campaign.product_name}
Product Description: {campaign.product_description}
Target Market: {campaign.target_market}
Campaign Goals: {campaign.campaign_description}
"""

            # Use simple string replacement instead of .format() to avoid issues with braces in data
            prompt = qualification_prompt_template.replace("{campaign_context}", campaign_context)
            prompt = prompt.replace("{lead_data}", str(lead_context))

            # Call Claude
            print(f"[LEAD {lead.id}] Calling Claude API...")
            from anthropic import Anthropic
            client = Anthropic(api_key=anthropic_api_key)

            response = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1024,
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )
            print(f"[LEAD {lead.id}] Got response from Claude")

            # Parse response
            import json
            print(f"[LEAD {lead.id}] Response type: {type(response)}, content type: {type(response.content)}")
            content_text = response.content[0].text.strip()
            print(f"[LEAD {lead.id}] Text extracted, length: {len(content_text)}")
            print(f"[LEAD {lead.id}] RAW TEXT: {repr(content_text[:200])}")  # Print first 200 chars

            # Strip markdown code blocks if present
            if content_text.startswith("```"):
                # Remove opening ```json or ```
                lines = content_text.split('\n')
                content_text = '\n'.join(lines[1:])
            if content_text.endswith("```"):
                # Remove closing ```
                content_text = content_text[:-3].strip()

            print(f"[LEAD {lead.id}] After cleaning: {repr(content_text[:200])}")

            qualification_result = json.loads(content_text)
            print(f"[LEAD {lead.id}] ✓ Parsed JSON successfully!")

            # Store qualification results
            lead.qualification_summary = qualification_result.get("summary", "")
            lead.fit_score = float(qualification_result.get("fit_score", 50))
            lead.qualification_confidence = float(qualification_result.get("confidence", 50))
            lead.last_qualified_at = datetime.now()
            lead.status = LeadStatus.QUALIFIED

            qualified_count += 1
            results.append({
                "lead_id": lead.id,
                "email": lead.email,
                "summary": qualification_result.get("summary"),
                "fit_score": qualification_result.get("fit_score"),
                "confidence": qualification_result.get("confidence")
            })

        except Exception as e:
            print(f"Error qualifying lead {lead.id}: {str(e)}")
            continue

    db.commit()

    return {
        "success": True,
        "qualified_count": qualified_count,
        "results": results,
        "message": f"Qualified {qualified_count} leads using Claude Sonnet 4"
    }


class GenerateContentRequest(BaseModel):
    campaign_id: Optional[int] = None
    prompt_template: Optional[str] = None


class AssignLeadsRequest(BaseModel):
    campaign_id: Optional[int] = None


@app.post("/api/workflows/generate-content")
async def generate_content_workflow(
    request: GenerateContentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate personalized email content (subject + body) for qualified leads using Claude 4"""
    print("========== CONTENT GENERATION START ==========")

    if not AIService:
        raise HTTPException(
            status_code=503,
            detail="AI service not available. Install anthropic: pip install anthropic"
        )

    # Get Anthropic API key from user credentials
    anthropic_cred = db.query(UserCredential).filter(
        UserCredential.user_id == current_user.id,
        UserCredential.service_name == "anthropic"
    ).first()

    if not anthropic_cred:
        raise HTTPException(
            status_code=400,
            detail="Anthropic API key not configured. Please add it in the Integrations page."
        )

    # Decrypt and create AI service
    from auth import decrypt_credential
    anthropic_api_key = decrypt_credential(anthropic_cred.encrypted_value)

    # Get campaign if specified
    campaign = None
    campaign_id = request.campaign_id
    if campaign_id:
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()

    # Get ALL leads for the campaign (not just QUALIFIED)
    query = db.query(Lead)
    if campaign_id:
        query = query.filter(Lead.campaign_id == campaign_id)
    leads = query.all()

    print(f"Found {len(leads)} leads to generate content for")

    generated_count = 0
    results = []

    for lead in leads:
        try:
            print(f"[LEAD {lead.id}] Generating email content...")

            # Build context from lead data
            lead_context = lead.raw_data if lead.raw_data else {
                "email": lead.email,
                "title": lead.title,
                "company_name": lead.company_name,
                "industry": lead.industry,
                "company_size": lead.company_size,
                "location": lead.location,
                "fit_score": lead.fit_score,
                "qualification_summary": lead.qualification_summary
            }

            # Get name from raw_data or lead fields
            first_name = lead.raw_data.get("First Name", lead.first_name) if lead.raw_data else lead.first_name
            if not first_name and lead.raw_data:
                # Try other common name fields
                first_name = lead.raw_data.get("Name", "").split()[0] if lead.raw_data.get("Name") else ""

            # Build campaign context
            campaign_context = ""
            if campaign:
                campaign_context = f"""
Product: {campaign.product_name}
Product Description: {campaign.product_description}
Target Market: {campaign.target_market}
Campaign Goals: {campaign.campaign_description}"""

            # Use custom prompt if provided, otherwise use default
            content_prompt_template = request.prompt_template or """Generate a personalized cold outreach email for this lead.

Lead Information:
{lead_data}

Campaign Context:
{campaign_context}

IMPORTANT: Respond with ONLY a JSON object, no other text or explanation. The JSON must have this exact structure:
{
  "subject": "Personalized, concise subject line (max 60 chars, value-focused)",
  "body": "Email body with 2-3 short paragraphs. Personalize based on their role and company. Include clear value proposition and soft CTA."
}

Guidelines:
- Keep subject under 60 characters
- Make it personal and relevant to their role/company
- Focus on value, not features
- End with a soft question or CTA

Return ONLY the JSON object, nothing else."""

            # Use simple string replacement instead of .format() to avoid issues with braces in data
            prompt = content_prompt_template.replace("{campaign_context}", campaign_context)
            prompt = prompt.replace("{lead_data}", str(lead_context))

            # Call Claude
            from anthropic import Anthropic
            client = Anthropic(api_key=anthropic_api_key)

            response = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1024,
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )

            # Parse response
            import json
            content_text = response.content[0].text.strip()

            # Strip markdown code blocks if present
            if content_text.startswith("```"):
                lines = content_text.split('\n')
                content_text = '\n'.join(lines[1:])
            if content_text.endswith("```"):
                content_text = content_text[:-3].strip()

            # Try to extract JSON if there's extra text
            if "{" in content_text and "}" in content_text:
                start = content_text.index("{")
                end = content_text.rindex("}") + 1
                content_text = content_text[start:end]

            generated = json.loads(content_text)

            # Store in lead
            lead.research_blurb = generated.get("subject", "")
            lead.outreach_snippet = generated.get("body", "")

            generated_count += 1
            results.append({
                "lead_id": lead.id,
                "email": lead.email,
                "name": first_name or lead.email.split('@')[0],
                "company": lead_context.get("company_name") or lead_context.get("Company Name") or "",
                "subject": generated.get("subject"),
                "body": generated.get("body")
            })

            print(f"[LEAD {lead.id}] ✓ Generated content successfully!")

        except Exception as e:
            print(f"[LEAD {lead.id}] Error generating content: {str(e)}")
            import traceback
            traceback.print_exc()
            continue

    db.commit()

    return {
        "success": True,
        "generated_count": generated_count,
        "results": results,  # Return ALL results
        "message": f"Generated email content for {generated_count} leads using Claude Sonnet 4"
    }


@app.post("/api/workflows/assign-leads")
async def assign_leads_workflow(
    request: AssignLeadsRequest,
    db: Session = Depends(get_db)
):
    """Auto-assign leads to SDRs using round-robin distribution"""
    print("========== SDR ASSIGNMENT START ==========")

    # Get campaign if specified
    campaign_id = request.campaign_id

    # Get active SDRs
    sdrs = db.query(SDR).filter(SDR.active == True).all()

    if not sdrs:
        raise HTTPException(
            status_code=400,
            detail="No active SDRs found. Please create SDRs first using the demo data seed endpoint."
        )

    print(f"Found {len(sdrs)} active SDRs")

    # Get ALL leads for the campaign (not yet assigned)
    query = db.query(Lead).filter(Lead.status != LeadStatus.ASSIGNED)
    if campaign_id:
        query = query.filter(Lead.campaign_id == campaign_id)
    leads = query.all()

    print(f"Found {len(leads)} leads to assign")

    if not leads:
        return {
            "success": True,
            "assigned_count": 0,
            "results": [],
            "message": "No leads to assign"
        }

    assigned_count = 0
    results = []

    # Round-robin assignment
    for i, lead in enumerate(leads):
        try:
            sdr = sdrs[i % len(sdrs)]  # Round-robin

            # Create assignment
            assignment = AccountAssignment(
                lead_id=lead.id,
                sdr_id=sdr.id,
                assignment_reason="Auto-assigned via workflow (round-robin)",
                confidence_score=100.0
            )

            db.add(assignment)
            lead.status = LeadStatus.ASSIGNED
            assigned_count += 1

            # Get lead name
            lead_name = ""
            if lead.raw_data:
                lead_name = lead.raw_data.get("First Name", "") + " " + lead.raw_data.get("Last Name", "")
            else:
                lead_name = f"{lead.first_name or ''} {lead.last_name or ''}".strip()

            if not lead_name:
                lead_name = lead.email.split('@')[0]

            results.append({
                "lead_id": lead.id,
                "lead_email": lead.email,
                "lead_name": lead_name,
                "sdr_id": sdr.id,
                "sdr_name": sdr.name,
                "sdr_email": sdr.email
            })

            print(f"[LEAD {lead.id}] Assigned to {sdr.name}")

        except Exception as e:
            print(f"[LEAD {lead.id}] Error assigning lead: {str(e)}")
            continue

    db.commit()

    return {
        "success": True,
        "assigned_count": assigned_count,
        "results": results,
        "message": f"Assigned {assigned_count} leads to {len(sdrs)} SDRs"
    }


# ============= Demo Data Endpoints =============

@app.post("/api/demo/seed-sdrs")
def seed_demo_sdrs(db: Session = Depends(get_db)):
    """Create demo SDRs only (no leads)"""

    # Create demo SDRs
    demo_sdrs = [
        SDR(name="Alice Johnson", email="alice@intercom.com", capacity=50, specialization="SaaS", performance_score=4.5),
        SDR(name="Bob Smith", email="bob@intercom.com", capacity=40, specialization="Enterprise", performance_score=4.0),
        SDR(name="Carol White", email="carol@intercom.com", capacity=60, specialization="Mid-Market", performance_score=3.8),
    ]

    created_count = 0
    for sdr in demo_sdrs:
        existing = db.query(SDR).filter(SDR.email == sdr.email).first()
        if not existing:
            db.add(sdr)
            created_count += 1

    db.commit()

    total_sdrs = db.query(SDR).count()

    return {
        "message": f"Created {created_count} SDRs successfully",
        "sdrs_created": created_count,
        "total_sdrs": total_sdrs
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
