import 'dart:convert';

import 'package:fire_detection/models/monitor_event.dart';
import 'package:fire_detection/screens/monitoring_screen.dart';
import 'package:fire_detection/services/alert_notifier.dart';
import 'package:fire_detection/services/analysis_api.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

const png =
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8'
    '/x8AAwMCAO+jJ1sAAAAASUVORK5CYII=';

Map<String, Object?> eventJson(int id, String verdict, {String models = 'real'}) => {
  'id': id,
  'source': 'camera-1',
  'file_name': 'frame_$id.jpg',
  'received_at': '2026-11-30T10:00:0${id}Z',
  'alert': verdict != 'no_fire',
  'analysis': {
    'verdict': verdict,
    'message': 'Backend verdict message',
    'false_alarm': false,
    'image_width': 1,
    'image_height': 1,
    'drone_height_m': null,
    'detections': [],
    'classification': null,
    'segmentation': null,
    'annotated_image_png_base64': png,
    'timings_ms': {'yolo_ms': 1, 'cnn_ms': null, 'unet_ms': null, 'total_ms': 1},
    'models': {'yolo': models, 'cnn': models, 'unet': models},
  },
};

class RecordingNotifier implements AlertNotifier {
  final shown = <int>[];

  @override
  Future<bool> show(MonitorEvent event) async {
    shown.add(event.id);
    return true;
  }
}

void main() {
  testWidgets('only alerts that arrive after the first poll are notified', (tester) async {
    final pages = [
      {'last_id': 1, 'events': [eventJson(1, 'fire')]},
      {'last_id': 3, 'events': [eventJson(2, 'no_fire'), eventJson(3, 'fire_smoke')]},
    ];
    final afterIds = <String?>[];
    final client = MockClient((request) async {
      afterIds.add(request.url.queryParameters['after_id']);
      final page = afterIds.length <= pages.length ? pages[afterIds.length - 1] : {'last_id': 3, 'events': []};
      return http.Response(jsonEncode(page), 200);
    });
    final notifier = RecordingNotifier();
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: MonitoringScreen(
      api: AnalysisApi(baseUrl: 'http://backend.test', client: client),
      notifier: notifier,
      pollInterval: const Duration(seconds: 1),
    ))));

    await tester.tap(find.text('Start'));
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    await tester.pump();

    expect(afterIds.take(2), ['0', '1']);
    expect(notifier.shown, [3]);
    expect(find.text('frame_3.jpg'), findsOneWidget);
    expect(find.text('frame_1.jpg'), findsOneWidget);

    await tester.tap(find.text('Stop'));
    await tester.pump();
  });

  testWidgets('demo models are reported instead of shown', (tester) async {
    final client = MockClient((_) async => http.Response(
      jsonEncode({'last_id': 1, 'events': [eventJson(1, 'fire', models: 'fake')]}), 200));
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: MonitoringScreen(
      api: AnalysisApi(baseUrl: 'http://backend.test', client: client),
      notifier: RecordingNotifier(),
    ))));

    await tester.tap(find.text('Start'));
    await tester.pump();
    await tester.pump();

    expect(find.textContaining('demo models'), findsOneWidget);
    await tester.tap(find.text('Stop'));
    await tester.pump();
  });
}
