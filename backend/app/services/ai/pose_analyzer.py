# app/services/ai/pose_analyzer.py

from typing import Dict, List
import math


class PoseAnalyzer:
    """Analyze supported exercise landmarks and provide a form score.

    The backend performs lightweight validation and score generation while
    the Flutter app handles most of the on-device pose analysis.
    """

    PUSHUP_VARIANTS = {
        "pushup",
        "diamond_pushup",
        "archer_pushup",
        "spiderman_pushup",
        "pike_pushup",
        "tricep_dip",
    }
    SQUAT_LUNGE_VARIANTS = {
        "squat",
        "sumo_squat",
        "jump_squat",
        "pistol_squat",
        "lunge",
        "reverse_lunge",
    }
    PLANK_CORE_VARIANTS = {
        "plank",
        "side_plank",
        "mountain_climber",
        "burpee",
    }
    HINGE_DRIVE_VARIANTS = {
        "glute_bridge",
        "single_leg_deadlift",
        "inchworm",
        "high_knees",
    }

    REQUIRED_KEYPOINTS = {
        **{
            ex: ("left_shoulder", "left_elbow", "left_wrist", "left_hip", "left_knee")
            for ex in PUSHUP_VARIANTS
        },
        **{
            ex: ("left_hip", "left_knee", "left_ankle")
            for ex in SQUAT_LUNGE_VARIANTS
        },
        **{
            ex: ("left_shoulder", "left_hip", "left_knee")
            for ex in (PLANK_CORE_VARIANTS | HINGE_DRIVE_VARIANTS)
        },
    }

    @staticmethod
    def missing_keypoints(
        keypoints: Dict[str, Dict[str, float]], exercise_type: str
    ) -> List[str]:
        required = PoseAnalyzer.REQUIRED_KEYPOINTS.get(
            exercise_type.lower().strip(), ()
        )
        return [name for name in required if name not in keypoints]

    @staticmethod
    def calculate_angle(a: Dict, b: Dict, c: Dict) -> float:
        """Calculate angle between three points in degrees."""
        ba_x = a["x"] - b["x"]
        ba_y = a["y"] - b["y"]
        bc_x = c["x"] - b["x"]
        bc_y = c["y"] - b["y"]

        mag_ba = math.hypot(ba_x, ba_y)
        mag_bc = math.hypot(bc_x, bc_y)
        if mag_ba == 0 or mag_bc == 0:
            return 0.0

        dot_product = ba_x * bc_x + ba_y * bc_y
        cosine = dot_product / (mag_ba * mag_bc)
        cosine = max(-1.0, min(1.0, cosine))
        return math.degrees(math.acos(cosine))

    @staticmethod
    def calculate_accuracy(
        keypoints: Dict[str, Dict[str, float]], exercise_type: str
    ) -> float:
        """Return a 0-100 accuracy score for the given exercise type."""
        exercise_type = (exercise_type or "").lower().strip()
        if exercise_type not in PoseAnalyzer.REQUIRED_KEYPOINTS:
            raise ValueError(
                f"Pose scoring is not supported for exercise '{exercise_type}'."
            )
        if PoseAnalyzer.missing_keypoints(keypoints, exercise_type):
            return 0.0

        if exercise_type in PoseAnalyzer.PUSHUP_VARIANTS:
            elbow_angle = PoseAnalyzer.calculate_angle(
                keypoints["left_shoulder"],
                keypoints["left_elbow"],
                keypoints["left_wrist"],
            )
            hip_angle = PoseAnalyzer.calculate_angle(
                keypoints["left_shoulder"],
                keypoints["left_hip"],
                keypoints["left_knee"],
            )

            score = 100.0
            score -= max(0.0, abs(elbow_angle - 90.0) * 0.5)
            # Pike push-ups naturally have a sharper hip angle (~110-135)
            target_hip = 115.0 if exercise_type == "pike_pushup" else 160.0
            if exercise_type == "tricep_dip":
                target_hip = 100.0
            score -= max(0.0, target_hip - hip_angle) * 0.8
            return max(0.0, min(100.0, score))

        if exercise_type in PoseAnalyzer.SQUAT_LUNGE_VARIANTS:
            knee_angle = PoseAnalyzer.calculate_angle(
                keypoints["left_hip"],
                keypoints["left_knee"],
                keypoints["left_ankle"],
            )
            score = 100.0 - max(0.0, abs(knee_angle - 90.0) * 0.6)
            return max(0.0, min(100.0, score))

        if exercise_type in PoseAnalyzer.PLANK_CORE_VARIANTS:
            body_angle = PoseAnalyzer.calculate_angle(
                keypoints["left_shoulder"],
                keypoints["left_hip"],
                keypoints["left_knee"],
            )
            score = 100.0 - max(0.0, abs(body_angle - 180.0) * 0.4)
            return max(0.0, min(100.0, score))

        if exercise_type in PoseAnalyzer.HINGE_DRIVE_VARIANTS:
            hip_angle = PoseAnalyzer.calculate_angle(
                keypoints["left_shoulder"],
                keypoints["left_hip"],
                keypoints["left_knee"],
            )
            target_angle = 95.0 if exercise_type in {"high_knees", "single_leg_deadlift"} else 170.0
            score = 100.0 - max(0.0, abs(hip_angle - target_angle) * 0.45)
            return max(0.0, min(100.0, score))

        raise ValueError(
            f"Pose scoring is not supported for exercise '{exercise_type}'."
        )

    @staticmethod
    def validate_pushup_form(landmarks: Dict) -> Dict:
        """Validate push-up form."""
        left_elbow_angle = PoseAnalyzer.calculate_angle(
            landmarks["left_shoulder"],
            landmarks["left_elbow"],
            landmarks["left_wrist"],
        )

        hip_angle = PoseAnalyzer.calculate_angle(
            landmarks["left_shoulder"],
            landmarks["left_hip"],
            landmarks["left_knee"],
        )

        issues = []
        if hip_angle < 160:
            issues.append("Keep your back straight")

        accuracy = 100 - (len(issues) * 20)

        return {
            "is_correct": len(issues) == 0,
            "issues": issues,
            "accuracy": max(0, accuracy),
            "angles": {
                "elbow": left_elbow_angle,
                "hip": hip_angle,
            },
        }
