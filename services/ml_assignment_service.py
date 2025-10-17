from typing import List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from models import Lead, SDR, AccountAssignment, AssignmentStatus
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity
import pandas as pd


class MLAssignmentService:
    """
    ML-based service for intelligently assigning leads to SDRs.
    Uses multiple factors: SDR capacity, specialization, performance, lead fit score.
    """

    def __init__(self):
        self.scaler = StandardScaler()

    def calculate_fit_score(self, lead: Lead) -> float:
        """
        Calculate a fit score for a lead based on enriched data.
        This is a simplified scoring model - in production, this would be more sophisticated.
        """
        score = 50.0  # Base score

        # Company size scoring
        if lead.company_size:
            size = lead.company_size.lower()
            if "51-200" in size or "201-500" in size:
                score += 20  # Mid-market sweet spot
            elif "501-1000" in size or "1001-5000" in size:
                score += 15
            elif "1-10" in size or "11-50" in size:
                score -= 10  # Too small

        # Industry scoring (example: prefer SaaS/Tech)
        if lead.industry:
            industry = lead.industry.lower()
            if any(keyword in industry for keyword in ["software", "saas", "technology", "internet"]):
                score += 15

        # Funding stage scoring
        if lead.funding_stage:
            stage = lead.funding_stage.lower()
            if any(keyword in stage for keyword in ["series a", "series b", "series c"]):
                score += 10

        # Title scoring (decision makers get higher scores)
        if lead.title:
            title = lead.title.lower()
            if any(keyword in title for keyword in ["ceo", "founder", "vp", "director", "head of"]):
                score += 15
            elif any(keyword in title for keyword in ["manager", "lead"]):
                score += 5

        # Technologies scoring (prefer companies using complementary tech)
        if lead.technologies:
            tech_list = [t.lower() for t in lead.technologies]
            if any(keyword in " ".join(tech_list) for keyword in ["slack", "zendesk", "helpdesk"]):
                score += 10  # Using competitor or complementary products

        return min(max(score, 0), 100)  # Clamp between 0-100

    def get_sdr_load(self, sdr: SDR, db: Session) -> int:
        """
        Calculate current lead load for an SDR.
        """
        active_assignments = db.query(AccountAssignment).filter(
            AccountAssignment.sdr_id == sdr.id,
            AccountAssignment.status == AssignmentStatus.ACTIVE
        ).count()

        return active_assignments

    def calculate_assignment_score(
        self,
        lead: Lead,
        sdr: SDR,
        current_load: int
    ) -> Tuple[float, str]:
        """
        Calculate how well a lead matches an SDR.
        Returns (score, explanation)
        """
        score = 0.0
        reasons = []

        # 1. Capacity check (40% weight)
        capacity_utilization = current_load / sdr.capacity if sdr.capacity > 0 else 1.0
        if capacity_utilization < 0.5:
            capacity_score = 40
            reasons.append("Low workload - has capacity")
        elif capacity_utilization < 0.75:
            capacity_score = 30
            reasons.append("Moderate workload")
        elif capacity_utilization < 0.9:
            capacity_score = 15
            reasons.append("High workload")
        else:
            capacity_score = 0
            reasons.append("At capacity limit")

        score += capacity_score

        # 2. Specialization match (30% weight)
        specialization_score = 0
        if sdr.specialization and lead.industry:
            if sdr.specialization.lower() in lead.industry.lower():
                specialization_score = 30
                reasons.append(f"Industry match: {sdr.specialization}")
            else:
                specialization_score = 10

        score += specialization_score

        # 3. SDR performance (20% weight)
        performance_score = (sdr.performance_score / 5.0) * 20  # Assume 0-5 scale
        if sdr.performance_score > 3.5:
            reasons.append("High performing SDR")
        score += performance_score

        # 4. Lead quality match (10% weight)
        if lead.fit_score:
            if lead.fit_score > 70 and sdr.performance_score > 3.0:
                score += 10
                reasons.append("High-value lead matched to strong SDR")
            elif lead.fit_score < 50:
                score += 5

        explanation = "; ".join(reasons)
        return score, explanation

    def assign_lead_to_sdr(
        self,
        lead: Lead,
        db: Session
    ) -> Tuple[SDR, float, str]:
        """
        Automatically assign a lead to the best-matching SDR.
        Returns (assigned_sdr, confidence_score, explanation)
        """
        # Get all active SDRs
        sdrs = db.query(SDR).filter(SDR.active == True).all()

        if not sdrs:
            raise ValueError("No active SDRs available")

        # Calculate scores for each SDR
        sdr_scores = []
        for sdr in sdrs:
            current_load = self.get_sdr_load(sdr, db)

            # Skip if at capacity
            if current_load >= sdr.capacity:
                continue

            score, explanation = self.calculate_assignment_score(lead, sdr, current_load)
            sdr_scores.append({
                "sdr": sdr,
                "score": score,
                "explanation": explanation
            })

        if not sdr_scores:
            raise ValueError("All SDRs are at capacity")

        # Select the SDR with highest score
        best_match = max(sdr_scores, key=lambda x: x["score"])

        # Normalize confidence score to 0-100
        confidence = min((best_match["score"] / 100) * 100, 100)

        return best_match["sdr"], confidence, best_match["explanation"]

    def batch_assign_leads(
        self,
        leads: List[Lead],
        db: Session
    ) -> List[Dict[str, Any]]:
        """
        Batch assign multiple leads to SDRs, optimizing for load balancing.
        """
        assignments = []

        # Sort leads by fit score (assign high-quality leads first)
        sorted_leads = sorted(
            leads,
            key=lambda l: l.fit_score if l.fit_score else 0,
            reverse=True
        )

        for lead in sorted_leads:
            try:
                sdr, confidence, explanation = self.assign_lead_to_sdr(lead, db)

                # Create assignment
                assignment = AccountAssignment(
                    lead_id=lead.id,
                    sdr_id=sdr.id,
                    assignment_reason=explanation,
                    confidence_score=confidence,
                    status=AssignmentStatus.ACTIVE
                )

                db.add(assignment)
                db.flush()  # Get the assignment ID without committing

                assignments.append({
                    "lead_id": lead.id,
                    "sdr_id": sdr.id,
                    "sdr_name": sdr.name,
                    "confidence": confidence,
                    "explanation": explanation
                })

            except ValueError as e:
                assignments.append({
                    "lead_id": lead.id,
                    "error": str(e)
                })

        db.commit()
        return assignments

    def rebalance_assignments(self, db: Session) -> Dict[str, Any]:
        """
        Rebalance lead assignments across SDRs to optimize distribution.
        This can be run periodically to ensure fair distribution.
        """
        sdrs = db.query(SDR).filter(SDR.active == True).all()

        rebalanced = 0
        for sdr in sdrs:
            current_load = self.get_sdr_load(sdr, db)

            # If SDR is overloaded, try to reassign some leads
            if current_load > sdr.capacity * 0.9:
                # Get this SDR's pending assignments
                assignments = db.query(AccountAssignment).filter(
                    AccountAssignment.sdr_id == sdr.id,
                    AccountAssignment.status == AssignmentStatus.PENDING
                ).limit(5).all()

                for assignment in assignments:
                    # Try to find a better SDR
                    lead = assignment.lead
                    try:
                        new_sdr, confidence, explanation = self.assign_lead_to_sdr(lead, db)

                        if new_sdr.id != sdr.id:
                            assignment.sdr_id = new_sdr.id
                            assignment.assignment_reason = f"Rebalanced: {explanation}"
                            assignment.confidence_score = confidence
                            rebalanced += 1

                    except ValueError:
                        pass  # Keep current assignment

        db.commit()
        return {"rebalanced_count": rebalanced}
