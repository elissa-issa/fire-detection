import 'dart:async';
import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../models/monitor_camera.dart';
import '../services/analysis_api.dart';
import '../themes/app_theme.dart';

class LiveCameraView extends StatefulWidget {
  const LiveCameraView({
    super.key,
    required this.api,
    required this.camera,
    this.retryDelay = const Duration(seconds: 2),
  });

  final AnalysisApi api;
  final MonitorCamera camera;
  final Duration retryDelay;

  @override
  State<LiveCameraView> createState() => _LiveCameraViewState();
}

class _LiveCameraViewState extends State<LiveCameraView> {
  StreamSubscription<Uint8List>? _subscription;
  Timer? _retry;
  Uint8List? _frame;
  bool _visible = false;
  bool _foreground = true;
  late final AppLifecycleListener _lifecycle;

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(onStateChange: (state) {
      _foreground = state == AppLifecycleState.resumed;
      _sync();
    });
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _visible = TickerMode.valuesOf(context).enabled;
    _sync();
  }

  @override
  void didUpdateWidget(LiveCameraView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.camera.streamUrl != widget.camera.streamUrl) {
      _stop();
      _sync();
    }
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    _stop();
    super.dispose();
  }

  void _sync() {
    if (_visible && _foreground) {
      if (_subscription == null && _retry == null) _connect();
    } else {
      _stop();
    }
  }

  void _connect() {
    _subscription = widget.api.cameraFrames(widget.camera.streamUrl).listen(
      (frame) {
        if (mounted) setState(() => _frame = frame);
      },
      onError: (Object _) => _scheduleRetry(),
      onDone: _scheduleRetry,
      cancelOnError: true,
    );
  }

  void _scheduleRetry() {
    _subscription = null;
    if (!mounted || _retry != null) return;
    _retry = Timer(widget.retryDelay, () {
      _retry = null;
      _sync();
    });
  }

  void _stop() {
    _retry?.cancel();
    _retry = null;
    _subscription?.cancel();
    _subscription = null;
  }

  @override
  Widget build(BuildContext context) {
    final frame = _frame;
    return ColoredBox(
      color: const Color(0xFF151A26),
      child: frame == null || !widget.camera.online
          ? Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
              Icon(widget.camera.online ? Icons.videocam_outlined : Icons.videocam_off_outlined,
                color: Colors.white70, size: 34),
              const SizedBox(height: 6),
              Text(widget.camera.online ? 'Connecting…' : 'Feed offline',
                style: const TextStyle(color: Colors.white70, fontSize: 12)),
            ]))
          : Image.memory(frame, fit: BoxFit.cover, gaplessPlayback: true,
              width: double.infinity, height: double.infinity,
              errorBuilder: (_, _, _) => const SizedBox.shrink()),
    );
  }
}

class CameraVideoFrame extends StatelessWidget {
  const CameraVideoFrame({super.key, required this.api, required this.camera, this.radius = 14});

  final AnalysisApi api;
  final MonitorCamera camera;
  final double radius;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: BorderRadius.circular(radius),
    child: AspectRatio(aspectRatio: 16 / 9, child: Stack(fit: StackFit.expand, children: [
      LiveCameraView(api: api, camera: camera),
      Positioned(left: 10, top: 10, child: _Badge(
        color: camera.online ? FireScopeColors.danger : Colors.black54,
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          const Icon(Icons.circle, size: 7, color: Colors.white),
          const SizedBox(width: 5),
          Text(camera.online ? 'LIVE' : 'OFFLINE', style: const TextStyle(color: Colors.white,
            fontSize: 10, fontWeight: FontWeight.w800, letterSpacing: 0.8)),
        ]),
      )),
      Positioned(right: 10, top: 10, child: _Badge(
        color: Colors.black54,
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Icon(camera.kind == CameraKind.drone ? Icons.flight : Icons.videocam,
            size: 12, color: Colors.white),
          const SizedBox(width: 5),
          Text(camera.id, style: const TextStyle(color: Colors.white, fontSize: 10,
            fontWeight: FontWeight.bold, letterSpacing: 0.6)),
        ]),
      )),
    ])),
  );
}

class _Badge extends StatelessWidget {
  const _Badge({required this.color, required this.child});

  final Color color;
  final Widget child;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
    decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(6)),
    child: child,
  );
}

class CameraStatusChip extends StatelessWidget {
  const CameraStatusChip({super.key, required this.status});

  final CameraStatus status;

  @override
  Widget build(BuildContext context) {
    final color = status.isAlert ? FireScopeColors.danger : FireScopeColors.safe;
    return FittedBox(fit: BoxFit.scaleDown, child: Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(20)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(switch (status) {
          CameraStatus.safe => Icons.check_circle,
          CameraStatus.smoke => Icons.cloud,
          CameraStatus.fire => Icons.local_fire_department,
        }, size: 14, color: color),
        const SizedBox(width: 5),
        Text(status.label, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.bold)),
      ]),
    ));
  }
}

String formatAge(Duration age) {
  final seconds = age.inSeconds < 0 ? 0 : age.inSeconds;
  if (seconds < 60) return '${seconds}s ago';
  if (seconds < 3600) return '${seconds ~/ 60}m ago';
  return '${seconds ~/ 3600}h ago';
}

String formatClock(DateTime time) {
  final local = time.toLocal();
  String two(int value) => value.toString().padLeft(2, '0');
  return '${two(local.hour)}:${two(local.minute)}:${two(local.second)}';
}
