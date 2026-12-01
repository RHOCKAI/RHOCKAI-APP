import 'package:flutter_test/flutter_test.dart';
import 'package:rhockai/core/constants/api_constants.dart';
import 'package:rhockai/core/constants/exercises.dart';

void main() {
  test('Exercise catalogue exposes 20 bodyweight exercises with valid targets', () {
    expect(Exercises.allExercises.length, 20);
    for (final ex in Exercises.allExercises) {
      expect(ex.id.isNotEmpty, isTrue);
      expect(ex.defaultReps, greaterThan(0));
      expect(ex.defaultSets, greaterThan(0));
    }
  });

  test('API constants point to /workouts/sessions and new coach/health routes', () {
    expect(ApiConstants.sessions, '/workouts/sessions');
    expect(ApiConstants.healthMetrics, '/health/metrics');
    expect(ApiConstants.voiceCommand, '/coach/voice-command');
    expect(ApiConstants.sessionDebrief, '/coach/session-debrief');
    expect(ApiConstants.squadChallenges, '/gamification/challenges');
  });
}
