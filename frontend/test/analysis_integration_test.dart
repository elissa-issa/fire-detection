import 'dart:async';
import 'dart:convert';

import 'package:fire_detection/models/analysis_history.dart';
import 'package:fire_detection/models/analysis_result.dart';
import 'package:fire_detection/screens/fire_detected_screen.dart';
import 'package:fire_detection/screens/history_screen.dart';
import 'package:fire_detection/screens/image_preview_screen.dart';
import 'package:fire_detection/screens/no_fire_screen.dart';
import 'package:fire_detection/services/analysis_api.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

const png =
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8'
    '/x8AAwMCAO+jJ1sAAAAASUVORK5CYII=';
final bytes = base64Decode(png);
const realModels = {'yolo': 'real', 'cnn': 'real', 'unet': 'real'};

Map<String, Object?> responseJson(AnalysisVerdict verdict) {
  final detected = verdict != AnalysisVerdict.noFire;
  final smokeOnly = verdict == AnalysisVerdict.smoke;
  final segmented = detected && !smokeOnly;
  return {
    'verdict': verdict.code,
    'message': 'Backend verdict message',
    'false_alarm': verdict == AnalysisVerdict.possibleFalseAlarm,
    'image_width': 1,
    'image_height': 1,
    'drone_height_m': null,
    'detections': detected
        ? [
            {
              'x1': 0,
              'y1': 0,
              'x2': 1,
              'y2': 1,
              'label': smokeOnly ? 'smoke' : 'fire',
              'confidence': 0.7,
            },
          ]
        : [],
    'classification': detected
        ? {
            'label': switch (verdict) {
              AnalysisVerdict.possibleFalseAlarm => 'neither',
              AnalysisVerdict.fireSmoke => 'fire_smoke',
              _ => smokeOnly ? 'smoke' : 'fire',
            },
            'confidence': 0.99,
            'probabilities': {'fire': 0.99, 'smoke': 0.01},
          }
        : null,
    'segmentation': segmented
        ? {'area_percent': 2.97, 'area_m2': null, 'overlay_png_base64': png}
        : null,
    'annotated_image_png_base64': png,
    'timings_ms': {
      'yolo_ms': 10,
      'cnn_ms': detected ? 5 : null,
      'unet_ms': segmented ? 3 : null,
      'total_ms': 20,
    },
    'models': realModels,
  };
}

http.Response successful(AnalysisVerdict verdict) =>
    http.Response(jsonEncode(responseJson(verdict)), 200);

Future<void> openPreview(WidgetTester tester, AnalysisApi api) =>
    tester.pumpWidget(
      MaterialApp(
        home: ImagePreviewScreen(
          api: api,
          imageBytes: bytes,
          fileName: 'photo.png',
        ),
      ),
    );

Future<void> tapText(WidgetTester tester, String label) async {
  final target = find.text(label);
  if (target.evaluate().isEmpty) {
    await tester.scrollUntilVisible(target, 150);
  }
  await tester.ensureVisible(target);
  await tester.tap(target);
}

void main() {
  setUp(AnalysisHistory.clear);
  tearDown(AnalysisHistory.clear);

  test(
    'parses stages, coordinates, timings, probabilities and base64 bytes',
    () {
      final result = AnalysisResult.fromJson(
        responseJson(AnalysisVerdict.fire),
      );
      expect(result.detections.single.x2, 1);
      expect(result.classification!.probabilities['fire'], .99);
      expect(result.segmentation!.areaPercent, 2.97);
      expect(result.segmentation!.overlay, bytes);
      expect(result.annotatedImage, bytes);
      expect(result.timings.unetMs, 3);
      expect(result.models.unet, ModelMode.real);
      final skipped = AnalysisResult.fromJson(
        responseJson(AnalysisVerdict.noFire),
      );
      expect(skipped.detections, isEmpty);
      expect(skipped.classification, isNull);
      expect(skipped.segmentation, isNull);
      expect(skipped.timings.cnnMs, isNull);
    },
  );

  test(
    'uses configurable URL, multipart filename and MIME, and omits height',
    () async {
      final api = AnalysisApi(
        baseUrl: 'http://example.test:8000/',
        client: MockClient((request) async {
          if (request.method == 'GET') {
            expect(request.url.path, '/health');
            return http.Response(
              jsonEncode({'status': 'ok', 'models': realModels}),
              200,
            );
          }
          expect(request.url.toString(), 'http://example.test:8000/analyze');
          expect(
            request.headers['content-type'],
            startsWith('multipart/form-data;'),
          );
          final form = latin1.decode(request.bodyBytes);
          expect(form, contains('name="file"; filename="photo.png"'));
          expect(form, contains('content-type: image/png'));
          expect(form, isNot(contains('drone_height_m')));
          return successful(AnalysisVerdict.fire);
        }),
      );
      expect((await api.health()).models.yolo, ModelMode.real);
      expect(
        (await api.analyze(imageBytes: bytes, fileName: 'photo.png')).verdict,
        AnalysisVerdict.fire,
      );
    },
  );

  test(
    'reports connection failure, timeout, invalid JSON and fake models',
    () async {
      for (final (handler, message)
          in <(Future<http.Response> Function(http.Request), String)>[
            (
              (_) async => throw http.ClientException('connection failed'),
              'Could not reach',
            ),
            ((_) => Completer<http.Response>().future, 'took too long'),
            (
              (_) async => http.Response('invalid JSON', 200),
              'invalid analysis response',
            ),
            (
              (_) async => http.Response(
                jsonEncode({
                  ...responseJson(AnalysisVerdict.fire),
                  'models': {...realModels, 'unet': 'fake'},
                }),
                200,
              ),
              'using demo models',
            ),
          ]) {
        final api = AnalysisApi(
          client: MockClient(handler),
          timeout: const Duration(milliseconds: 30),
        );
        await expectLater(
          api.analyze(imageBytes: bytes, fileName: 'photo.png'),
          throwsA(
            isA<AnalysisApiException>().having(
              (error) => error.message,
              'message',
              contains(message),
            ),
          ),
        );
      }
    },
  );

  for (final verdict in AnalysisVerdict.values) {
    testWidgets('${verdict.code} routes to the correct result', (tester) async {
      final api = AnalysisApi(
        client: MockClient((_) async => successful(verdict)),
      );
      await openPreview(tester, api);
      await tapText(tester, 'Analyze Image');
      await tester.pumpAndSettle();
      expect(find.byType(ImagePreviewScreen), findsNothing);
      expect(
        find.byType(
          verdict == AnalysisVerdict.noFire ? NoFireScreen : FireDetectedScreen,
        ),
        findsOneWidget,
      );
      expect(find.text(verdict.title), findsOneWidget);
      if (verdict == AnalysisVerdict.possibleFalseAlarm) {
        expect(find.text('UNCERTAIN RESULT'), findsOneWidget);
      }
    });
  }

  testWidgets(
    'in-flight upload disables Analyze; HTTP error leaves the image and permits retry',
    (tester) async {
      final pending = Completer<http.Response>();
      var calls = 0;
      final api = AnalysisApi(
        client: MockClient((_) {
          calls++;
          return calls == 1
              ? pending.future
              : Future.value(successful(AnalysisVerdict.fire));
        }),
      );
      await openPreview(tester, api);
      await tapText(tester, 'Analyze Image');
      await tester.pump();
      await tapText(tester, 'Analyzing Image…');
      expect(calls, 1);
      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      pending.complete(http.Response('', 413));
      await tester.pumpAndSettle();
      expect(
        find.textContaining('exceeds the server upload limit'),
        findsOneWidget,
      );
      expect(find.text('photo.png'), findsOneWidget);
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();
      await tapText(tester, 'Analyze Image');
      await tester.pumpAndSettle();
      expect(calls, 2);
      expect(find.byType(FireDetectedScreen), findsOneWidget);
    },
  );

  testWidgets('saved uncertain analysis reopens and cannot be saved twice', (
    tester,
  ) async {
    final entry = SavedAnalysis(
      result: AnalysisResult.fromJson(
        responseJson(AnalysisVerdict.possibleFalseAlarm),
      ),
      fileName: 'photo.png',
      imageBytes: bytes,
    );
    await tester.pumpWidget(
      MaterialApp(home: FireDetectedScreen(analysis: entry)),
    );
    await tapText(tester, 'Save to History');
    await tester.pumpAndSettle();
    AnalysisHistory.save(entry);
    expect(AnalysisHistory.entries.value, [entry]);

    await tester.pumpWidget(
      const MaterialApp(home: Scaffold(body: HistoryScreen())),
    );
    await tester.pumpAndSettle();
    await tapText(tester, 'photo.png');
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<FireDetectedScreen>(find.byType(FireDetectedScreen))
          .analysis,
      same(entry),
    );
    expect(find.text('UNCERTAIN RESULT'), findsOneWidget);
    final saved = find.widgetWithText(OutlinedButton, 'Saved in History');
    await tester.scrollUntilVisible(saved, 150);
    expect(tester.widget<OutlinedButton>(saved).onPressed, isNull);
  });
}
