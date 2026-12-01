"""Tests for unified 20-exercise support, health readiness, AI coach, squads, coach portal, and security hardening."""

from datetime import datetime, timezone

from app.models import DailyHealthMetric, Exercise, PlannedExercise, ScheduledWorkout, User, WorkoutPlan, WorkoutSession
from app.core.security import create_access_token, get_password_hash
from app.services.exercise_seed import DEFAULT_EXERCISES, ensure_default_exercises
from app.services.lemonsqueezy import LemonSqueezyService


SAMPLE_KEYPOINTS = [
    {"name": "left_shoulder", "x": 0.3, "y": 0.4, "confidence": 0.9},
    {"name": "right_shoulder", "x": 0.7, "y": 0.4, "confidence": 0.9},
    {"name": "left_elbow", "x": 0.3, "y": 0.5, "confidence": 0.9},
    {"name": "left_wrist", "x": 0.3, "y": 0.6, "confidence": 0.9},
    {"name": "left_hip", "x": 0.3, "y": 0.6, "confidence": 0.9},
    {"name": "left_knee", "x": 0.3, "y": 0.75, "confidence": 0.9},
    {"name": "left_ankle", "x": 0.3, "y": 0.9, "confidence": 0.9},
]


def test_all_20_exercises_supported_in_ai_analyze_and_seed(client, auth_headers, db):
    # Ensure default exercises are seeded and verify idempotency
    added = ensure_default_exercises(db)
    assert added == len(DEFAULT_EXERCISES)
    assert ensure_default_exercises(db) == 0

    for ex in DEFAULT_EXERCISES:
        resp = client.post(
            "/api/v1/ai/analyze",
            headers=auth_headers,
            json={"exercise_type": ex["slug"], "keypoints": SAMPLE_KEYPOINTS, "rep_number": 1},
        )
        assert resp.status_code == 200, f"Failed for {ex['slug']}: {resp.text}"
        assert resp.json()["is_valid_pose"] is True


def test_system_fix_database_requires_admin(client, auth_headers):
    resp = client.get("/api/v1/system/fix-database")
    assert resp.status_code == 401

    resp_user = client.get("/api/v1/system/fix-database", headers=auth_headers)
    assert resp_user.status_code == 403


def test_lemonsqueezy_rejects_empty_secret():
    assert LemonSqueezyService.verify_webhook_signature(b"{}", "") is False
    assert LemonSqueezyService.verify_webhook_signature(b"{}", "deadbeef") is False


def test_health_readiness_sync_and_plan_autoregulation(client, auth_headers, db):
    ensure_default_exercises(db)

    # Sync low sleep + high resting HR -> low readiness
    resp = client.post(
        "/api/v1/health/metrics",
        headers=auth_headers,
        json={
            "sleep_duration_hours": 4.0,
            "sleep_quality_score": 35,
            "resting_heart_rate": 85,
            "heart_rate_variability": 18.0,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_data"] is True
    assert data["readiness_score"] < 50
    assert data["intensity_multiplier"] == 0.8

    today_resp = client.get("/api/v1/health/today", headers=auth_headers)
    assert today_resp.status_code == 200
    assert today_resp.json()["readiness_score"] == data["readiness_score"]

    # Today's AI plan should scale sets/reps down due to low readiness
    plan_resp = client.get("/api/v1/workouts/plan/today", headers=auth_headers)
    assert plan_resp.status_code == 200
    exercises = plan_resp.json()["exercises"]
    assert len(exercises) >= 1
    assert exercises[0]["sets"] == 2  # scaled down from 3


def test_ai_coach_freeform_voice_and_session_debrief(client, auth_headers):
    voice_resp = client.post(
        "/api/v1/coach/voice-command",
        headers=auth_headers,
        json={"transcript": "give me a form tip", "current_exercise": "squat"},
    )
    assert voice_resp.status_code == 200
    assert voice_resp.json()["action"] == "form_cue"

    swap_resp = client.post(
        "/api/v1/coach/voice-command",
        headers=auth_headers,
        json={"transcript": "my shoulder hurts, swap exercise", "current_exercise": "pushup"},
    )
    assert swap_resp.status_code == 200
    assert swap_resp.json()["action"] == "swap_exercise"
    assert "exercise_slug" in swap_resp.json()["data"]

    debrief_resp = client.post(
        "/api/v1/coach/session-debrief",
        headers=auth_headers,
        json={
            "exercise_type": "pushup",
            "total_reps": 6,
            "correct_reps": 5,
            "average_accuracy": 86.5,
            "average_tempo_score": 82.0,
            "reps_data": [
                {"rep_number": 1, "accuracy": 95, "form_issues": []},
                {"rep_number": 2, "accuracy": 92, "form_issues": []},
                {"rep_number": 3, "accuracy": 90, "form_issues": []},
                {"rep_number": 4, "accuracy": 82, "form_issues": ["Hips sagging"]},
                {"rep_number": 5, "accuracy": 80, "form_issues": ["Hips sagging"]},
                {"rep_number": 6, "accuracy": 80, "form_issues": []},
            ],
        },
    )
    assert debrief_resp.status_code == 200
    debrief = debrief_resp.json()
    assert debrief["headline"] == "READY FOR PROGRESSION"
    assert debrief["next_target_reps"] >= 6
    assert len(debrief["bullets"]) >= 3


def test_squad_challenges_lifecycle(client, auth_headers, db):
    create_resp = client.post(
        "/api/v1/gamification/challenges",
        headers=auth_headers,
        json={"exercise_type": "pushup", "duration_days": 7, "target_reps": 150},
    )
    assert create_resp.status_code == 200
    challenge = create_resp.json()
    code = challenge["code"]
    assert code.startswith("RHK-")
    assert len(challenge["participants"]) == 1

    # Second user joins and logs progress
    second = User(
        email="squadmate@example.com",
        hashed_password=get_password_hash("MatePass1234"),
        full_name="Squad Mate",
        is_active=True,
    )
    db.add(second)
    db.commit()
    db.refresh(second)
    mate_headers = {
        "Authorization": f"Bearer {create_access_token(data={'sub': second.email})}"
    }

    join_resp = client.post(f"/api/v1/gamification/challenges/{code}/join", headers=mate_headers)
    assert join_resp.status_code == 200
    assert len(join_resp.json()["participants"]) == 2

    prog_resp = client.post(
        f"/api/v1/gamification/challenges/{code}/progress",
        headers=mate_headers,
        json={"reps_completed": 40, "accuracy": 94.5},
    )
    assert prog_resp.status_code == 200
    top = prog_resp.json()["participants"][0]
    assert top["full_name"] == "Squad Mate"
    assert top["total_reps"] == 40


def test_coach_dashboard_flagged_and_adjust_plan(client, auth_headers, db, test_user):
    # Non-admin denied
    assert client.get("/api/v1/coach-dashboard/flagged-clients", headers=auth_headers).status_code == 403

    # Create admin coach
    coach = User(
        email="coach@example.com",
        hashed_password=get_password_hash("CoachPass1234"),
        full_name="Head Coach",
        is_active=True,
        is_admin=True,
    )
    db.add(coach)
    ensure_default_exercises(db)
    pushup = db.query(Exercise).filter(Exercise.slug == "pushup").first()

    # Flag test_user via poor form + low readiness + active plan
    db.add(
        WorkoutSession(
            user_id=test_user.id,
            exercise_type="pushup",
            start_time=datetime.now(timezone.utc),
            total_reps=10,
            average_accuracy=55.0,
        )
    )
    db.add(
        DailyHealthMetric(
            user_id=test_user.id,
            date=datetime.now(timezone.utc),
            readiness_score=40,
        )
    )
    plan = WorkoutPlan(
        user_id=test_user.id,
        name="Test Plan",
        focus="chest",
        start_date=datetime.now(timezone.utc),
        is_active=True,
    )
    db.add(plan)
    db.flush()
    workout = ScheduledWorkout(
        plan_id=plan.id,
        day_number=1,
        name="Day 1",
        focus_muscle_groups=["chest"],
    )
    db.add(workout)
    db.flush()
    pe = PlannedExercise(
        scheduled_workout_id=workout.id,
        exercise_id=pushup.id,
        order=1,
        target_sets=3,
        target_reps=12,
    )
    db.add(pe)
    db.commit()

    coach_headers = {
        "Authorization": f"Bearer {create_access_token(data={'sub': coach.email})}"
    }
    flagged_resp = client.get("/api/v1/coach-dashboard/flagged-clients", headers=coach_headers)
    assert flagged_resp.status_code == 200
    flagged = flagged_resp.json()
    assert any(item["user_id"] == test_user.id for item in flagged)

    adj_resp = client.post(
        f"/api/v1/coach-dashboard/clients/{test_user.id}/adjust-plan",
        headers=coach_headers,
        json={"rep_delta": -3},
    )
    assert adj_resp.status_code == 200
    assert adj_resp.json()["new_target_reps"] == 9


def test_password_reset_token_cannot_authenticate_api(client, test_user):
    reset_token = create_access_token(
        data={"sub": test_user.email, "type": "password_reset"}
    )
    resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {reset_token}"},
    )
    assert resp.status_code == 401


def test_premium_endpoints_require_active_trial_or_subscription(
    client, free_user_headers
):
    assert client.get("/api/v1/workouts/plan/today", headers=free_user_headers).status_code == 403
    assert client.get("/api/v1/health/today", headers=free_user_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/coach/voice-command",
            headers=free_user_headers,
            json={"transcript": "give me a tip"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/coach/session-debrief",
            headers=free_user_headers,
            json={"exercise_type": "pushup", "total_reps": 5},
        ).status_code
        == 403
    )
