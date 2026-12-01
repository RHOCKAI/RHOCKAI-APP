import 'package:flutter/foundation.dart';
import 'package:health/health.dart';
import '../constants/api_constants.dart';
import '../network/api_client.dart';

class DailyReadinessData {
  final bool hasData;
  final int readinessScore;
  final double intensityMultiplier;
  final String coachingNote;
  final double? sleepHours;
  final int? restingHeartRate;
  final double? hrvMs;

  const DailyReadinessData({
    required this.hasData,
    required this.readinessScore,
    required this.intensityMultiplier,
    required this.coachingNote,
    this.sleepHours,
    this.restingHeartRate,
    this.hrvMs,
  });

  factory DailyReadinessData.fromJson(Map<String, dynamic> json) {
    return DailyReadinessData(
      hasData: json['has_data'] as bool? ?? false,
      readinessScore: (json['readiness_score'] as num?)?.toInt() ?? 85,
      intensityMultiplier:
          (json['intensity_multiplier'] as num?)?.toDouble() ?? 1.0,
      coachingNote: json['coaching_note'] as String? ?? '',
      sleepHours: (json['sleep_duration_hours'] as num?)?.toDouble(),
      restingHeartRate: (json['resting_heart_rate'] as num?)?.toInt(),
      hrvMs: (json['heart_rate_variability'] as num?)?.toDouble(),
    );
  }
}

class HealthService {
  static final HealthService _instance = HealthService._internal();
  factory HealthService() => _instance;

  HealthService._internal();

  bool _isConfigured = false;
  Health? _health;

  final List<HealthDataType> _types = [
    HealthDataType.ACTIVE_ENERGY_BURNED,
    HealthDataType.WORKOUT,
    HealthDataType.HEART_RATE,
    HealthDataType.SLEEP_ASLEEP,
    HealthDataType.RESTING_HEART_RATE,
    HealthDataType.HEART_RATE_VARIABILITY_SDNN,
  ];

  Future<void> initialize() async {
    if (_isConfigured || kIsWeb) {
      return;
    }

    try {
      await Health().configure();
      _health = Health();
      _isConfigured = true;
    } catch (e) {
      debugPrint('Health Service init failed: $e');
    }
  }

  Future<bool> requestPermissions() async {
    if (!_isConfigured || _health == null) {
      await initialize();
      if (!_isConfigured) {
        return false;
      }
    }

    try {
      bool hasPermissions = await _health!.hasPermissions(_types) ?? false;
      if (!hasPermissions) {
        hasPermissions = await _health!.requestAuthorization(_types);
      }
      return hasPermissions;
    } catch (e) {
      debugPrint('Failed to request health permissions: $e');
      return false;
    }
  }

  /// Fetches the latest heart rate from the wearable/health hub
  Future<double?> getLatestHeartRate() async {
    if (!_isConfigured || _health == null) {
      return null;
    }

    try {
      final now = DateTime.now();
      final fiveMinutesAgo = now.subtract(const Duration(minutes: 5));

      final data = await _health!.getHealthDataFromTypes(
        startTime: fiveMinutesAgo,
        endTime: now,
        types: [HealthDataType.HEART_RATE],
      );

      if (data.isEmpty) {
        return null;
      }

      data.sort((a, b) => b.dateTo.compareTo(a.dateTo));
      final latestValue = data.first.value;

      if (latestValue is NumericHealthValue) {
        return latestValue.numericValue.toDouble();
      }
      return null;
    } catch (e) {
      debugPrint('Error fetching heart rate: $e');
      return null;
    }
  }

  /// Syncs sleep, resting heart rate, and HRV with the backend readiness endpoint.
  Future<DailyReadinessData?> syncDailyReadiness(ApiClient apiClient) async {
    double? sleepHours;
    int? restingHr;
    double? hrvMs;

    if (!kIsWeb) {
      try {
        await initialize();
        final hasPerms = _isConfigured && await requestPermissions();
        if (hasPerms && _health != null) {
          final now = DateTime.now();
          final yesterday = now.subtract(const Duration(hours: 24));
          final points = await _health!.getHealthDataFromTypes(
            startTime: yesterday,
            endTime: now,
            types: [
              HealthDataType.SLEEP_ASLEEP,
              HealthDataType.RESTING_HEART_RATE,
              HealthDataType.HEART_RATE_VARIABILITY_SDNN,
            ],
          );

          double sleepMinutes = 0;
          for (final point in points) {
            if (point.type == HealthDataType.SLEEP_ASLEEP &&
                point.value is NumericHealthValue) {
              sleepMinutes +=
                  (point.value as NumericHealthValue).numericValue.toDouble();
            } else if (point.type == HealthDataType.RESTING_HEART_RATE &&
                point.value is NumericHealthValue) {
              restingHr =
                  (point.value as NumericHealthValue).numericValue.round();
            } else if (point.type ==
                    HealthDataType.HEART_RATE_VARIABILITY_SDNN &&
                point.value is NumericHealthValue) {
              hrvMs =
                  (point.value as NumericHealthValue).numericValue.toDouble();
            }
          }
          if (sleepMinutes > 0) {
            sleepHours = double.parse((sleepMinutes / 60.0).toStringAsFixed(1));
          }
        }
      } catch (e) {
        debugPrint('Wearable metric collection warning: $e');
      }
    }

    try {
      if (sleepHours != null || restingHr != null || hrvMs != null) {
        final response = await apiClient.post(
          ApiConstants.healthMetrics,
          data: {
            if (sleepHours != null) 'sleep_duration_hours': sleepHours,
            if (restingHr != null) 'resting_heart_rate': restingHr,
            if (hrvMs != null) 'heart_rate_variability': hrvMs,
          },
        );
        return DailyReadinessData.fromJson(
          response.data as Map<String, dynamic>,
        );
      }

      final response = await apiClient.get(ApiConstants.healthToday);
      return DailyReadinessData.fromJson(
        response.data as Map<String, dynamic>,
      );
    } catch (e) {
      debugPrint('Failed to sync daily readiness: $e');
      return null;
    }
  }

  Future<void> saveWorkout({
    required String exerciseName,
    required double caloriesBurned,
    required DateTime startTime,
    required DateTime endTime,
  }) async {
    if (!_isConfigured || _health == null) {
      return;
    }

    try {
      bool hasPermissions = await requestPermissions();
      if (!hasPermissions) {
        return;
      }

      if (caloriesBurned > 0) {
        await _health!.writeHealthData(
          value: caloriesBurned,
          type: HealthDataType.ACTIVE_ENERGY_BURNED,
          startTime: startTime,
          endTime: endTime,
        );
      }

      await _health!.writeWorkoutData(
        activityType: HealthWorkoutActivityType.CROSS_TRAINING,
        title: 'Rhockai: $exerciseName',
        start: startTime,
        end: endTime,
        totalEnergyBurned: caloriesBurned.toInt(),
        totalEnergyBurnedUnit: HealthDataUnit.KILOCALORIE,
      );

      debugPrint('✅ Successfully saved workout to Apple Health / Google Fit!');
    } catch (e) {
      debugPrint('Failed to save health data: $e');
    }
  }
}
