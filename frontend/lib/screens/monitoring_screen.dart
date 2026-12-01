import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../models/monitor_camera.dart';
import '../services/alert_notifier.dart';
import '../services/analysis_api.dart';
import '../themes/app_theme.dart';
import '../widgets/camera_widgets.dart';
import '../widgets/firescope_cards.dart';
import '../widgets/firescope_header.dart';
import 'camera_screen.dart';

class MonitoringScreen extends StatefulWidget {
  const MonitoringScreen({
    super.key,
    this.api = const AnalysisApi(),
    this.notifier,
    this.pollInterval = const Duration(seconds: 2),
    this.onCameraRequested,
  });

  final AnalysisApi api;
  final AlertNotifier? notifier;
  final Duration pollInterval;
  final VoidCallback? onCameraRequested;

  @override
  State<MonitoringScreen> createState() => _MonitoringScreenState();
}

class _MonitoringScreenState extends State<MonitoringScreen> {
  late final AlertNotifier _notifier = widget.notifier ?? LocalAlertNotifier();
  Timer? _timer;
  StreamSubscription<String>? _openedCameras;
  bool _polling = false;
  bool _primed = false;
  int _lastAlertId = 0;
  int _unacknowledged = 0;
  String? _error;
  String? _pendingCameraId;
  CamerasSnapshot? _snapshot;
  DateTime _polledAt = DateTime.now();

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(widget.pollInterval, (_) => _poll());
    _openedCameras = _notifier.openedCameras.listen(_openCameraById);
    _notifier.launchCamera().then((cameraId) {
      if (cameraId != null) _openCameraById(cameraId);
    });
    _poll();
  }

  @override
  void dispose() {
    _timer?.cancel();
    _openedCameras?.cancel();
    super.dispose();
  }

  Future<void> _poll() async {
    if (_polling) return;
    _polling = true;
    try {
      final snapshot = await widget.api.cameras();
      final page = await widget.api.alerts(afterId: _lastAlertId);
      if (!mounted) return;
      if (page.lastId < _lastAlertId) {
        setState(() {
          _lastAlertId = 0;
          _primed = false;
        });
        return;
      }
      if (_primed) {
        for (final alert in page.alerts.where((alert) => !alert.acknowledged)) {
          _notify(alert);
        }
      }
      setState(() {
        _snapshot = snapshot;
        _polledAt = DateTime.now();
        _unacknowledged = page.unacknowledged;
        _lastAlertId = page.lastId;
        _primed = true;
        _error = null;
      });
      final pending = _pendingCameraId;
      if (pending != null) {
        _pendingCameraId = null;
        _openCameraById(pending);
      }
    } on AnalysisApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      _polling = false;
    }
  }

  Future<void> _notify(MonitorAlert alert) async {
    final shown = await _notifier.show(alert);
    if (shown || !mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      backgroundColor: FireScopeColors.danger,
      content: Text(alert.title),
      action: SnackBarAction(
        label: 'View',
        textColor: Colors.white,
        onPressed: () => _openCameraById(alert.cameraId),
      ),
    ));
  }

  Future<void> _acknowledge(int alertId) async {
    try {
      await widget.api.acknowledgeAlert(alertId);
      await _poll();
    } on AnalysisApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  void _openCameraById(String cameraId) {
    if (!mounted) return;
    widget.onCameraRequested?.call();
    final snapshot = _snapshot;
    if (snapshot == null) {
      _pendingCameraId = cameraId;
      return;
    }
    for (final camera in snapshot.cameras) {
      if (camera.id == cameraId) {
        _openCamera(camera);
        return;
      }
    }
  }

  Future<void> _openCamera(MonitorCamera camera) async {
    await Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => CameraScreen(api: widget.api, camera: camera, pollInterval: widget.pollInterval),
    ));
    _poll();
  }

  Future<void> _showAlerts() async {
    final selected = await showModalBottomSheet<String>(
      context: context,
      showDragHandle: true,
      builder: (sheetContext) => _AlertsSheet(api: widget.api, onAcknowledge: _acknowledge),
    );
    if (selected != null) _openCameraById(selected);
  }

  List<MonitorCamera> _sorted(List<MonitorCamera> cameras) => [...cameras]..sort((a, b) {
    final alerting = (b.isAlerting ? 1 : 0).compareTo(a.isAlerting ? 1 : 0);
    if (alerting != 0) return alerting;
    final severity = b.status.severity.compareTo(a.status.severity);
    return severity != 0 ? severity : a.id.compareTo(b.id);
  });

  String _updatedLabel(MonitorCamera camera, CamerasSnapshot snapshot) {
    final updatedAt = camera.updatedAt;
    final parts = <String>[
      updatedAt == null
          ? 'Waiting for first analysis'
          : 'Updated ${formatAge(snapshot.serverTime.add(DateTime.now().difference(_polledAt)).difference(updatedAt))}',
      camera.kind.label,
      ?camera.location,
    ];
    return parts.join(' · ');
  }

  @override
  Widget build(BuildContext context) {
    final snapshot = _snapshot;
    final cameras = snapshot == null ? const <MonitorCamera>[] : _sorted(snapshot.cameras);
    final online = cameras.where((camera) => camera.online).length;
    return Column(children: [
      FireScopeHeader(subtitle: 'MONITORING', trailing: IconButton(
        tooltip: 'Alerts',
        onPressed: _showAlerts,
        icon: Badge(
          isLabelVisible: _unacknowledged > 0,
          backgroundColor: FireScopeColors.danger,
          label: Text('$_unacknowledged'),
          child: const Icon(Icons.notifications_outlined, color: FireScopeColors.text),
        ),
      )),
      Expanded(child: Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 480),
        child: ListView(padding: const EdgeInsets.fromLTRB(18, 20, 18, 30), children: [
          const Text('Monitoring', style: TextStyle(fontSize: 28, color: FireScopeColors.text,
            fontWeight: FontWeight.w800)),
          const SizedBox(height: 3),
          const Text('Live CCTV and drone feeds',
            style: TextStyle(color: FireScopeColors.secondaryText)),
          const SizedBox(height: 15),
          Row(children: [
            Expanded(child: DetailTile(
              icon: Icons.notifications_active_outlined,
              label: 'Active alerts',
              value: '$_unacknowledged',
              accent: _unacknowledged > 0 ? FireScopeColors.danger : FireScopeColors.primary,
              singleLine: true,
            )),
            const SizedBox(width: 10),
            Expanded(child: DetailTile(
              icon: Icons.videocam_outlined,
              label: 'Feeds active',
              value: snapshot == null ? '—' : '$online / ${cameras.length}',
              singleLine: true,
            )),
          ]),
          if (_error != null) ...[
            const SizedBox(height: 12),
            DemoBanner(message: _error!),
          ],
          const SizedBox(height: 15),
          if (snapshot == null && _error == null)
            const FireScopeCard(child: Column(children: [
              SizedBox(height: 8),
              CircularProgressIndicator(),
              SizedBox(height: 12),
              Text('Connecting to cameras…', style: TextStyle(color: FireScopeColors.secondaryText)),
              SizedBox(height: 8),
            ])),
          if (snapshot != null && cameras.isEmpty)
            const FireScopeCard(child: Column(children: [
              SizedBox(height: 10),
              Icon(Icons.videocam_off_outlined, color: FireScopeColors.primary, size: 52),
              SizedBox(height: 12),
              Text('No cameras configured', style: TextStyle(fontSize: 19,
                fontWeight: FontWeight.bold, color: FireScopeColors.text)),
              SizedBox(height: 8),
              Text('Add cameras to backend/cameras.json and restart the server.',
                textAlign: TextAlign.center, style: TextStyle(color: FireScopeColors.secondaryText)),
              SizedBox(height: 10),
            ])),
          if (snapshot != null)
            ...cameras.map((camera) => _cameraCard(camera, snapshot)),
        ]),
      ))),
    ]);
  }

  Widget _cameraCard(MonitorCamera camera, CamerasSnapshot snapshot) {
    final alertId = camera.activeAlertId;
    return Padding(
      key: ValueKey(camera.id),
      padding: const EdgeInsets.only(bottom: 14),
      child: InkWell(
        borderRadius: BorderRadius.circular(20),
        onTap: () => _openCamera(camera),
        child: FireScopeCard(
          padding: const EdgeInsets.all(10),
          color: camera.isAlerting ? FireScopeColors.dangerSoft : Colors.white,
          borderColor: camera.isAlerting ? FireScopeColors.danger : null,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            CameraVideoFrame(api: widget.api, camera: camera),
            const SizedBox(height: 10),
            Padding(padding: const EdgeInsets.symmetric(horizontal: 4), child: Row(children: [
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(camera.name, maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: FireScopeColors.text)),
                const SizedBox(height: 3),
                Text(_updatedLabel(camera, snapshot), maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 12, color: FireScopeColors.secondaryText)),
              ])),
              const SizedBox(width: 8),
              Flexible(child: CameraStatusChip(status: camera.status)),
            ])),
            if (alertId != null) ...[
              const SizedBox(height: 10),
              SizedBox(width: double.infinity, child: FilledButton.icon(
                style: FilledButton.styleFrom(backgroundColor: FireScopeColors.danger),
                onPressed: () => _acknowledge(alertId),
                icon: const Icon(Icons.check),
                label: const Text('Acknowledge'),
              )),
            ],
          ]),
        ),
      ),
    );
  }
}

class _AlertsSheet extends StatefulWidget {
  const _AlertsSheet({required this.api, required this.onAcknowledge});

  final AnalysisApi api;
  final Future<void> Function(int alertId) onAcknowledge;

  @override
  State<_AlertsSheet> createState() => _AlertsSheetState();
}

class _AlertsSheetState extends State<_AlertsSheet> {
  late Future<AlertsPage> _page = widget.api.alerts();

  Future<void> _acknowledge(int alertId) async {
    await widget.onAcknowledge(alertId);
    if (mounted) setState(() => _page = widget.api.alerts());
  }

  @override
  Widget build(BuildContext context) => SafeArea(child: FutureBuilder<AlertsPage>(
    future: _page,
    builder: (context, snapshot) {
      if (snapshot.hasError) {
        final error = snapshot.error;
        return Padding(padding: const EdgeInsets.all(20), child: Text(
          error is AnalysisApiException ? error.message : 'Could not load alerts.'));
      }
      final page = snapshot.data;
      if (page == null) {
        return const Padding(padding: EdgeInsets.all(30), child: Center(child: CircularProgressIndicator()));
      }
      final alerts = page.alerts.reversed.toList();
      return ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.6),
        child: ListView(shrinkWrap: true, padding: const EdgeInsets.fromLTRB(16, 0, 16, 16), children: [
          const Text('Alerts', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800,
            color: FireScopeColors.text)),
          const SizedBox(height: 10),
          if (alerts.isEmpty)
            const Text('No alerts yet.', style: TextStyle(color: FireScopeColors.secondaryText)),
          ...alerts.map((alert) => ListTile(
            contentPadding: EdgeInsets.zero,
            onTap: () => Navigator.of(context).pop(alert.cameraId),
            leading: Icon(alert.status == CameraStatus.fire ? Icons.local_fire_department : Icons.cloud,
              color: alert.acknowledged ? FireScopeColors.secondaryText : FireScopeColors.danger),
            title: Text(alert.title, style: const TextStyle(fontWeight: FontWeight.bold)),
            subtitle: Text([
              formatClock(alert.createdAt),
              if (alert.confidence != null) '${(alert.confidence! * 100).round()}% confidence',
            ].join(' · ')),
            trailing: alert.acknowledged
                ? const Text('Acknowledged', style: TextStyle(fontSize: 12, color: FireScopeColors.secondaryText))
                : TextButton(onPressed: () => _acknowledge(alert.id), child: const Text('Acknowledge')),
          )),
        ]),
      );
    },
  ));
}
