from simple_salesforce import Salesforce
from typing import Dict, List, Any, Optional
from config import get_settings
from datetime import datetime

settings = get_settings()


class SalesforceService:
    """
    Service to interact with Salesforce for pushing leads and syncing data.
    """

    def __init__(self):
        self.sf = Salesforce(
            username=settings.salesforce_username,
            password=settings.salesforce_password,
            security_token=settings.salesforce_security_token
        )

    def create_lead(self, lead_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new lead in Salesforce.
        """
        try:
            salesforce_lead = {
                "FirstName": lead_data.get("first_name"),
                "LastName": lead_data.get("last_name"),
                "Email": lead_data.get("email"),
                "Phone": lead_data.get("phone"),
                "Title": lead_data.get("title"),
                "Company": lead_data.get("company_name"),
                "Website": lead_data.get("company_domain"),
                "Industry": lead_data.get("industry"),
                "Description": lead_data.get("research_blurb"),
                "LeadSource": lead_data.get("source", "Clay Automation"),
                "Status": "Open - Not Contacted"
            }

            # Add custom fields if available
            if lead_data.get("fit_score"):
                salesforce_lead["Fit_Score__c"] = lead_data["fit_score"]

            if lead_data.get("technologies"):
                salesforce_lead["Technologies__c"] = ", ".join(lead_data["technologies"])

            result = self.sf.Lead.create(salesforce_lead)
            return {"success": True, "salesforce_id": result["id"]}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def create_contact(self, lead_data: Dict[str, Any], account_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Create a contact in Salesforce (used when account already exists).
        """
        try:
            contact_data = {
                "FirstName": lead_data.get("first_name"),
                "LastName": lead_data.get("last_name"),
                "Email": lead_data.get("email"),
                "Phone": lead_data.get("phone"),
                "Title": lead_data.get("title"),
                "LeadSource": lead_data.get("source", "Clay Automation")
            }

            if account_id:
                contact_data["AccountId"] = account_id

            result = self.sf.Contact.create(contact_data)
            return {"success": True, "salesforce_id": result["id"]}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def create_task_for_sdr(
        self,
        lead_id: str,
        sdr_email: str,
        subject: str,
        description: str
    ) -> Dict[str, Any]:
        """
        Create a task in Salesforce assigned to an SDR for follow-up.
        """
        try:
            # Find the user ID from email
            user_query = f"SELECT Id FROM User WHERE Email = '{sdr_email}'"
            user_result = self.sf.query(user_query)

            if user_result["totalSize"] == 0:
                return {"success": False, "error": "SDR not found in Salesforce"}

            user_id = user_result["records"][0]["Id"]

            task_data = {
                "WhoId": lead_id,  # Link to Lead
                "OwnerId": user_id,  # Assign to SDR
                "Subject": subject,
                "Description": description,
                "Status": "Not Started",
                "Priority": "Normal",
                "ActivityDate": datetime.now().date().isoformat()
            }

            result = self.sf.Task.create(task_data)
            return {"success": True, "task_id": result["id"]}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def bulk_create_leads(self, leads: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Bulk create leads in Salesforce for efficiency.
        """
        try:
            salesforce_leads = []
            for lead in leads:
                sf_lead = {
                    "FirstName": lead.get("first_name"),
                    "LastName": lead.get("last_name"),
                    "Email": lead.get("email"),
                    "Phone": lead.get("phone"),
                    "Title": lead.get("title"),
                    "Company": lead.get("company_name"),
                    "Website": lead.get("company_domain"),
                    "Industry": lead.get("industry"),
                    "LeadSource": "Clay Automation",
                    "Status": "Open - Not Contacted"
                }
                salesforce_leads.append(sf_lead)

            result = self.sf.bulk.Lead.insert(salesforce_leads)
            return {
                "success": True,
                "total": len(result),
                "successful": sum(1 for r in result if r["success"]),
                "failed": sum(1 for r in result if not r["success"])
            }

        except Exception as e:
            return {"success": False, "error": str(e)}

    def update_lead_status(self, salesforce_id: str, status: str) -> Dict[str, Any]:
        """
        Update lead status in Salesforce.
        """
        try:
            result = self.sf.Lead.update(salesforce_id, {"Status": status})
            return {"success": True}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def add_to_outreach_campaign(
        self,
        lead_id: str,
        campaign_id: str
    ) -> Dict[str, Any]:
        """
        Add a lead to a Salesforce campaign (for email sequences).
        """
        try:
            campaign_member = {
                "CampaignId": campaign_id,
                "LeadId": lead_id,
                "Status": "Sent"
            }

            result = self.sf.CampaignMember.create(campaign_member)
            return {"success": True, "campaign_member_id": result["id"]}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_lead_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """
        Search for existing lead by email to avoid duplicates.
        """
        try:
            query = f"SELECT Id, FirstName, LastName, Email, Status FROM Lead WHERE Email = '{email}'"
            result = self.sf.query(query)

            if result["totalSize"] > 0:
                return result["records"][0]
            return None

        except Exception as e:
            return None
