import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:rhockai/features/camera_ai/services/adaptive_rest_service.dart';
import 'package:rhockai/features/camera_ai/session/session_model.dart';

void main() {
  test('WorkoutSession.fromJson supports both SQLite strings and API lists', () {
    final sqliteMap = {
      'id': 'local-uuid-1',
      'exercise_type': 'pushup',
      'start_time': '2026-12-01T10:00:00.000Z',
      'total_reps': 10,
      'correct_reps': 9,
      'average_accuracy': 91.5,
      'shared_to_social': 1,
      'reps_data': jsonEncode([
        {
          'rep_number': 1,
          'accuracy': 95.0,
          'form_issues': [],
          'tempo_score': 88.0,
          'timestamp': '2026-12-01T10:00:05.000Z',
        }
      ]),
    };

    final fromSqlite = WorkoutSession.fromJson(sqliteMap);
    expect(fromSqlite.id, 'local-uuid-1');
    expect(fromSqlite.sharedToSocial, isTrue);
    expect(fromSqlite.reps.length, 1);

    final apiMap = {
      'id': 42,
      'exercise_type': 'squat',
      'start_time': '2026-12-01T11:00:00.000Z',
      'total_reps': 12,
      'correct_reps': 11,
      'average_accuracy': 89.0,
      'shared_to_social': false,
      'reps_data': [
        {
          'rep_number': 1,
          'accuracy': 89.0,
          'form_issues': ['Shallow depth'],
        }
      ],
    };

    final fromApi = WorkoutSession.fromJson(apiMap);
    expect(fromApi.id, '42');
    expect(fromApi.sharedToSocial, isFalse);
    expect(fromApi.reps.first.formIssues, ['Shallow depth']);
  });

  test('AdaptiveRestService scales rest up for low accuracy and fast tempo', () {
    final rest = AdaptiveRestService.calculateAdaptiveRest(
      exerciseType: 'squat',
      performance: const SetPerformanceData(
        averageAccuracy: 65.0,
        previousSetAccuracy: 90.0,
        tempoScore: 50.0,
        tempoTooFast: true,
      ),
    );
    expect(rest, greaterThan(90));
    expect(rest, lessThanOrEqualTo(180));
  });
}
