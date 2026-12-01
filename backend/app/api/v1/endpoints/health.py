"""
Wearable & Biometric Readiness endpoints.
Ingests Apple Health / Health Connect metrics into DailyHealthMetric
so AIWorkoutGenerator and CoachDashboardService can auto-regulate intensity.
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.user import User
from app.models.wearable import DailyHealthMetric

router = APIRouter()


class HealthMetricCreate(BaseModel):
    sleep_duration_hours: Optional[float] = Field(None, ge=0.0, le=24.0)
    sleep_quality_score: Optional[int] = Field(None, ge=0, le=100)
    resting_heart_rate: Optional[int] = Field(None, ge=25, le=220)
    heart_rate_variability: Optional[float] = Field(None, ge=0.0, le=300.0)
    readiness_score: Optional[int] = Field(None, ge=0, le=100)
    date: Optional[datetime] = None


class HealthMetricResponse(BaseModel):
    has_data: bool
    date: str
    sleep_duration_hours: Optional[float] = None
    sleep_quality_score: Optional[int] = None
    resting_heart_rate: Optional[int] = None
    heart_rate_variability: Optional[float] = None
    readiness_score: int
    intensity_multiplier: float
    coaching_note: str


def compute_readiness_score(payload: HealthMetricCreate) -> int:
    """Compute a 0-100 readiness score from sleep, resting HR, and HRV."""
    if payload.readiness_score is not None:
        return max(0, min(100, payload.readiness_score))

    components: List[float] = []

    if payload.sleep_duration_hours is not None:
        # 8h+ sleep -> 100, 4h -> 40
        sleep_score = max(20.0, min(100.0, (payload.sleep_duration_hours / 8.0) * 100.0))
        components.append(sleep_score)

    if payload.sleep_quality_score is not None:
        components.append(float(payload.sleep_quality_score))

    if payload.heart_rate_variability is not None:
        # 20ms -> ~40, 65ms+ -> 100
        hrv_score = max(25.0, min(100.0, 20.0 + (payload.heart_rate_variability / 65.0) * 80.0))
        components.append(hrv_score)

    if payload.resting_heart_rate is not None:
        # 50 bpm -> 100, 85 bpm -> 45
        rhr_score = max(30.0, min(100.0, 100.0 - max(0, payload.resting_heart_rate - 52) * 1.6))
        components.append(rhr_score)

    if not components:
        return 85

    return max(0, min(100, round(sum(components) / len(components))))


def _readiness_guidance(score: int) -> tuple[float, str]:
    if score < 50:
        return (
            0.8,
            "Low recovery detected. Today's AI plan automatically scales volume down by 20% to prevent overtraining.",
        )
    if score < 75:
        return (
            0.95,
            "Moderate readiness. Prioritize crisp form and controlled eccentric tempo today.",
        )
    return (
        1.05,
        "High readiness! Your recovery markers support progressive overload today.",
    )


@router.post("/metrics", response_model=HealthMetricResponse)
def upsert_health_metrics(
    payload: HealthMetricCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> HealthMetricResponse:
    """Sync daily wearable metrics (Apple Health / Health Connect) for readiness scoring."""
    target_dt = payload.date or datetime.now(timezone.utc)
    target_date = target_dt.date()
    readiness = compute_readiness_score(payload)

    metric = (
        db.query(DailyHealthMetric)
        .filter(
            DailyHealthMetric.user_id == current_user.id,
            func.date(DailyHealthMetric.date) == target_date,
        )
        .first()
    )

    if metric is None:
        metric = DailyHealthMetric(
            user_id=current_user.id,
            date=target_dt,
            sleep_duration_hours=payload.sleep_duration_hours,
            sleep_quality_score=payload.sleep_quality_score,
            resting_heart_rate=payload.resting_heart_rate,
            heart_rate_variability=payload.heart_rate_variability,
            readiness_score=readiness,
        )
        db.add(metric)
    else:
        if payload.sleep_duration_hours is not None:
            metric.sleep_duration_hours = payload.sleep_duration_hours
        if payload.sleep_quality_score is not None:
            metric.sleep_quality_score = payload.sleep_quality_score
        if payload.resting_heart_rate is not None:
            metric.resting_heart_rate = payload.resting_heart_rate
        if payload.heart_rate_variability is not None:
            metric.heart_rate_variability = payload.heart_rate_variability
        metric.readiness_score = readiness

    db.commit()
    db.refresh(metric)

    multiplier, note = _readiness_guidance(metric.readiness_score)
    return HealthMetricResponse(
        has_data=True,
        date=target_date.isoformat(),
        sleep_duration_hours=metric.sleep_duration_hours,
        sleep_quality_score=metric.sleep_quality_score,
        resting_heart_rate=metric.resting_heart_rate,
        heart_rate_variability=metric.heart_rate_variability,
        readiness_score=metric.readiness_score,
        intensity_multiplier=multiplier,
        coaching_note=note,
    )


@router.get("/today", response_model=HealthMetricResponse)
def get_today_readiness(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> HealthMetricResponse:
    """Return today's wearable readiness score and AI intensity guidance."""
    today = datetime.now(timezone.utc).date()
    metric = (
        db.query(DailyHealthMetric)
        .filter(
            DailyHealthMetric.user_id == current_user.id,
            func.date(DailyHealthMetric.date) == today,
        )
        .first()
    )

    if metric is None:
        return HealthMetricResponse(
            has_data=False,
            date=today.isoformat(),
            readiness_score=85,
            intensity_multiplier=1.0,
            coaching_note="Connect Apple Health or Health Connect to personalize AI intensity to your sleep and HRV.",
        )

    multiplier, note = _readiness_guidance(metric.readiness_score)
    return HealthMetricResponse(
        has_data=True,
        date=today.isoformat(),
        sleep_duration_hours=metric.sleep_duration_hours,
        sleep_quality_score=metric.sleep_quality_score,
        resting_heart_rate=metric.resting_heart_rate,
        heart_rate_variability=metric.heart_rate_variability,
        readiness_score=metric.readiness_score,
        intensity_multiplier=multiplier,
        coaching_note=note,
    )


@router.get("/history", response_model=List[HealthMetricResponse])
def get_health_history(
    days: int = Query(14, ge=1, le=90),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> List[HealthMetricResponse]:
    """Return recent daily biometric readiness entries."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (
        db.query(DailyHealthMetric)
        .filter(
            DailyHealthMetric.user_id == current_user.id,
            DailyHealthMetric.date >= since,
        )
        .order_by(desc(DailyHealthMetric.date))
        .all()
    )
    results: List[HealthMetricResponse] = []
    for row in rows:
        multiplier, note = _readiness_guidance(row.readiness_score)
        results.append(
            HealthMetricResponse(
                has_data=True,
                date=row.date.date().isoformat(),
                sleep_duration_hours=row.sleep_duration_hours,
                sleep_quality_score=row.sleep_quality_score,
                resting_heart_rate=row.resting_heart_rate,
                heart_rate_variability=row.heart_rate_variability,
                readiness_score=row.readiness_score,
                intensity_multiplier=multiplier,
                coaching_note=note,
            )
        )
    return results
