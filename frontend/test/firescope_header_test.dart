import 'package:fire_detection/widgets/firescope_header.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  for (final width in [320.0, 900.0]) {
    testWidgets('headers share the Analyze layout at width $width', (
      tester,
    ) async {
      await tester.binding.setSurfaceSize(Size(width, 600));
      addTearDown(() => tester.binding.setSurfaceSize(null));

      var backPressed = false;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Column(
              children: [
                const FireScopeHeader(),
                FireScopeHeader(onBack: () => backPressed = true),
              ],
            ),
          ),
        ),
      );

      final headers = find.byType(FireScopeHeader);
      final reference = tester.getRect(headers.first);
      final rightEdge = (width + width.clamp(0, 450)) / 2 - 20;
      for (var index = 0; index < 2; index++) {
        final header = headers.at(index);
        expect(tester.getSize(header).height, reference.height);
        final labels = find.descendant(of: header, matching: find.byType(Text));
        expect(labels, findsOneWidget);
        expect(tester.widget<Text>(labels).data, 'FireScope');
        final notification = find.descendant(
          of: header,
          matching: find.byIcon(Icons.notifications_none),
        );
        expect(tester.getTopRight(notification).dx, rightEdge);
      }
      await tester.tap(find.byIcon(Icons.arrow_back));
      expect(backPressed, isTrue);
      expect(tester.takeException(), isNull);
    });
  }
}
