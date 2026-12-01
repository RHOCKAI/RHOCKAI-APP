import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:rhockai/core/config/app_theme.dart';
import 'package:rhockai/core/constants/api_constants.dart';
import 'package:rhockai/core/providers/api_client_provider.dart';

class CoachDashboardScreen extends ConsumerStatefulWidget {
  const CoachDashboardScreen({super.key});

  @override
  ConsumerState<CoachDashboardScreen> createState() =>
      _CoachDashboardScreenState();
}

class _CoachDashboardScreenState extends ConsumerState<CoachDashboardScreen> {
  List<Map<String, dynamic>> _flaggedClients = [];
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadFlaggedClients();
  }

  Future<void> _loadFlaggedClients() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final api = ref.read(apiClientProvider);
      final response = await api.get(ApiConstants.flaggedClients);
      final data = response.data as List<dynamic>;
      if (mounted) {
        setState(() {
          _flaggedClients =
              data.map((e) => Map<String, dynamic>.from(e as Map)).toList();
          _isLoading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = 'Coach portal requires admin/coach privileges ($e)';
          _isLoading = false;
        });
      }
    }
  }

  Future<void> _sendNudge(int clientId, String clientName) async {
    final controller = TextEditingController(
      text: 'Hey $clientName, focus on controlled reps today — I trimmed your target slightly.',
    );
    final message = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: const Color(0xFF141B38),
        title: Text(
          'Nudge $clientName',
          style: const TextStyle(color: Colors.white, fontFamily: 'Rajdhani'),
        ),
        content: TextField(
          controller: controller,
          maxLines: 3,
          style: const TextStyle(color: Colors.white),
          decoration: const InputDecoration(
            hintText: 'Write a quick coaching cue...',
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
            child: const Text('Send'),
          ),
        ],
      ),
    );

    if (message == null || message.isEmpty || !mounted) {
      return;
    }

    try {
      final api = ref.read(apiClientProvider);
      await api.post(
        '/coach-dashboard/clients/$clientId/nudge',
        data: {'message': message},
      );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Nudge sent to $clientName')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not send nudge: $e')),
        );
      }
    }
  }

  Future<void> _adjustReps(int clientId, String clientName) async {
    try {
      final api = ref.read(apiClientProvider);
      final resp = await api.post(
        '/coach-dashboard/clients/$clientId/adjust-plan',
        data: {'rep_delta': -2},
      );
      if (mounted) {
        final newReps = resp.data['new_target_reps'];
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Adjusted $clientName next target to $newReps reps.'),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not adjust plan: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.darkBackground,
      appBar: AppBar(
        title: const Text(
          'PT Command Center',
          style: TextStyle(fontFamily: 'Rajdhani', fontWeight: FontWeight.bold),
        ),
        backgroundColor: Colors.transparent,
        elevation: 0,
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _loadFlaggedClients,
          ),
        ],
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(Icons.lock_outline, color: Colors.white54, size: 40),
                        const SizedBox(height: 12),
                        Text(
                          _error!,
                          textAlign: TextAlign.center,
                          style: const TextStyle(color: Colors.white70),
                        ),
                      ],
                    ),
                  ),
                )
              : _flaggedClients.isEmpty
                  ? Center(
                      child: Text(
                        'All clients are performing optimally.',
                        style: TextStyle(color: Colors.white.withValues(alpha: 0.7)),
                      ),
                    )
                  : RefreshIndicator(
                      onRefresh: _loadFlaggedClients,
                      child: ListView.builder(
                        padding: const EdgeInsets.all(16),
                        itemCount: _flaggedClients.length,
                        itemBuilder: (context, index) {
                          final client = _flaggedClients[index];
                          final int clientId = (client['user_id'] as num).toInt();
                          final String name = client['name'] as String? ?? 'Athlete';
                          final String severity =
                              (client['total_severity'] as String? ?? 'medium')
                                  .toLowerCase();
                          final List<dynamic> flags =
                              client['flags'] as List<dynamic>? ?? const [];
                          final String reason = flags.isNotEmpty
                              ? (flags.first['message'] as String? ?? 'Needs review')
                              : 'Needs review';
                          final bool isHigh = severity == 'high';

                          return Card(
                            color: Colors.white.withValues(alpha: 0.05),
                            margin: const EdgeInsets.only(bottom: 16),
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(16),
                            ),
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      CircleAvatar(
                                        backgroundColor: isHigh
                                            ? AppTheme.neonOrange.withValues(alpha: 0.2)
                                            : AppTheme.neonBlue.withValues(alpha: 0.2),
                                        child: Icon(
                                          Icons.warning_amber_rounded,
                                          color: isHigh
                                              ? AppTheme.neonOrange
                                              : AppTheme.neonBlue,
                                        ),
                                      ),
                                      const SizedBox(width: 12),
                                      Expanded(
                                        child: Column(
                                          crossAxisAlignment: CrossAxisAlignment.start,
                                          children: [
                                            Text(
                                              name,
                                              style: const TextStyle(
                                                color: Colors.white,
                                                fontWeight: FontWeight.bold,
                                                fontSize: 16,
                                              ),
                                            ),
                                            Text(
                                              'Severity: ${severity.toUpperCase()}',
                                              style: TextStyle(
                                                color: isHigh
                                                    ? AppTheme.neonOrange
                                                    : AppTheme.neonBlue,
                                                fontSize: 11,
                                                fontWeight: FontWeight.bold,
                                              ),
                                            ),
                                          ],
                                        ),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 12),
                                  Text(
                                    reason,
                                    style: TextStyle(
                                      color: Colors.white.withValues(alpha: 0.75),
                                    ),
                                  ),
                                  const SizedBox(height: 12),
                                  Row(
                                    mainAxisAlignment: MainAxisAlignment.end,
                                    children: [
                                      OutlinedButton(
                                        onPressed: () => _adjustReps(clientId, name),
                                        child: const Text('-2 Reps'),
                                      ),
                                      const SizedBox(width: 8),
                                      ElevatedButton(
                                        onPressed: () => _sendNudge(clientId, name),
                                        style: ElevatedButton.styleFrom(
                                          backgroundColor: AppTheme.neonBlue,
                                          foregroundColor: Colors.black,
                                        ),
                                        child: const Text('Nudge'),
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                          );
                        },
                      ),
                    ),
    );
  }
}
