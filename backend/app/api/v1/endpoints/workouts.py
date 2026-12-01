"""
Workout Catalogue endpoints
Static exercise reference data — muscle groups, tips, demo media
"""

from fastapi import APIRouter, HTTPException, status, Depends
from typing import List, Optional
from pydantic import BaseModel

from app.api.deps import get_current_active_user
from app.models.user import User
from app.services.exercise_seed import DEFAULT_EXERCISES

router = APIRouter()

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class MuscleGroup(BaseModel):
    name: str
    role: str  # "primary" | "secondary"


class ExerciseDetail(BaseModel):
    id: str
    name: str
    category: str           # "strength" | "cardio" | "flexibility" | "balance"
    difficulty: str         # "beginner" | "intermediate" | "advanced"
    equipment: List[str]
    muscle_groups: List[MuscleGroup]
    instructions: List[str]
    tips: List[str]
    common_mistakes: List[str]
    calories_per_rep: float
    duration_type: str      # "reps" | "time"


# ---------------------------------------------------------------------------
# Static exercise catalogue
# ---------------------------------------------------------------------------

def _build_catalogue_exercises() -> List[ExerciseDetail]:
    """Build full catalogue from DEFAULT_EXERCISES plus supplementary gym lifts."""
    items: List[ExerciseDetail] = []
    for entry in DEFAULT_EXERCISES:
        muscles = entry["muscle_groups"]
        items.append(
            ExerciseDetail(
                id=entry["slug"],
                name=entry["name"],
                category=entry["category"],
                difficulty=entry["difficulty"],
                equipment=entry["equipment"],
                muscle_groups=[
                    MuscleGroup(
                        name=m.title(),
                        role="primary" if idx < 2 else "secondary",
                    )
                    for idx, m in enumerate(muscles)
                ],
                instructions=entry["instructions"],
                tips=entry["tips"],
                common_mistakes=entry["common_mistakes"],
                calories_per_rep=entry["calories_per_rep"],
                duration_type=entry["duration_type"],
            )
        )

    items.extend(
        [
            ExerciseDetail(
                id="bicep_curl",
                name="Bicep Curl",
                category="strength",
                difficulty="beginner",
                equipment=["dumbbells"],
                muscle_groups=[
                    MuscleGroup(name="Biceps", role="primary"),
                    MuscleGroup(name="Forearms", role="secondary"),
                ],
                instructions=[
                    "Stand holding dumbbells at your sides with palms facing forward.",
                    "Keeping your upper arms still, curl the weights toward your shoulders.",
                    "Squeeze your biceps at the top of the movement.",
                    "Slowly lower back to the starting position.",
                ],
                tips=[
                    "Avoid swinging your body to lift the weight.",
                    "Control the descent — the eccentric phase is just as important.",
                ],
                common_mistakes=[
                    "Using momentum / swinging the torso.",
                    "Letting elbows drift forward at the top.",
                    "Rushing the lowering phase.",
                ],
                calories_per_rep=0.2,
                duration_type="reps",
            ),
            ExerciseDetail(
                id="shoulder_press",
                name="Shoulder Press",
                category="strength",
                difficulty="intermediate",
                equipment=["dumbbells"],
                muscle_groups=[
                    MuscleGroup(name="Deltoids", role="primary"),
                    MuscleGroup(name="Triceps", role="secondary"),
                    MuscleGroup(name="Upper Trapezius", role="secondary"),
                ],
                instructions=[
                    "Sit or stand holding dumbbells at shoulder height, palms facing forward.",
                    "Press the weights directly overhead until arms are fully extended.",
                    "Lower back to shoulder height in a controlled manner.",
                ],
                tips=[
                    "Keep your core braced to protect your lower back.",
                    "Don't lock out your elbows with a hard snap at the top.",
                ],
                common_mistakes=[
                    "Arching the lower back excessively.",
                    "Pressing the weights forward instead of directly overhead.",
                ],
                calories_per_rep=0.4,
                duration_type="reps",
            ),
        ]
    )
    return items


EXERCISES: List[ExerciseDetail] = _build_catalogue_exercises()

# Index for fast lookup
_EXERCISE_INDEX = {e.id: e for e in EXERCISES}


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get(
    "/exercises",
    response_model=List[ExerciseDetail],
    summary="Get all supported exercises with detailed instructions",
)
async def list_exercises(
    category: Optional[str] = None,
    difficulty: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
) -> List[ExerciseDetail]:
    """
    Returns the full exercise catalogue.
    Optionally filter by `category` (strength/cardio) or `difficulty`
    (beginner/intermediate/advanced).
    """
    results = list(EXERCISES)
    if category:
        results = [e for e in results if e.category == category.lower()]
    if difficulty:
        results = [e for e in results if e.difficulty == difficulty.lower()]
    return results


@router.get(
    "/exercises/{exercise_id}",
    response_model=ExerciseDetail,
    summary="Get detailed info for a specific exercise",
)
async def get_exercise(
    exercise_id: str,
    current_user: User = Depends(get_current_active_user),
) -> ExerciseDetail:
    """Return full detail for a single exercise by its ID."""
    exercise = _EXERCISE_INDEX.get(exercise_id.lower())
    if not exercise:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Exercise '{exercise_id}' not found. "
                   f"Valid IDs: {sorted(_EXERCISE_INDEX.keys())}",
        )
    return exercise
