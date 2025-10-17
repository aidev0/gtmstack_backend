import anthropic
from typing import Dict, List, Any, Optional


class AIService:
    """
    Service for AI-powered research and outreach generation using Claude.
    """

    def __init__(self, api_key: str):
        self.client = anthropic.Anthropic(api_key=api_key)

    def generate_research_blurb(self, lead_data: Dict[str, Any]) -> str:
        """
        Generate a personalized research blurb about a lead/company.
        This helps SDRs understand the account context quickly.
        """
        prompt = f"""Generate a concise research blurb (2-3 sentences) about this lead for a sales development rep:

Name: {lead_data.get('first_name')} {lead_data.get('last_name')}
Title: {lead_data.get('title')}
Company: {lead_data.get('company_name')}
Industry: {lead_data.get('industry')}
Company Size: {lead_data.get('company_size')}
Technologies: {', '.join(lead_data.get('technologies', [])) if lead_data.get('technologies') else 'N/A'}
Funding Stage: {lead_data.get('funding_stage', 'N/A')}

Focus on: Why this is a good fit for Intercom (a customer support/messaging platform), key pain points they might have, and any relevant context about their company."""

        message = self.client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}]
        )

        return message.content[0].text

    def generate_outreach_snippet(self, lead_data: Dict[str, Any]) -> str:
        """
        Generate a personalized outreach email opening for this lead.
        """
        prompt = f"""Write a personalized opening paragraph (2-3 sentences) for a cold outreach email to this prospect:

Name: {lead_data.get('first_name')} {lead_data.get('last_name')}
Title: {lead_data.get('title')}
Company: {lead_data.get('company_name')}
Industry: {lead_data.get('industry')}
Company Size: {lead_data.get('company_size')}
Technologies: {', '.join(lead_data.get('technologies', [])) if lead_data.get('technologies') else 'N/A'}
Location: {lead_data.get('location', 'N/A')}

Context: We're reaching out from Intercom, a customer messaging platform that helps mid-market companies provide better customer support and engagement.

Make it:
- Personalized and relevant to their role/company
- Natural and conversational (not salesy)
- Focused on a potential pain point or opportunity
- Brief and to the point"""

        message = self.client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=150,
            messages=[{"role": "user", "content": prompt}]
        )

        return message.content[0].text

    def enrich_lead_with_ai(self, lead_data: Dict[str, Any]) -> Dict[str, str]:
        """
        Generate both research blurb and outreach snippet for a lead.
        """
        return {
            "research_blurb": self.generate_research_blurb(lead_data),
            "outreach_snippet": self.generate_outreach_snippet(lead_data)
        }

    async def chat_with_tools(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Chat with Claude using tool calling for the chat interface.
        This allows Claude to interact with the API (get leads, create assignments, etc.)
        """
        response = self.client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=4096,
            tools=tools,
            messages=messages
        )

        return {
            "content": response.content,
            "stop_reason": response.stop_reason,
            "usage": {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens
            }
        }

    def batch_generate_content(self, leads: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Batch generate AI content for multiple leads.
        """
        enriched_leads = []

        for lead in leads:
            try:
                ai_content = self.enrich_lead_with_ai(lead)
                lead_with_ai = {
                    **lead,
                    "research_blurb": ai_content["research_blurb"],
                    "outreach_snippet": ai_content["outreach_snippet"]
                }
                enriched_leads.append(lead_with_ai)

            except Exception as e:
                # If AI generation fails, continue without AI content
                lead_with_ai = {**lead, "ai_error": str(e)}
                enriched_leads.append(lead_with_ai)

        return enriched_leads
