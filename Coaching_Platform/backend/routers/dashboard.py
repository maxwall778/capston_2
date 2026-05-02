from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.db.session import get_db
from backend.core.deps import get_current_user
from backend.db import crud

router = APIRouter(prefix="/users", tags=["dashboard"])

@router.get("/me/dashboard")
def get_dashboard(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    stats = crud.get_dashboard_stats(db, user_id=current_user.user_id)
    if not stats:
        return {
            "avg_document_score": None,
            "avg_interview_score": None,
            "total_count": 0,
            "score_improvement": None,
            "growth_rate": None,
            "history": [],
            "competency_avg": {
                "technical": None,
                "passion": None,
                "communication": None,
                "collaboration": None,
                "problem_solving": None,
            },
        }
    return stats
