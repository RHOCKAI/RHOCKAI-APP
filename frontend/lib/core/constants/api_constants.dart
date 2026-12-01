// API Configuration Constants

class ApiConstants {
  static const String baseUrl = 'https://rhockai-app.onrender.com/api/v1';

  // Auth Endpoints
  static const String login = '/auth/login';
  static const String register = '/auth/register';
  static const String me = '/auth/me';

  // Payment Endpoints
  static const String checkout = '/payments/checkout';
  static const String plans = '/payments/plans';

  // Workout Endpoints
  static const String sessions = '/workouts/sessions';
  static const String exercises = '/workouts/catalogue/exercises';

  // Wearable Health & Readiness Endpoints
  static const String healthMetrics = '/health/metrics';
  static const String healthToday = '/health/today';

  // AI Coach Endpoints
  static const String voiceCommand = '/coach/voice-command';
  static const String sessionDebrief = '/coach/session-debrief';

  // Gamification & Squad Endpoints
  static const String squadChallenges = '/gamification/challenges';

  // Human Coach Portal Endpoints
  static const String flaggedClients = '/coach-dashboard/flagged-clients';
}
