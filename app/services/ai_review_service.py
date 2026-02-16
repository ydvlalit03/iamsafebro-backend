from datetime import datetime
from typing import Optional
from uuid import UUID
import os
import httpx
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.config import settings
from app.models.deliverable import Deliverable
from app.models.deal import Deal
from app.models.user import User


class AIReviewService:
    """Service for AI-powered deliverable review using Google Gemini."""

    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        self.api_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"

    async def review_deliverable(
        self,
        db: Session,
        deliverable_id: UUID,
        user: User
    ) -> dict:
        """Review a deliverable using Gemini AI."""
        deliverable = db.query(Deliverable).filter(Deliverable.id == deliverable_id).first()
        if not deliverable:
            raise HTTPException(status_code=404, detail="Deliverable not found")

        deal = deliverable.deal

        # Check authorization (client or admin)
        from app.models.user import UserRole
        if deal.client_id != user.id and user.role != UserRole.ADMIN:
            raise HTTPException(status_code=403, detail="Not authorized to request AI review")

        if not self.api_key:
            # Return mock review if no API key
            return self._mock_review(deliverable, deal)

        try:
            return await self._gemini_review(deliverable, deal, db)
        except Exception as e:
            print(f"Gemini API error: {e}")
            # Fallback to mock on error
            return self._mock_review(deliverable, deal)

    async def _gemini_review(self, deliverable: Deliverable, deal: Deal, db: Session) -> dict:
        """Perform actual Gemini AI review."""
        # Build scope context
        scope_context = ""
        if deal.scope_document:
            scope_context = f"Deal scope: {deal.scope_document}"

        prompt = f"""You are reviewing a deliverable for a freelance project.

Project: {deal.title}
Description: {deal.description or 'No description provided'}
{scope_context}

Deliverable submitted: {deliverable.file_name}
Type: {deliverable.file_type or 'Unknown'}
Description: {deliverable.description or 'No description provided'}

Based on the available information, provide:
1. A quality score from 0-100
2. Brief review notes (2-3 sentences)
3. Any concerns or issues

Format your response EXACTLY as:
SCORE: [number]
NOTES: [your review notes]
CONCERNS: [any concerns or "None"]"""

        # Make request to Gemini API
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.api_url}?key={self.api_key}",
                json={
                    "contents": [{
                        "parts": [{
                            "text": prompt
                        }]
                    }],
                    "generationConfig": {
                        "temperature": 0.7,
                        "maxOutputTokens": 500
                    }
                },
                headers={"Content-Type": "application/json"},
                timeout=30.0
            )

            if response.status_code != 200:
                raise Exception(f"Gemini API error: {response.status_code} - {response.text}")

            result = response.json()

        # Extract text from response
        result_text = result["candidates"][0]["content"]["parts"][0]["text"]

        # Parse response
        score = 75  # default
        notes = result_text

        if "SCORE:" in result_text:
            try:
                score_line = [l for l in result_text.split('\n') if 'SCORE:' in l][0]
                score_str = score_line.split(':')[1].strip()
                # Extract just the number
                score = int(''.join(filter(str.isdigit, score_str.split()[0])))
                score = max(0, min(100, score))
            except:
                pass

        if "NOTES:" in result_text:
            try:
                notes_start = result_text.index("NOTES:") + 6
                notes_end = result_text.index("CONCERNS:") if "CONCERNS:" in result_text else len(result_text)
                notes = result_text[notes_start:notes_end].strip()
            except:
                pass

        # Update deliverable
        deliverable.ai_review_score = score
        deliverable.ai_review_notes = notes
        deliverable.ai_reviewed_at = datetime.utcnow()

        db.commit()
        db.refresh(deliverable)

        return {
            "deliverable_id": str(deliverable.id),
            "score": score,
            "notes": notes,
            "reviewed_at": deliverable.ai_reviewed_at.isoformat()
        }

    def _mock_review(self, deliverable: Deliverable, deal: Deal) -> dict:
        """Return mock review for development."""
        import random

        score = random.randint(60, 95)
        notes = [
            "The deliverable appears to meet the basic requirements.",
            "Quality seems acceptable based on the file information provided.",
            "Consider requesting additional details from the freelancer for verification.",
            "The submission looks professional and complete.",
            "Good work overall, meets expectations."
        ]

        return {
            "deliverable_id": str(deliverable.id),
            "score": score,
            "notes": random.choice(notes),
            "reviewed_at": datetime.utcnow().isoformat(),
            "mock": True
        }


ai_review_service = AIReviewService()
