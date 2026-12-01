import '../pose/pose_landmark_model.dart';
import 'angle_calculator.dart';

/// 🧠 Exercise Classifier
///
/// Uses biomechanical geometry heuristics to automatically identify the
/// exercise being performed based on pose orientation and joint angles.
class ExerciseClassifier {
  /// Detect the most likely exercise type
  static String? detectExercise(PoseLandmarks pose) {
    if (_isSidePlankPattern(pose)) {
      return 'side_plank';
    }
    if (_isPikePushupPattern(pose)) {
      return 'pike_pushup';
    }
    if (_isPlankPattern(pose)) {
      return 'plank';
    }
    if (_isPushupPattern(pose)) {
      return 'pushup';
    }
    if (_isGluteBridgePattern(pose)) {
      return 'glute_bridge';
    }
    if (_isHighKneesPattern(pose)) {
      return 'high_knees';
    }
    if (_isLungePattern(pose)) {
      return 'lunge';
    }
    if (_isSquatPattern(pose)) {
      return 'squat';
    }

    return null;
  }

  static bool _isSidePlankPattern(PoseLandmarks pose) {
    final shoulderDiffY = (pose.leftShoulder.y - pose.rightShoulder.y).abs();
    final shoulderDiffX = (pose.leftShoulder.x - pose.rightShoulder.x).abs();
    final ankleY = (pose.leftAnkle.y + pose.rightAnkle.y) / 2;
    final hipY = (pose.leftHip.y + pose.rightHip.y) / 2;
    final isHorizontal = (hipY - ankleY).abs() < 0.25;
    final stackedShoulders = shoulderDiffY > 0.12 && shoulderDiffX < 0.12;
    return isHorizontal && stackedShoulders;
  }

  static bool _isPikePushupPattern(PoseLandmarks pose) {
    final shoulderY = (pose.leftShoulder.y + pose.rightShoulder.y) / 2;
    final hipY = (pose.leftHip.y + pose.rightHip.y) / 2;
    final ankleY = (pose.leftAnkle.y + pose.rightAnkle.y) / 2;
    final elbowAngle = AngleCalculator.getAverageElbowAngle(pose);
    // Hips clearly higher (smaller Y) than both shoulders and ankles
    return hipY < shoulderY - 0.12 && hipY < ankleY - 0.12 && elbowAngle < 155;
  }

  static bool _isPlankPattern(PoseLandmarks pose) {
    final hipAngle = AngleCalculator.getHipAngle(pose);
    final shoulderY = (pose.leftShoulder.y + pose.rightShoulder.y) / 2;
    final ankleY = (pose.leftAnkle.y + pose.rightAnkle.y) / 2;
    final elbowAngle = AngleCalculator.getAverageElbowAngle(pose);

    final isHorizontal = (shoulderY - ankleY).abs() < 0.3;
    final isStraight = (hipAngle - 180).abs() < 20;

    return isHorizontal && isStraight && elbowAngle >= 150;
  }

  static bool _isPushupPattern(PoseLandmarks pose) {
    final shoulderY = (pose.leftShoulder.y + pose.rightShoulder.y) / 2;
    final ankleY = (pose.leftAnkle.y + pose.rightAnkle.y) / 2;

    final isHorizontal = (shoulderY - ankleY).abs() < 0.4;
    final elbowAngle = AngleCalculator.getAverageElbowAngle(pose);

    return isHorizontal && (elbowAngle < 150);
  }

  static bool _isGluteBridgePattern(PoseLandmarks pose) {
    final shoulderY = (pose.leftShoulder.y + pose.rightShoulder.y) / 2;
    final ankleY = (pose.leftAnkle.y + pose.rightAnkle.y) / 2;
    final kneeY = (pose.leftKnee.y + pose.rightKnee.y) / 2;
    final kneeAngle = AngleCalculator.getAverageKneeAngle(pose);

    // Shoulders and ankles near ground level, knees elevated above ankles
    final lowTorso = (shoulderY - ankleY).abs() < 0.25;
    final elevatedKnees = kneeY < ankleY - 0.12;
    return lowTorso && elevatedKnees && kneeAngle < 130;
  }

  static bool _isHighKneesPattern(PoseLandmarks pose) {
    final shoulderY = (pose.leftShoulder.y + pose.rightShoulder.y) / 2;
    final ankleY = (pose.leftAnkle.y + pose.rightAnkle.y) / 2;
    final isVertical = shoulderY < ankleY - 0.4;

    final leftKneeAngle = AngleCalculator.getKneeAngle(pose, leftSide: true);
    final rightKneeAngle = AngleCalculator.getKneeAngle(pose, leftSide: false);
    final asymmetricLift = (leftKneeAngle - rightKneeAngle).abs() > 35;

    return isVertical && asymmetricLift && (leftKneeAngle < 110 || rightKneeAngle < 110);
  }

  static bool _isLungePattern(PoseLandmarks pose) {
    final shoulderY = (pose.leftShoulder.y + pose.rightShoulder.y) / 2;
    final ankleY = (pose.leftAnkle.y + pose.rightAnkle.y) / 2;
    final isVertical = shoulderY < ankleY - 0.35;
    final ankleSpread = (pose.leftAnkle.x - pose.rightAnkle.x).abs();
    final kneeAngle = AngleCalculator.getAverageKneeAngle(pose);
    return isVertical && ankleSpread > 0.25 && kneeAngle < 145;
  }

  static bool _isSquatPattern(PoseLandmarks pose) {
    final shoulderY = (pose.leftShoulder.y + pose.rightShoulder.y) / 2;
    final ankleY = (pose.leftAnkle.y + pose.rightAnkle.y) / 2;

    final isVertical = shoulderY < ankleY - 0.4;
    final kneeAngle = AngleCalculator.getAverageKneeAngle(pose);

    return isVertical && (kneeAngle < 160);
  }
}
