import 'dart:async';
import 'package:flutter/material.dart';
import 'package:speech_to_text/speech_to_text.dart' as stt;
import 'package:rhockai/core/config/app_theme.dart';
import 'package:rhockai/core/constants/api_constants.dart';
import 'package:rhockai/core/network/api_client.dart';
import 'package:rhockai/shared/widgets/pulse_animation.dart';

class AICoachMicButton extends StatefulWidget {
  final int? plannedExerciseId;
  final String? currentExercise;
  final Function(Map<String, dynamic>) onCommandProcessed;

  const AICoachMicButton({
    super.key,
    this.plannedExerciseId,
    this.currentExercise,
    required this.onCommandProcessed,
  });

  @override
  State<AICoachMicButton> createState() => _AICoachMicButtonState();
}

class _AICoachMicButtonState extends State<AICoachMicButton> {
  final stt.SpeechToText _speech = stt.SpeechToText();
  final ApiClient _apiClient = ApiClient();

  bool _isListening = false;
  bool _isProcessing = false;
  String _capturedTranscript = '';

  Future<void> _onMicTap() async {
    if (_isProcessing) {
      return;
    }

    if (_isListening) {
      await _finishListeningAndSend();
      return;
    }

    final available = await _speech.initialize(
      onError: (_) {
        if (mounted) {
          setState(() => _isListening = false);
        }
      },
      onStatus: (status) {
        if (status == 'done' && _isListening && mounted) {
          unawaited(_finishListeningAndSend());
        }
      },
    );

    if (!available) {
      if (mounted) {
        await _openQuickCommandSheet();
      }
      return;
    }

    setState(() {
      _isListening = true;
      _capturedTranscript = '';
    });

    await _speech.listen(
      listenFor: const Duration(seconds: 6),
      pauseFor: const Duration(seconds: 2),
      onResult: (result) {
        _capturedTranscript = result.recognizedWords;
        if (result.finalResult && _isListening && mounted) {
          unawaited(_finishListeningAndSend());
        }
      },
    );
  }

  Future<void> _finishListeningAndSend() async {
    if (!_isListening) {
      return;
    }
    await _speech.stop();
    if (!mounted) {
      return;
    }
    setState(() => _isListening = false);

    final transcript = _capturedTranscript.trim();
    if (transcript.isEmpty) {
      await _openQuickCommandSheet();
      return;
    }

    await _sendTranscript(transcript);
  }

  Future<void> _sendTranscript(String transcript) async {
    setState(() => _isProcessing = true);
    try {
      final response = await _apiClient.post(
        ApiConstants.voiceCommand,
        data: {
          if (widget.plannedExerciseId != null)
            'planned_exercise_id': widget.plannedExerciseId,
          'transcript': transcript,
          if (widget.currentExercise != null)
            'current_exercise': widget.currentExercise,
        },
      );
      if (mounted && response.data is Map<String, dynamic>) {
        widget.onCommandProcessed(response.data as Map<String, dynamic>);
      }
    } catch (_) {
      // Deterministic offline fallback so coach controls still work without network
      if (mounted) {
        widget.onCommandProcessed(_offlineFallback(transcript));
      }
    } finally {
      if (mounted) {
        setState(() => _isProcessing = false);
      }
    }
  }

  Map<String, dynamic> _offlineFallback(String transcript) {
    final text = transcript.toLowerCase();
    if (text.contains('heavy') || text.contains('hard') || text.contains('drop')) {
      return {
        'action': 'reduce_reps',
        'message': 'Offline coach: reducing rep target by 20%. Focus on crisp form.',
        'data': {'scale_factor': 0.8},
      };
    }
    if (text.contains('easy') || text.contains('more')) {
      return {
        'action': 'increase_reps',
        'message': 'Offline coach: adding 20% more reps — keep your tempo tight!',
        'data': {'scale_factor': 1.2},
      };
    }
    if (text.contains('rest') || text.contains('tired') || text.contains('break')) {
      return {
        'action': 'add_rest',
        'message': 'Take 30 extra seconds to recover your heart rate.',
        'data': {'extra_seconds': 30},
      };
    }
    return {
      'action': 'motivate',
      'message': 'Stay steady! Brace your core and control every rep.',
      'data': null,
    };
  }

  Future<void> _openQuickCommandSheet() async {
    final presets = <String>[
      'This is too hard, reduce reps',
      'Too easy, add more reps',
      'I need extra rest',
      'Give me a form tip',
      'Swap this exercise',
    ];
    final controller = TextEditingController();

    final selected = await showModalBottomSheet<String>(
      context: context,
      backgroundColor: const Color(0xFF0A0E27),
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) => Padding(
        padding: EdgeInsets.fromLTRB(
          20,
          20,
          20,
          MediaQuery.of(ctx).viewInsets.bottom + 24,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'ASK AI COACH',
              style: TextStyle(
                color: Colors.white,
                fontFamily: 'Rajdhani',
                fontWeight: FontWeight.bold,
                fontSize: 18,
                letterSpacing: 1.5,
              ),
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: presets
                  .map(
                    (p) => ActionChip(
                      label: Text(p, style: const TextStyle(color: Colors.white, fontSize: 12)),
                      backgroundColor: const Color(0xFF141B38),
                      onPressed: () => Navigator.pop(ctx, p),
                    ),
                  )
                  .toList(),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: controller,
                    style: const TextStyle(color: Colors.white),
                    decoration: const InputDecoration(
                      hintText: 'Or type a command...',
                      hintStyle: TextStyle(color: Colors.white38),
                    ),
                    onSubmitted: (val) => Navigator.pop(ctx, val),
                  ),
                ),
                IconButton(
                  icon: const Icon(Icons.send_rounded, color: AppTheme.neonBlue),
                  onPressed: () => Navigator.pop(ctx, controller.text),
                ),
              ],
            ),
          ],
        ),
      ),
    );

    if (selected != null && selected.trim().isNotEmpty && mounted) {
      await _sendTranscript(selected.trim());
    }
  }

  @override
  Widget build(BuildContext context) {
    final active = _isListening || _isProcessing;
    return GestureDetector(
      onTap: _onMicTap,
      onLongPress: _openQuickCommandSheet,
      child: PulseAnimation(
        active: active,
        child: Container(
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            boxShadow: [
              BoxShadow(
                color: (_isListening ? AppTheme.neonGreen : AppTheme.neonBlue)
                    .withValues(alpha: 0.35),
                blurRadius: 20,
                spreadRadius: 5,
              ),
            ],
          ),
          child: CircleAvatar(
            radius: 32,
            backgroundColor: _isListening
                ? AppTheme.neonGreen
                : _isProcessing
                    ? AppTheme.neonOrange
                    : AppTheme.neonBlue.withValues(alpha: 0.25),
            child: Icon(
              _isListening
                  ? Icons.graphic_eq_rounded
                  : _isProcessing
                      ? Icons.more_horiz
                      : Icons.mic_rounded,
              color: Colors.white,
              size: 28,
            ),
          ),
        ),
      ),
    );
  }
}
