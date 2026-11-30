import 'dart:async';
import 'dart:convert';

import 'package:fire_detection/screens/analyze_home_screen.dart';
import 'package:fire_detection/screens/image_preview_screen.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

final pngBytes = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8'
  '/x8AAwMCAO+jJ1sAAAAASUVORK5CYII=',
);

class TestPicker extends ImagePicker {
  final sources = <ImageSource>[];
  Future<XFile?> Function()? select;
  XFile? recovered;

  @override
  Future<LostDataResponse> retrieveLostData() async => recovered == null
      ? LostDataResponse.empty()
      : LostDataResponse(files: [recovered!]);

  @override
  Future<XFile?> pickImage({
    required ImageSource source,
    double? maxWidth,
    double? maxHeight,
    int? imageQuality,
    CameraDevice preferredCameraDevice = CameraDevice.rear,
    bool requestFullMetadata = true,
  }) async {
    sources.add(source);
    return select?.call();
  }
}

Future<void> openHome(WidgetTester tester, TestPicker picker) =>
    tester.pumpWidget(MaterialApp(home: AnalyzeHomeScreen(imagePicker: picker)));

void main() {
  testWidgets('gallery opens preview and retake returns to Analyze', (
    tester,
  ) async {
    final picker = TestPicker()
      ..select = () async => XFile.fromData(
        pngBytes,
        name: 'gallery.png',
        path: 'gallery.png',
      );
    await openHome(tester, picker);
    await tester.ensureVisible(find.text('Upload from Gallery'));
    await tester.tap(find.text('Upload from Gallery'));
    await tester.pumpAndSettle();
    expect(picker.sources, [ImageSource.gallery]);
    final preview = tester.widget<ImagePreviewScreen>(
      find.byType(ImagePreviewScreen),
    );
    expect(preview.imageBytes, pngBytes);
    expect(find.text('gallery.png'), findsOneWidget);
    expect(tester.widget<Image>(find.byType(Image)).fit, BoxFit.contain);

    final retake = find.text('Retake Photo');
    await tester.ensureVisible(retake);
    await tester.tap(retake);
    await tester.pumpAndSettle();
    expect(find.text('Take Photo'), findsOneWidget);
  });

  testWidgets('camera cancellation releases the guard after rapid taps', (
    tester,
  ) async {
    final pending = Completer<XFile?>();
    final picker = TestPicker()..select = () => pending.future;
    await openHome(tester, picker);
    final camera = find.text('Take Photo');
    await tester.tap(camera);
    await tester.tap(camera);
    expect(picker.sources, [ImageSource.camera]);
    pending.complete(null);
    await tester.pumpAndSettle();
    expect(find.byType(ImagePreviewScreen), findsNothing);

    picker.select = () async => throw PlatformException(
      code: 'camera_access_denied',
    );
    await tester.tap(camera);
    await tester.pumpAndSettle();
    expect(picker.sources, [ImageSource.camera, ImageSource.camera]);
    expect(find.textContaining('Camera access is unavailable'), findsOneWidget);
  });

  testWidgets('gallery rejects unsupported bytes despite a JPEG filename', (
    tester,
  ) async {
    final picker = TestPicker()
      ..select = () async => XFile.fromData(
        Uint8List.fromList([0, 0, 0, 24, 102, 116, 121, 112]),
        name: 'photo.jpg',
        path: 'photo.jpg',
      );
    await openHome(tester, picker);
    await tester.ensureVisible(find.text('Upload from Gallery'));
    await tester.tap(find.text('Upload from Gallery'));
    await tester.pumpAndSettle();
    expect(find.text('Choose a JPEG or PNG image.'), findsOneWidget);
    expect(find.byType(ImagePreviewScreen), findsNothing);
  });

  testWidgets('camera handles an empty capture and previews the next one', (
    tester,
  ) async {
    final picker = TestPicker()
      ..select = () async => XFile.fromData(
        Uint8List(0),
        name: 'empty.png',
        path: 'empty.png',
      );
    await openHome(tester, picker);
    final camera = find.text('Take Photo');
    await tester.tap(camera);
    await tester.pumpAndSettle();
    expect(find.text('This image could not be read.'), findsOneWidget);
    expect(find.byType(ImagePreviewScreen), findsNothing);
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpAndSettle();

    picker.select = () async => XFile.fromData(
      pngBytes,
      name: 'capture.png',
      path: 'capture.png',
    );
    await tester.tap(camera);
    await tester.pumpAndSettle();
    expect(picker.sources, [ImageSource.camera, ImageSource.camera]);
    expect(find.text('capture.png'), findsOneWidget);
  });

  testWidgets('Android opens an image recovered at startup', (tester) async {
    debugDefaultTargetPlatformOverride = TargetPlatform.android;
    addTearDown(() => debugDefaultTargetPlatformOverride = null);
    final picker = TestPicker()
      ..recovered = XFile.fromData(
        pngBytes,
        name: 'recovered.png',
        path: 'recovered.png',
      );
    await openHome(tester, picker);
    await tester.pumpAndSettle();
    expect(find.text('recovered.png'), findsOneWidget);
    debugDefaultTargetPlatformOverride = null;
  });

  for (final (label, fileName) in [
    ('Smoke', 'smoke1.jpg'),
    ('Fire', 'fire1.jpg'),
  ]) {
    testWidgets('$label sample uses its bundled image', (tester) async {
      final asset = await tester.runAsync(
        () => rootBundle.load('assets/images/$fileName'),
      );
      await openHome(tester, TestPicker());
      final card = find.text(label);
      await tester.ensureVisible(card);
      await tester.tap(card);
      await tester.pumpAndSettle();
      final preview = tester.widget<ImagePreviewScreen>(
        find.byType(ImagePreviewScreen),
      );
      expect(preview.fileName, fileName);
      expect(preview.imageBytes, Uint8List.sublistView(asset!));
      await tester.tap(find.byIcon(Icons.arrow_back));
      await tester.pumpAndSettle();
      expect(find.byType(AnalyzeHomeScreen), findsOneWidget);
    });
  }
}
