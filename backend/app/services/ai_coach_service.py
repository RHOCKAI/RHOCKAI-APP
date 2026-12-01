from datetime import datetime, timezone
import json
import logging
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.wearable import DailyHealthMetric
from app.models.workout_plan import PlannedExercise, ScheduledWorkout, WorkoutPlan
from app.services.ai_workout_generator import AIWorkoutGenerator
from app.services.exercise_seed import DEFAULT_EXERCISES

logger = logging.getLogger(__name__)


class AICoachService:
    """Handles real-time voice commands and post-workout biomechanical debriefs."""

    def __init__(self, db: Session):
        self.db = db
        self.workout_generator = AIWorkoutGenerator(db)

    def process_voice_command(
        self,
        user_id: int,
        planned_exercise_id: Optional[int],
        transcript: str,
        current_exercise: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Parse a user voice transcript and return an actionable coaching directive."""
        cleaned = transcript.lower().strip()
        if not cleaned:
            return {
                "action": "motivate",
                "message": "I didn't catch that. Keep breathing steadily and stay locked into your form!",
                "data": None,
            }

        if planned_exercise_id is not None:
            owned_exercise = (
                self.db.query(PlannedExercise.id)
                .join(ScheduledWorkout)
                .join(WorkoutPlan)
                .filter(
                    PlannedExercise.id == planned_exercise_id,
                    WorkoutPlan.user_id == user_id,
                )
                .first()
            )
            if not owned_exercise:
                return {"action": "error", "message": "Exercise not found."}

        # 1. Reduce Difficulty / Weight / Reps
        if any(
            phrase in cleaned
            for phrase in [
                "too heavy",
                "can't do",
                "too hard",
                "reduce weight",
                "lighter",
                "fewer reps",
                "drop reps",
                "too many",
            ]
        ):
            if planned_exercise_id is not None:
                return self._handle_reduce_difficulty(planned_exercise_id)
            return {
                "action": "reduce_reps",
                "message": "Got it — let's trim the target by 20% and prioritize textbook form.",
                "data": {"scale_factor": 0.8},
            }

        # 2. Pain / Injury / Swap Exercise
        if any(
            phrase in cleaned
            for phrase in [
                "hurts",
                "pain",
                "swap",
                "different exercise",
                "adapt",
                "switch",
            ]
        ):
            if planned_exercise_id is not None:
                return self._handle_swap_exercise(planned_exercise_id, user_id)
            return self._suggest_freeform_swap(current_exercise)

        # 3. Increase Difficulty
        if any(
            phrase in cleaned
            for phrase in [
                "too easy",
                "too light",
                "more weight",
                "heavier",
                "harder",
                "add reps",
            ]
        ):
            if planned_exercise_id is not None:
                return self._handle_increase_difficulty(planned_exercise_id)
            return {
                "action": "increase_reps",
                "message": "Love the energy! Adding 20% more reps — keep your tempo controlled.",
                "data": {"scale_factor": 1.2},
            }

        # 4. Rest / Fatigue
        if any(phrase in cleaned for phrase in ["rest", "break", "tired", "water", "pause"]):
            return {
                "action": "add_rest",
                "message": "Take 30 extra seconds to bring your heart rate down and reset your breathing.",
                "data": {"extra_seconds": 30},
            }

        # 5. Form Cue Request
        if any(phrase in cleaned for phrase in ["form", "posture", "tip", "cue", "how"]):
            tip = self._lookup_exercise_tip(current_exercise)
            return {
                "action": "form_cue",
                "message": tip,
                "data": {"exercise_type": current_exercise},
            }

        # 6. Optional Gemini LLM Response for conversational questions
        llm_reply = self._try_gemini_coach(cleaned, current_exercise)
        if llm_reply:
            return {
                "action": "motivate",
                "message": llm_reply,
                "data": None,
            }

        return {
            "action": "motivate",
            "message": "You're doing great! Brace your core, control the lowering phase, and drive cleanly through every rep.",
            "data": None,
        }

    def generate_session_debrief(
        self,
        user_id: int,
        exercise_type: str,
        total_reps: int,
        correct_reps: int,
        average_accuracy: float,
        average_tempo_score: float,
        reps_data: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Analyze per-rep telemetry + today's readiness to generate a coaching debrief."""
        today = datetime.now(timezone.utc).date()
        readiness_row = (
            self.db.query(DailyHealthMetric)
            .filter(
                DailyHealthMetric.user_id == user_id,
                func.date(DailyHealthMetric.date) == today,
            )
            .first()
        )
        readiness = readiness_row.readiness_score if readiness_row else None

        bullets: List[str] = []

        # 1. Early vs Late Rep Fatigue Analysis
        if len(reps_data) >= 4:
            mid = len(reps_data) // 2
            first_half = [float(r.get("accuracy", average_accuracy)) for r in reps_data[:mid]]
            second_half = [float(r.get("accuracy", average_accuracy)) for r in reps_data[mid:]]
            early_avg = sum(first_half) / len(first_half)
            late_avg = sum(second_half) / len(second_half)
            delta = early_avg - late_avg
            if delta >= 8.0:
                bullets.append(
                    f"Fatigue drift detected: form averaged {early_avg:.0f}% on early reps and dropped to {late_avg:.0f}% late in the set."
                )
            elif late_avg >= early_avg:
                bullets.append(
                    f"Strong endurance finish: form held steady ({late_avg:.0f}%) through your final reps."
                )
            else:
                bullets.append(
                    f"Consistent execution from rep 1 to {total_reps} with {average_accuracy:.0f}% mean accuracy."
                )
        else:
            bullets.append(
                f"Completed {correct_reps}/{total_reps} clean reps at {average_accuracy:.0f}% average accuracy."
            )

        # 2. Recurring Form Issues
        issue_counts: Dict[str, int] = {}
        for rep in reps_data:
            for issue in rep.get("form_issues") or []:
                text = str(issue).strip()
                if text:
                    issue_counts[text] = issue_counts.get(text, 0) + 1
        if issue_counts:
            top_issue, count = max(issue_counts.items(), key=lambda kv: kv[1])
            bullets.append(
                f"Primary correction ({count}x): {top_issue}"
            )
        else:
            bullets.append(
                "Zero critical biomechanical faults flagged during tracked repetitions."
            )

        # 3. Tempo & Readiness Prescription
        if average_tempo_score > 0 and average_tempo_score < 65:
            bullets.append(
                f"Tempo score was {average_tempo_score:.0f}/100 — slow down the eccentric (lowering) phase to 2–3 seconds for better muscle tension."
            )
        elif readiness is not None and readiness < 55:
            bullets.append(
                f"Today's wearable readiness is {readiness}/100 — prioritize hydration, sleep, and keep tomorrow's volume lighter."
            )
        else:
            bullets.append(
                "Tempo control and joint pacing are well aligned for progressive overload next session."
            )

        # Next target recommendation
        if average_accuracy >= 85 and total_reps > 0:
            next_target_reps = max(total_reps + 1, int(round(total_reps * 1.1)))
            headline = "READY FOR PROGRESSION"
        elif average_accuracy >= 70:
            next_target_reps = max(1, total_reps)
            headline = "SOLID BASELINE · REFINE CONTROL"
        else:
            next_target_reps = max(1, int(round(total_reps * 0.9)))
            headline = "PRIORITIZE FORM CALIBRATION"

        focus_cue = self._lookup_exercise_tip(exercise_type)
        summary = (
            f"You nailed {correct_reps} of {total_reps} {exercise_type.replace('_', ' ')} reps "
            f"({average_accuracy:.1f}% accuracy)."
        )

        # Optional LLM polish if GEMINI_API_KEY is configured
        llm_summary = self._try_gemini_debrief(
            exercise_type=exercise_type,
            summary=summary,
            bullets=bullets,
            readiness=readiness,
        )
        if llm_summary:
            summary = llm_summary

        return {
            "headline": headline,
            "summary": summary,
            "bullets": bullets,
            "next_target_reps": next_target_reps,
            "focus_cue": focus_cue,
            "readiness_score": readiness,
        }

    def _suggest_freeform_swap(self, current_exercise: Optional[str]) -> Dict[str, Any]:
        slug = (current_exercise or "pushup").lower().strip()
        current_entry = next((e for e in DEFAULT_EXERCISES if e["slug"] == slug), None)
        target_muscles = set(current_entry["muscle_groups"]) if current_entry else {"chest"}

        candidate = next(
            (
                e
                for e in DEFAULT_EXERCISES
                if e["slug"] != slug and target_muscles.intersection(e["muscle_groups"])
            ),
            DEFAULT_EXERCISES[0],
        )
        return {
            "action": "swap_exercise",
            "message": f"Got it. Switching to {candidate['name']} to keep working the same muscles comfortably.",
            "data": {
                "exercise_slug": candidate["slug"],
                "exercise_name": candidate["name"],
                "target_reps": candidate["default_reps"],
            },
        }

    def _lookup_exercise_tip(self, exercise_type: Optional[str]) -> str:
        slug = (exercise_type or "").lower().strip()
        for entry in DEFAULT_EXERCISES:
            if entry["slug"] == slug and entry.get("tips"):
                return f"{entry['name']} cue: {entry['tips'][0]}"
        return "Keep your spine neutral, brace your core, and control every repetition."

    def _try_gemini_coach(self, transcript: str, exercise: Optional[str]) -> Optional[str]:
        if not settings.GEMINI_API_KEY:
            return None
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
            )
            prompt = (
                "You are Rhockai, a concise real-time biomechanical fitness coach. "
                f"The athlete is currently doing {exercise or 'a bodyweight workout'} and said: "
                f'"{transcript}". Reply in 1-2 short, actionable spoken sentences.'
            )
            with httpx.Client(timeout=5.0) as client:
                resp = client.post(
                    url,
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
            if resp.status_code == 200:
                data = resp.json()
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                return text or None
        except Exception as exc:
            logger.debug(f"Gemini voice coach fallback triggered: {exc}")
        return None

    def _try_gemini_debrief(
        self,
        exercise_type: str,
        summary: str,
        bullets: List[str],
        readiness: Optional[int],
    ) -> Optional[str]:
        if not settings.GEMINI_API_KEY:
            return None
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
            )
            prompt = (
                "Summarize this workout telemetry in 2 crisp, motivating coaching sentences.\n"
                f"Exercise: {exercise_type}\n"
                f"Stats: {summary}\n"
                f"Findings: {json.dumps(bullets)}\n"
                f"Wearable Readiness: {readiness}"
            )
            with httpx.Client(timeout=5.0) as client:
                resp = client.post(
                    url,
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
            if resp.status_code == 200:
                data = resp.json()
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                return text or None
        except Exception as exc:
            logger.debug(f"Gemini debrief fallback triggered: {exc}")
        return None

    def _handle_reduce_difficulty(self, planned_exercise_id: int) -> Dict[str, Any]:
        ex = (
            self.db.query(PlannedExercise)
            .filter(PlannedExercise.id == planned_exercise_id)
            .first()
        )
        if not ex:
            return {"action": "error", "message": "Exercise not found."}

        if ex.target_weight_kg and ex.target_weight_kg > 5:
            new_weight = max(1, int(ex.target_weight_kg * 0.9))
            ex.target_weight_kg = new_weight
            self.db.commit()
            return {
                "action": "update_weight",
                "message": f"I hear you. Let's drop the weight down to {new_weight} kg. Focus on your form.",
                "data": {"new_weight": new_weight},
            }

        new_reps = max(1, int(ex.target_reps * 0.8))
        ex.target_reps = new_reps
        self.db.commit()
        return {
            "action": "update_reps",
            "message": f"No problem. Let's reduce the target to {new_reps} reps. Quality over quantity.",
            "data": {"new_reps": new_reps},
        }

    def _handle_swap_exercise(
        self, planned_exercise_id: int, user_id: int
    ) -> Dict[str, Any]:
        try:
            new_ex = self.workout_generator.adapt_exercise_for_equipment(
                planned_exercise_id,
                user_id=user_id,
            )
            return {
                "action": "swap_exercise",
                "message": f"Got it. Let's switch to {new_ex.exercise.name} to target the same muscles without the discomfort.",
                "data": {
                    "exercise_id": new_ex.exercise.id,
                    "exercise_slug": new_ex.exercise.slug,
                    "exercise_name": new_ex.exercise.name,
                    "target_reps": new_ex.target_reps,
                },
            }
        except Exception:
            return {
                "action": "motivate",
                "message": "I couldn't find a good substitute right now. Let's just rest for a minute and skip this one.",
                "data": None,
            }

    def _handle_increase_difficulty(self, planned_exercise_id: int) -> Dict[str, Any]:
        ex = (
            self.db.query(PlannedExercise)
            .filter(PlannedExercise.id == planned_exercise_id)
            .first()
        )
        if not ex:
            return {"action": "error", "message": "Exercise not found."}

        if ex.target_weight_kg:
            new_weight = int(ex.target_weight_kg * 1.1) + 1
            ex.target_weight_kg = new_weight
            self.db.commit()
            return {
                "action": "update_weight",
                "message": f"Love the energy! Let's bump that up to {new_weight} kg. Let's work!",
                "data": {"new_weight": new_weight},
            }

        new_reps = int(ex.target_reps * 1.2)
        ex.target_reps = new_reps
        self.db.commit()
        return {
            "action": "update_reps",
            "message": f"Too easy? Alright, let's push it to {new_reps} reps. Show me what you've got!",
            "data": {"new_reps": new_reps},
        }
