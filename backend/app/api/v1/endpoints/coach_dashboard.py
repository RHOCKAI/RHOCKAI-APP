from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Any, List, Dict

from app.core.database import get_db
from app.api.deps import get_admin_user
from app.models.user import User
from app.services.coach_dashboard_service import CoachDashboardService
from app.services.notifications import notification_manager

router = APIRouter()


class CoachNudgeRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)


class CoachAdjustPlanRequest(BaseModel):
    rep_delta: int = Field(-2, ge=-20, le=20)


@router.get("/flagged-clients", response_model=List[Dict[str, Any]])
def get_flagged_clients(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
) -> Any:
    """Retrieve clients who require coach intervention."""
    dashboard_service = CoachDashboardService(db)
    try:
        return dashboard_service.get_flagged_clients(coach_id=current_user.id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/clients/{client_id}/nudge", response_model=dict)
async def nudge_client(
    client_id: int,
    payload: CoachNudgeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
) -> Any:
    """Send a real-time coaching nudge over WebSocket to a flagged client."""
    client = db.query(User).filter(User.id == client_id).first()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")

    await notification_manager.send_personal_message(
        {
            "type": "coach_nudge",
            "coach_name": current_user.full_name or "Your Coach",
            "message": payload.message,
        },
        client_id,
    )
    return {"status": "sent", "client_id": client_id, "message": payload.message}


@router.post("/clients/{client_id}/adjust-plan", response_model=dict)
def adjust_client_plan(
    client_id: int,
    payload: CoachAdjustPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
) -> Any:
    """Adjust reps on a client's next uncompleted planned exercise."""
    dashboard_service = CoachDashboardService(db)
    try:
        return dashboard_service.adjust_client_target(
            client_id=client_id, rep_delta=payload.rep_delta
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
