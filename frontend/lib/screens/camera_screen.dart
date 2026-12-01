import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../models/monitor_camera.dart';
import '../services/analysis_api.dart';
import '../themes/app_theme.dart';
import '../widgets/camera_widgets.dart';
import '../widgets/firescope_cards.dart';

class CameraScreen extends StatefulWidget {
  const CameraScreen({
    super.key,
    required this.api,
    required this.camera,
    this.pollInterval = const Duration(seconds: 2),
  });

  final AnalysisApi api;
  final MonitorCamera camera;
  final Duration pollInterval;

  @override
  State<CameraScreen> createState() => _CameraScreenState();
}

class _CameraScreenState extends State<CameraScreen> {
  late MonitorCamera _camera = widget.camera;
  Timer? _timer;
  bool _loading = false;
  bool _acknowledging = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(widget.pollInterval, (_) => _refresh());
    _refresh();
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _refresh() async {
    if (_loading) return;
    _loading = true;
    try {
      final camera = await widget.api.camera(_camera.id);
      if (mounted) {
        setState(() {
          _camera = camera;
          _error = null;
        });
      }
    } on AnalysisApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      _loading = false;
    }
  }

  Future<void> _acknowledge(int alertId) async {
    setState(() => _acknowledging = true);
    try {
      await widget.api.acknowledgeAlert(alertId);
      await _refresh();
    } on AnalysisApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _acknowledging = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final camera = _camera;
    final last = camera.lastDetection;
    final alertId = camera.activeAlertId;
    return Scaffold(
      backgroundColor: FireScopeColors.background,
      appBar: AppBar(
        titleSpacing: 0,
        title: Text(camera.name, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
      ),
      body: Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 720),
        child: ListView(padding: const EdgeInsets.fromLTRB(16, 12, 16, 30), children: [
          CameraVideoFrame(api: widget.api, camera: camera, radius: 18),
          const SizedBox(height: 14),
          FireScopeCard(
            color: camera.isAlerting ? FireScopeColors.dangerSoft : Colors.white,
            borderColor: camera.isAlerting ? FireScopeColors.danger : null,
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Expanded(child: Text(camera.name, maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: FireScopeColors.text))),
                const SizedBox(width: 8),
                Flexible(child: Align(alignment: Alignment.centerRight, child: CameraStatusChip(status: camera.status))),
              ]),
              const SizedBox(height: 14),
              _TileRows(tiles: [
                DetailTile(icon: camera.kind == CameraKind.drone ? Icons.flight : Icons.videocam,
                  label: 'Type', value: camera.kind.label, singleLine: true),
                DetailTile(icon: Icons.schedule, label: 'Last analysis',
                  value: last == null ? 'Waiting' : formatClock(last.at), singleLine: true),
                DetailTile(icon: Icons.insights, label: 'Last result',
                  value: last == null ? '—' : last.verdict.title, singleLine: true,
                  accent: last != null && last.status.isAlert ? FireScopeColors.danger : FireScopeColors.primary),
                DetailTile(icon: Icons.percent, label: 'Confidence',
                  value: _percent(last?.confidence), singleLine: true),
                if (camera.location != null)
                  DetailTile(icon: Icons.place_outlined, label: 'Location', value: camera.location!, singleLine: true),
              ]),
              if (alertId != null) ...[
                const SizedBox(height: 14),
                SizedBox(width: double.infinity, child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: FireScopeColors.danger),
                  onPressed: _acknowledging ? null : () => _acknowledge(alertId),
                  icon: const Icon(Icons.check),
                  label: const Text('Acknowledge'),
                )),
              ],
            ]),
          ),
          if (_error != null) ...[
            const SizedBox(height: 12),
            DemoBanner(message: _error!),
          ],
          const SizedBox(height: 18),
          const Text('Recent detections', style: TextStyle(fontSize: 17,
            fontWeight: FontWeight.bold, color: FireScopeColors.text)),
          const SizedBox(height: 10),
          if (camera.recentDetections.isEmpty)
            const FireScopeCard(child: Text('No frames analysed yet.',
              style: TextStyle(color: FireScopeColors.secondaryText))),
          ...camera.recentDetections.map((detection) => Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: FireScopeCard(padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
              child: Row(children: [
                Icon(detection.status.isAlert ? Icons.warning_amber_rounded : Icons.check_circle_outline,
                  color: detection.status.isAlert ? FireScopeColors.danger : FireScopeColors.safe),
                const SizedBox(width: 12),
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(detection.verdict.title, style: const TextStyle(fontWeight: FontWeight.bold,
                    color: FireScopeColors.text)),
                  const SizedBox(height: 2),
                  Text('${formatClock(detection.at)} · ${detection.boxes} ${detection.boxes == 1 ? 'box' : 'boxes'}',
                    style: const TextStyle(fontSize: 12, color: FireScopeColors.secondaryText)),
                ])),
                if (detection.confidence != null)
                  Text(_percent(detection.confidence), style: const TextStyle(fontWeight: FontWeight.bold,
                    color: FireScopeColors.text)),
              ])),
          )),
        ]),
      )),
    );
  }
}

class _TileRows extends StatelessWidget {
  const _TileRows({required this.tiles});

  final List<Widget> tiles;

  @override
  Widget build(BuildContext context) => Column(children: [
    for (var i = 0; i < tiles.length; i += 2)
      Padding(
        padding: EdgeInsets.only(top: i == 0 ? 0 : 10),
        child: IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Expanded(child: tiles[i]),
          const SizedBox(width: 10),
          Expanded(child: i + 1 < tiles.length ? tiles[i + 1] : const SizedBox.shrink()),
        ])),
      ),
  ]);
}

String _percent(double? value) => value == null ? '—' : '${(value * 100).round()}%';
