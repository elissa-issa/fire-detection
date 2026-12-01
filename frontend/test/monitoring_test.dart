import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:fire_detection/models/monitor_camera.dart';
import 'package:fire_detection/screens/camera_screen.dart';
import 'package:fire_detection/screens/monitoring_screen.dart';
import 'package:fire_detection/services/alert_notifier.dart';
import 'package:fire_detection/services/analysis_api.dart';
import 'package:fire_detection/services/mjpeg_decoder.dart';
import 'package:fire_detection/widgets/camera_widgets.dart';
import 'package:fire_detection/widgets/firescope_cards.dart';
import 'package:fire_detection/widgets/firescope_header.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

const serverTime = '2026-12-01T10:00:30Z';

JsonMap cameraJson(
  String id,
  String name, {
  String type = 'cctv',
  String status = 'safe',
  bool online = true,
  int? activeAlertId,
  List<JsonMap>? recent,
}) => {
  'id': id,
  'name': name,
  'type': type,
  'location': null,
  'online': online,
  'status': status,
  'active_alert_id': activeAlertId,
  'last_detection': {
    'at': '2026-12-01T10:00:25Z',
    'verdict': status == 'safe' ? 'no_fire' : status,
    'status': status,
    'confidence': status == 'safe' ? null : 0.87,
    'boxes': status == 'safe' ? 0 : 1,
  },
  'updated_at': '2026-12-01T10:00:25Z',
  'stream_url': '/monitor/cameras/$id/stream',
  'recent_detections': ?recent,
};

JsonMap alertJson(int id, String cameraId, String cameraName, {String status = 'fire'}) => {
  'id': id,
  'camera_id': cameraId,
  'camera_name': cameraName,
  'status': status,
  'confidence': 0.87,
  'created_at': '2026-12-01T10:00:2${id}Z',
  'acknowledged': false,
};

JsonMap snapshotJson(List<JsonMap> cameras, {String models = 'real'}) => {
  'server_time': serverTime,
  'models': {'yolo': models, 'cnn': models, 'unet': models},
  'cameras': cameras,
};

class RecordingNotifier implements AlertNotifier {
  RecordingNotifier({this.available = true});

  final bool available;
  final shown = <int>[];
  final opened = StreamController<String>.broadcast();

  @override
  Stream<String> get openedCameras => opened.stream;

  @override
  Future<String?> launchCamera() async => null;

  @override
  Future<bool> show(MonitorAlert alert) async {
    shown.add(alert.id);
    return available;
  }
}

class FakeBackend {
  FakeBackend({required this.cameras, required this.alertPages, this.models = 'real'});

  final List<JsonMap> cameras;
  final List<JsonMap> alertPages;
  final String models;
  final requests = <String>[];
  int _alertCalls = 0;

  MockClient get client => MockClient((request) async {
    final path = request.url.path;
    requests.add('${request.method} $path${request.url.hasQuery ? '?${request.url.query}' : ''}');
    if (path.endsWith('/stream')) return http.Response('', 404);
    if (path == '/monitor/cameras') {
      return http.Response(jsonEncode(snapshotJson(cameras, models: models)), 200);
    }
    if (path.startsWith('/monitor/cameras/')) {
      final id = path.split('/').last;
      final camera = cameras.firstWhere((camera) => camera['id'] == id);
      return http.Response(jsonEncode({...camera, 'recent_detections': [camera['last_detection']]}), 200);
    }
    if (path == '/monitor/alerts') {
      final page = alertPages[_alertCalls < alertPages.length ? _alertCalls : alertPages.length - 1];
      _alertCalls++;
      return http.Response(jsonEncode(page), 200);
    }
    if (request.method == 'POST' && path.endsWith('/ack')) {
      final id = int.parse(path.split('/')[3]);
      return http.Response(jsonEncode({...alertJson(id, 'CAM-01', 'Forest Camera 1'), 'acknowledged': true}), 200);
    }
    return http.Response('', 404);
  });
}

Future<void> pumpMonitor(WidgetTester tester, FakeBackend backend, AlertNotifier notifier) async {
  tester.view.physicalSize = const Size(900, 2400);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(home: Scaffold(body: MonitoringScreen(
    api: AnalysisApi(baseUrl: 'http://backend.test', client: backend.client),
    notifier: notifier,
    pollInterval: const Duration(seconds: 1),
  ))));
  await tester.pump();
  await tester.pump();
}

Future<void> disposeMonitor(WidgetTester tester) async {
  await tester.pumpWidget(const SizedBox());
  await tester.pump(const Duration(seconds: 3));
}

Uint8List jpeg(int fill) => Uint8List.fromList([0xff, 0xd8, fill, fill, 0xff, 0xd9]);

void main() {
  test('mjpeg decoder splits frames across chunk boundaries', () {
    final decoder = MjpegDecoder();
    final header = utf8.encode('--frame\r\nContent-Type: image/jpeg\r\n\r\n');
    final stream = [...header, ...jpeg(1), 13, 10, ...header, ...jpeg(2), 13, 10];
    final frames = <Uint8List>[];
    for (var i = 0; i < stream.length; i += 5) {
      frames.addAll(decoder.add(stream.sublist(i, i + 5 > stream.length ? stream.length : i + 5)));
    }
    expect(frames, [jpeg(1), jpeg(2)]);
  });

  test('camera models parse the backend response', () {
    final snapshot = CamerasSnapshot.fromJson(snapshotJson([
      cameraJson('UAV-01', 'Drone 1', type: 'drone', status: 'fire', activeAlertId: 4),
    ]));
    final camera = snapshot.cameras.single;
    expect(camera.kind, CameraKind.drone);
    expect(camera.status, CameraStatus.fire);
    expect(camera.isAlerting, isTrue);
    expect(camera.lastDetection?.confidence, 0.87);
    expect(MonitorAlert.fromJson(alertJson(4, 'UAV-01', 'Drone 1')).title, 'Fire detected – Drone 1');
  });

  testWidgets('shows camera cards, sorts alerts first and notifies only new alerts', (tester) async {
    final backend = FakeBackend(
      cameras: [
        cameraJson('CAM-01', 'Forest Camera 1'),
        cameraJson('CAM-02', 'Forest Camera 2', status: 'fire', activeAlertId: 1),
        cameraJson('UAV-01', 'Drone 1', type: 'drone', online: false),
      ],
      alertPages: [
        {'last_id': 1, 'unacknowledged': 1, 'alerts': [alertJson(1, 'CAM-02', 'Forest Camera 2')]},
        {'last_id': 2, 'unacknowledged': 2, 'alerts': [alertJson(2, 'CAM-01', 'Forest Camera 1', status: 'smoke')]},
      ],
    );
    final notifier = RecordingNotifier();
    await pumpMonitor(tester, backend, notifier);

    expect(notifier.shown, isEmpty);
    expect(find.descendant(of: find.byType(FireScopeHeaderBell), matching: find.text('1')), findsOneWidget);
    expect(find.byIcon(Icons.notifications_none), findsOneWidget);
    expect(find.text('Fire detected'), findsOneWidget);
    expect(find.text('Safe'), findsNWidgets(2));
    expect(find.text('2 / 3'), findsOneWidget);
    expect(find.text('LIVE'), findsNWidgets(2));
    expect(find.text('OFFLINE'), findsOneWidget);
    expect(find.text('Updated 5s ago · CCTV'), findsNWidgets(2));
    expect(tester.getTopLeft(find.text('Forest Camera 2')).dy,
      lessThan(tester.getTopLeft(find.text('Forest Camera 1')).dy));
    expect(find.text('Acknowledge'), findsOneWidget);

    await tester.pump(const Duration(seconds: 1));
    await tester.pump();
    expect(notifier.shown, [2]);
    expect(backend.requests.where((r) => r.startsWith('GET /monitor/alerts')).take(2),
      ['GET /monitor/alerts?after_id=0', 'GET /monitor/alerts?after_id=1']);

    await tester.tap(find.text('Acknowledge'));
    await tester.pump();
    expect(backend.requests, contains('POST /monitor/alerts/1/ack'));

    await disposeMonitor(tester);
  });

  testWidgets('demo models are reported instead of shown', (tester) async {
    final backend = FakeBackend(
      cameras: [cameraJson('CAM-01', 'Forest Camera 1')],
      alertPages: [{'last_id': 0, 'unacknowledged': 0, 'alerts': []}],
      models: 'fake',
    );
    await pumpMonitor(tester, backend, RecordingNotifier());

    expect(find.textContaining('demo models'), findsOneWidget);
    expect(find.text('Forest Camera 1'), findsNothing);
    await disposeMonitor(tester);
  });

  testWidgets('falls back to an in-app banner when notifications are unavailable', (tester) async {
    final backend = FakeBackend(
      cameras: [cameraJson('CAM-01', 'Forest Camera 1', status: 'fire', activeAlertId: 1)],
      alertPages: [
        {'last_id': 0, 'unacknowledged': 0, 'alerts': []},
        {'last_id': 1, 'unacknowledged': 1, 'alerts': [alertJson(1, 'CAM-01', 'Forest Camera 1')]},
      ],
    );
    await pumpMonitor(tester, backend, RecordingNotifier(available: false));
    await tester.pump(const Duration(seconds: 1));
    await tester.pump();
    await tester.pump();

    expect(find.widgetWithText(SnackBar, 'Fire detected – Forest Camera 1'), findsOneWidget);
    await disposeMonitor(tester);
  });

  testWidgets('tapping a notification opens that camera', (tester) async {
    final backend = FakeBackend(
      cameras: [
        cameraJson('CAM-01', 'Forest Camera 1'),
        cameraJson('UAV-01', 'Drone 1', type: 'drone', status: 'smoke', activeAlertId: 3),
      ],
      alertPages: [{'last_id': 3, 'unacknowledged': 1, 'alerts': []}],
    );
    final notifier = RecordingNotifier();
    await pumpMonitor(tester, backend, notifier);

    notifier.opened.add('UAV-01');
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 400));
    await tester.pump();

    expect(find.byType(CameraScreen), findsOneWidget);
    expect(find.text('Recent detections'), findsOneWidget);
    expect(find.text('Smoke Detected'), findsWidgets);
    expect(backend.requests, contains('GET /monitor/cameras/UAV-01'));
    await disposeMonitor(tester);
  });

  for (final textScale in [1.0, 1.3, 2.0]) {
    testWidgets('dashboard and camera view fit a 360 px phone at text scale $textScale', (tester) async {
      tester.platformDispatcher.textScaleFactorTestValue = textScale;
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      tester.view.physicalSize = const Size(360, 780);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final backend = FakeBackend(
        cameras: [
          cameraJson('CAM-01', 'Forest Camera 1', status: 'smoke', activeAlertId: 1),
          cameraJson('UAV-01', 'Drone 1', type: 'drone'),
        ],
        alertPages: [{'last_id': 1, 'unacknowledged': 1, 'alerts': []}],
      );
      await tester.pumpWidget(MaterialApp(home: Scaffold(body: MonitoringScreen(
        api: AnalysisApi(baseUrl: 'http://backend.test', client: backend.client),
        notifier: RecordingNotifier(),
        pollInterval: const Duration(seconds: 1),
      ))));
      await tester.pump();
      await tester.pump();
      expect(find.text('Smoke detected'), findsOneWidget);
      await tester.drag(find.byType(ListView).first, const Offset(0, -600));
      await tester.pump();

      await tester.tap(find.text('Forest Camera 1'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 400));
      await tester.pump();
      expect(find.byType(CameraScreen), findsOneWidget);
      for (final value in ['CCTV', formatClock(DateTime.utc(2026, 12, 1, 10, 0, 25)), 'Smoke Detected', '87%']) {
        expect(find.descendant(of: find.byType(DetailTile), matching: find.text(value)), findsOneWidget,
          reason: value);
      }
      await tester.drag(find.byType(ListView).last, const Offset(0, -400));
      await tester.pump();
      await disposeMonitor(tester);
    });
  }
}
