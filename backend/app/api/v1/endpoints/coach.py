from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.user import User
from app.services.ai_coach_service import AICoachService

router = APIRouter()


class VoiceCommandRequest(BaseModel):
    planned_exercise_id: Optional[int] = None
    transcript: str
    current_exercise: Optional[str] = None


class SessionDebriefRequest(BaseModel):
    exercise_type: str
    total_reps: int = Field(0, ge=0)
    correct_reps: int = Field(0, ge=0)
    average_accuracy: float = Field(0.0, ge=0.0, le=100.0)
    average_tempo_score: float = Field(0.0, ge=0.0, le=100.0)
    reps_data: List[Dict[str, Any]] = Field(default_factory=list)


@router.post("/voice-command", response_model=dict)
def process_voice_command(
    request: VoiceCommandRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """Process a voice command from the user during a workout."""
    coach_service = AICoachService(db)
    try:
        return coach_service.process_voice_command(
            user_id=current_user.id,
            planned_exercise_id=request.planned_exercise_id,
            transcript=request.transcript,
            current_exercise=request.current_exercise,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/session-debrief", response_model=dict)
def generate_session_debrief(
    request: SessionDebriefRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """Generate an AI post-workout biomechanical debrief from per-rep telemetry."""
    coach_service = AICoachService(db)
    return coach_service.generate_session_debrief(
        user_id=current_user.id,
        exercise_type=request.exercise_type,
        total_reps=request.total_reps,
        correct_reps=request.correct_reps,
        average_accuracy=request.average_accuracy,
        average_tempo_score=request.average_tempo_score,
        reps_data=request.reps_data,
    )
