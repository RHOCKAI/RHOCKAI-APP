import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:rhockai/core/config/app_theme.dart';
import 'package:rhockai/features/auth/presentation/providers/auth_provider.dart';

/// Checks if the current user has premium access (paid OR active trial).
/// Since the backend already computes this and returns is_premium=true
/// during the trial, this simply reads the cached user state.
bool hasPremiumAccess(WidgetRef ref) {
  final user = ref.read(currentUserProvider);
  if (user == null) {
    return false;
  }
  return user['is_premium'] == true;
}

/// Returns true if the user is specifically in a free trial (not yet paid).
bool isInFreeTrial(WidgetRef ref) {
  final user = ref.read(currentUserProvider);
  if (user == null) {
    return false;
  }
  return user['is_trial'] == true;
}

/// Returns the number of days left in the trial, or null if not in trial.
int? trialDaysRemaining(WidgetRef ref) {
  final user = ref.read(currentUserProvider);
  if (user == null || user['trial_ends_at'] == null) {
    return null;
  }
  final trialEnd = DateTime.tryParse(user['trial_ends_at']);
  if (trialEnd == null) {
    return null;
  }
  final diff = trialEnd.difference(DateTime.now()).inDays + 1;
  return diff.clamp(0, 7);
}

/// Navigates to /premium paywall if user does NOT have premium access.
/// Returns true if access was granted, false if redirected.
bool requirePremium(BuildContext context, WidgetRef ref) {
  if (hasPremiumAccess(ref)) {
    return true;
  }
  Navigator.pushNamed(context, '/premium');
  return false;
}

/// Compact banner shown on the dashboard when the user is on a free Pro trial.
class TrialBanner extends ConsumerWidget {
  const TrialBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    ref.watch(currentUserProvider);
    if (!isInFreeTrial(ref)) {
      return const SizedBox.shrink();
    }
    final days = trialDaysRemaining(ref);
    final label = days == null
        ? 'PRO TRIAL ACTIVE'
        : days == 1
            ? 'PRO TRIAL · LAST DAY'
            : 'PRO TRIAL · $days DAYS LEFT';

    return GestureDetector(
      onTap: () => Navigator.pushNamed(context, '/premium'),
      child: Container(
        margin: const EdgeInsets.only(bottom: 16),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            colors: [
              AppTheme.neonBlue.withValues(alpha: 0.18),
              const Color(0xFF9C27FF).withValues(alpha: 0.18),
            ],
          ),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: AppTheme.neonBlue.withValues(alpha: 0.4)),
        ),
        child: Row(
          children: [
            const Icon(Icons.auto_awesome, color: AppTheme.neonBlue, size: 18),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                label,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 12,
                  fontWeight: FontWeight.w800,
                  fontFamily: 'Rajdhani',
                  letterSpacing: 1.2,
                ),
              ),
            ),
            const Text(
              'UPGRADE',
              style: TextStyle(
                color: AppTheme.neonBlue,
                fontSize: 11,
                fontWeight: FontWeight.w900,
                fontFamily: 'Rajdhani',
              ),
            ),
            const SizedBox(width: 4),
            const Icon(Icons.arrow_forward_ios_rounded,
                color: AppTheme.neonBlue, size: 12),
          ],
        ),
      ),
    );
  }
}
