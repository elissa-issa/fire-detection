import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../models/analysis_history.dart';
import '../models/monitor_event.dart';
import '../services/alert_notifier.dart';
import '../services/analysis_api.dart';
import '../themes/app_theme.dart';
import '../widgets/firescope_cards.dart';
import '../widgets/firescope_header.dart';
import 'fire_detected_screen.dart';
import 'no_fire_screen.dart';

class MonitoringScreen extends StatefulWidget {
  const MonitoringScreen({
    super.key,
    this.api = const AnalysisApi(),
    this.notifier,
    this.pollInterval = const Duration(seconds: 3),
  });

  final AnalysisApi api;
  final AlertNotifier? notifier;
  final Duration pollInterval;

  @override
  State<MonitoringScreen> createState() => _MonitoringScreenState();
}

class _MonitoringScreenState extends State<MonitoringScreen> {
  static const _maxEvents = 50;

  late final AlertNotifier _notifier = widget.notifier ?? LocalAlertNotifier();
  Timer? _timer;
  bool _polling = false;
  bool _primed = false;
  int _lastId = 0;
  String? _error;
  List<MonitorEvent> _events = const [];

  bool get _running => _timer != null;

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  void _toggle() {
    if (_running) {
      setState(() {
        _timer?.cancel();
        _timer = null;
      });
      return;
    }
    setState(() {
      _timer = Timer.periodic(widget.pollInterval, (_) => _poll());
      _error = null;
    });
    _poll();
  }

  Future<void> _poll() async {
    if (_polling) return;
    _polling = true;
    try {
      final page = await widget.api.monitorEvents(afterId: _lastId);
      if (!mounted) return;
      if (page.lastId < _lastId) {
        setState(() {
          _lastId = 0;
          _primed = false;
          _events = const [];
        });
        return;
      }
      final fresh = page.events.reversed.toList();
      if (_primed) {
        for (final event in fresh.where((event) => event.alert)) {
          _alert(event);
        }
      }
      setState(() {
        _primed = true;
        _lastId = page.lastId;
        _error = null;
        _events = [...fresh, ..._events].take(_maxEvents).toList();
      });
    } on AnalysisApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      _polling = false;
    }
  }

  Future<void> _alert(MonitorEvent event) async {
    final shown = await _notifier.show(event);
    if (shown || !mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      backgroundColor: FireScopeColors.danger,
      content: Text('${event.analysis.verdict.title} · ${event.source} · ${event.fileName}'),
    ));
  }

  void _open(MonitorEvent event) {
    final entry = SavedAnalysis(
      result: event.analysis,
      fileName: event.fileName,
      imageBytes: event.analysis.annotatedImage,
    );
    Navigator.push(context, MaterialPageRoute(builder: (_) => entry.isAlert
      ? FireDetectedScreen(analysis: entry)
      : NoFireScreen(analysis: entry)));
  }

  @override
  Widget build(BuildContext context) => Column(children: [
    const FireScopeHeader(subtitle: 'MONITORING'),
    Expanded(child: Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 480),
      child: ListView(padding: const EdgeInsets.fromLTRB(18, 20, 18, 30), children: [
        const Text('Monitoring', style: TextStyle(fontSize: 28, color: FireScopeColors.text,
          fontWeight: FontWeight.w800)),
        const SizedBox(height: 3),
        const Text('Live alerts from CCTV and drone feeds',
          style: TextStyle(color: FireScopeColors.secondaryText)),
        const SizedBox(height: 15),
        FireScopeCard(child: Row(children: [
          Icon(_running ? Icons.videocam : Icons.videocam_off_outlined,
            color: _running ? FireScopeColors.primary : FireScopeColors.secondaryText),
          const SizedBox(width: 10),
          Expanded(child: Text(_running ? 'Watching the feed' : 'Monitoring is off',
            style: const TextStyle(fontWeight: FontWeight.bold, color: FireScopeColors.text))),
          FilledButton.icon(
            onPressed: _toggle,
            icon: Icon(_running ? Icons.stop : Icons.play_arrow),
            label: Text(_running ? 'Stop' : 'Start'),
          ),
        ])),
        if (_error != null) ...[
          const SizedBox(height: 12),
          DemoBanner(message: _error!),
        ],
        const SizedBox(height: 15),
        if (_events.isEmpty) FireScopeCard(child: Column(children: [
          const SizedBox(height: 18),
          const Icon(Icons.videocam_outlined, color: FireScopeColors.primary, size: 56),
          const SizedBox(height: 12),
          const Text('No frames yet', style: TextStyle(fontSize: 19,
            fontWeight: FontWeight.bold, color: FireScopeColors.text)),
          const SizedBox(height: 8),
          const Text('Start monitoring and run the feed simulator to see frames here.',
            textAlign: TextAlign.center, style: TextStyle(color: FireScopeColors.secondaryText)),
          const SizedBox(height: 18),
        ])),
        ..._events.map((event) => Padding(padding: const EdgeInsets.only(bottom: 12), child: InkWell(
          borderRadius: BorderRadius.circular(16),
          onTap: () => _open(event),
          child: FireScopeCard(padding: const EdgeInsets.all(10), child: Row(children: [
            ClipRRect(borderRadius: BorderRadius.circular(11), child: SizedBox(
              width: 85, height: 75, child: Image.memory(event.analysis.annotatedImage, fit: BoxFit.cover,
                errorBuilder: (_, _, _) => const Center(
                  child: Icon(Icons.broken_image_outlined, color: Colors.grey))))),
            const SizedBox(width: 12),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(event.analysis.verdict.title,
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12,
                  color: event.alert ? FireScopeColors.danger : FireScopeColors.safe)),
              const SizedBox(height: 4),
              Text(event.fileName, maxLines: 1, overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 14, fontWeight: FontWeight.bold,
                  color: FireScopeColors.text)),
              const SizedBox(height: 4),
              Text('${event.source} · ${event.receivedAt.toLocal().toString().substring(11, 19)}',
                style: const TextStyle(fontSize: 11, color: FireScopeColors.secondaryText)),
            ])),
            const Icon(Icons.chevron_right, color: FireScopeColors.primary),
          ])),
        ))),
      ]),
    ))),
  ]);
}
