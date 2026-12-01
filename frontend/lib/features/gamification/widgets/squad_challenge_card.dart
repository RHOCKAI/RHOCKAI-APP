import 'package:flutter/material.dart';
import 'package:share_plus/share_plus.dart';
import '../../../core/config/app_theme.dart';
import '../../../core/constants/api_constants.dart';
import '../../../core/constants/exercises.dart';
import '../../../core/network/api_client.dart';

class SquadChallengeCard extends StatefulWidget {
  const SquadChallengeCard({super.key});

  @override
  State<SquadChallengeCard> createState() => _SquadChallengeCardState();
}

class _SquadChallengeCardState extends State<SquadChallengeCard> {
  final ApiClient _apiClient = ApiClient();
  List<Map<String, dynamic>> _challenges = [];

  @override
  void initState() {
    super.initState();
    _loadChallenges();
  }

  Future<void> _loadChallenges() async {
    try {
      final resp = await _apiClient.get(ApiConstants.squadChallenges);
      if (mounted && resp.data is List) {
        setState(() {
          _challenges = (resp.data as List)
              .map((e) => Map<String, dynamic>.from(e as Map))
              .toList();
        });
      }
    } catch (_) {
      // Silent fallback if offline or not yet authenticated
    }
  }

  void _openChallengeCreator(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (context) => _ChallengeCreatorSheet(
        onChallengeCreated: () => _loadChallenges(),
      ),
    );
  }

  Future<void> _openJoinDialog() async {
    final controller = TextEditingController();
    final code = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: const Color(0xFF141B38),
        title: const Text(
          'Join Squad Challenge',
          style: TextStyle(color: Colors.white, fontFamily: 'Rajdhani'),
        ),
        content: TextField(
          controller: controller,
          textCapitalization: TextCapitalization.characters,
          style: const TextStyle(color: Colors.white),
          decoration: const InputDecoration(
            hintText: 'Enter code (e.g. RHK-A1B2C3)',
            hintStyle: TextStyle(color: Colors.white38),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, controller.text.trim()),
            child: const Text('Join'),
          ),
        ],
      ),
    );

    if (code == null || code.isEmpty || !mounted) {
      return;
    }

    try {
      await _apiClient.post('${ApiConstants.squadChallenges}/$code/join');
      await _loadChallenges();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Joined squad challenge $code!')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not join challenge: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final activeChallenge = _challenges.isNotEmpty ? _challenges.first : null;

    return GestureDetector(
      onTap: () => _openChallengeCreator(context),
      child: Container(
        padding: const EdgeInsets.all(24),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              const Color(0xFFFF3366).withValues(alpha: 0.8),
              const Color(0xFF9C27FF).withValues(alpha: 0.8),
            ],
          ),
          borderRadius: BorderRadius.circular(24),
          boxShadow: [
            BoxShadow(
              color: const Color(0xFFFF3366).withValues(alpha: 0.3),
              blurRadius: 20,
              offset: const Offset(0, 10),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.2),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: const Row(
                    children: [
                      Icon(Icons.people_alt, color: Colors.white, size: 14),
                      SizedBox(width: 6),
                      Text(
                        'SQUADS',
                        style: TextStyle(
                          color: Colors.white,
                          fontSize: 10,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ],
                  ),
                ),
                TextButton(
                  onPressed: _openJoinDialog,
                  style: TextButton.styleFrom(
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  ),
                  child: const Text(
                    'JOIN CODE',
                    style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Text(
              activeChallenge != null
                  ? (activeChallenge['title'] as String).toUpperCase()
                  : 'INVITE FRIENDS TO\nA CHALLENGE',
              style: const TextStyle(
                color: Colors.white,
                fontSize: 22,
                fontWeight: FontWeight.w900,
                fontFamily: 'Rajdhani',
                letterSpacing: 1.5,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              activeChallenge != null
                  ? 'Code: ${activeChallenge['code']} · ${(activeChallenge['participants'] as List?)?.length ?? 1} athlete(s)'
                  : 'Create a 3, 7, or 30-day challenge and compete on a live squad leaderboard.',
              style: const TextStyle(color: Colors.white70, fontSize: 13),
            ),
          ],
        ),
      ),
    );
  }
}

class _ChallengeCreatorSheet extends StatefulWidget {
  final VoidCallback onChallengeCreated;

  const _ChallengeCreatorSheet({required this.onChallengeCreated});

  @override
  State<_ChallengeCreatorSheet> createState() => _ChallengeCreatorSheetState();
}

class _ChallengeCreatorSheetState extends State<_ChallengeCreatorSheet> {
  final ApiClient _apiClient = ApiClient();
  String _selectedExerciseId = 'pushup';
  String _selectedDuration = '7 Days';
  bool _isSubmitting = false;

  Future<void> _shareChallenge() async {
    setState(() => _isSubmitting = true);
    final exercise = Exercises.allExercises.firstWhere(
      (e) => e.id == _selectedExerciseId,
      orElse: () => Exercises.allExercises.first,
    );
    final durationDays = int.tryParse(_selectedDuration.split(' ').first) ?? 7;

    String inviteCode = '';
    try {
      final resp = await _apiClient.post(
        ApiConstants.squadChallenges,
        data: {
          'exercise_type': exercise.id,
          'duration_days': durationDays,
          'target_reps': exercise.defaultReps * durationDays,
        },
      );
      inviteCode = resp.data['code'] as String? ?? '';
      widget.onChallengeCreated();
    } catch (_) {
      // Fallback to share link even if offline
    }

    final codeLine = inviteCode.isNotEmpty ? '\nSquad Invite Code: $inviteCode\n' : '\n';
    final inviteMessage = '''
🔥 I'm challenging you to a $_selectedDuration ${exercise.name} Challenge on Rhockai! 🔥
$codeLine
Can your posture and endurance beat mine?
Join with code or link:
https://rhockai.com/invite?challenge=${exercise.id}&duration=$durationDays${inviteCode.isNotEmpty ? '&code=$inviteCode' : ''}

Let's go! 🚀
''';

    await SharePlus.instance.share(ShareParams(text: inviteMessage));
    if (mounted) {
      setState(() => _isSubmitting = false);
      Navigator.pop(context);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: const BoxDecoration(
        color: Color(0xFF0A0E27),
        borderRadius: BorderRadius.vertical(top: Radius.circular(32)),
      ),
      child: SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Center(
              child: Container(
                width: 40,
                height: 4,
                decoration: const BoxDecoration(
                  color: Colors.white24,
                  borderRadius: BorderRadius.all(Radius.circular(2)),
                ),
              ),
            ),
            const SizedBox(height: 24),
            const Text(
              'CREATE SQUAD CHALLENGE',
              style: TextStyle(
                color: Colors.white,
                fontSize: 20,
                fontWeight: FontWeight.bold,
                fontFamily: 'Rajdhani',
                letterSpacing: 1.5,
              ),
            ),
            const SizedBox(height: 24),
            const Text(
              'SELECT EXERCISE',
              style: TextStyle(
                color: Colors.white54,
                fontSize: 12,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 16),
              decoration: BoxDecoration(
                color: const Color(0xFF141B38),
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: Colors.white10),
              ),
              child: DropdownButtonHideUnderline(
                child: DropdownButton<String>(
                  value: _selectedExerciseId,
                  dropdownColor: const Color(0xFF141B38),
                  isExpanded: true,
                  icon: const Icon(Icons.keyboard_arrow_down, color: Colors.white54),
                  items: Exercises.allExercises.map((e) {
                    return DropdownMenuItem(
                      value: e.id,
                      child: Text(
                        '${e.emoji}  ${e.name}',
                        style: const TextStyle(
                          color: Colors.white,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    );
                  }).toList(),
                  onChanged: (val) {
                    if (val != null) {
                      setState(() => _selectedExerciseId = val);
                    }
                  },
                ),
              ),
            ),
            const SizedBox(height: 24),
            const Text(
              'DURATION',
              style: TextStyle(
                color: Colors.white54,
                fontSize: 12,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(child: _buildDurationOption('3 Days')),
                const SizedBox(width: 12),
                Expanded(child: _buildDurationOption('7 Days')),
                const SizedBox(width: 12),
                Expanded(child: _buildDurationOption('30 Days')),
              ],
            ),
            const SizedBox(height: 40),
            SizedBox(
              width: double.infinity,
              height: 56,
              child: ElevatedButton.icon(
                onPressed: _isSubmitting ? null : _shareChallenge,
                style: ElevatedButton.styleFrom(
                  backgroundColor: AppTheme.neonBlue,
                  foregroundColor: Colors.black,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(16),
                  ),
                ),
                icon: const Icon(Icons.ios_share),
                label: Text(
                  _isSubmitting ? 'CREATING...' : 'CREATE & SHARE INVITE',
                  style: const TextStyle(
                    fontWeight: FontWeight.w900,
                    letterSpacing: 1,
                  ),
                ),
              ),
            ),
            const SizedBox(height: 16),
          ],
        ),
      ),
    );
  }

  Widget _buildDurationOption(String duration) {
    final isSelected = _selectedDuration == duration;
    return GestureDetector(
      onTap: () => setState(() => _selectedDuration = duration),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 16),
        decoration: BoxDecoration(
          color: isSelected
              ? AppTheme.neonBlue.withValues(alpha: 0.2)
              : const Color(0xFF141B38),
          border: Border.all(
            color: isSelected ? AppTheme.neonBlue : Colors.white10,
          ),
          borderRadius: BorderRadius.circular(16),
        ),
        alignment: Alignment.center,
        child: Text(
          duration,
          style: TextStyle(
            color: isSelected ? AppTheme.neonBlue : Colors.white54,
            fontWeight: FontWeight.bold,
          ),
        ),
      ),
    );
  }
}
