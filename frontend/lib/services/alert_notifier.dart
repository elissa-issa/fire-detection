import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../models/monitor_event.dart';

abstract interface class AlertNotifier {
  Future<bool> show(MonitorEvent event);
}

class LocalAlertNotifier implements AlertNotifier {
  LocalAlertNotifier({FlutterLocalNotificationsPlugin? plugin})
    : _plugin = plugin ?? FlutterLocalNotificationsPlugin();

  final FlutterLocalNotificationsPlugin _plugin;
  Future<bool>? _ready;

  static const _details = NotificationDetails(
    android: AndroidNotificationDetails(
      'fire_alerts',
      'Fire alerts',
      channelDescription: 'Fire and smoke detected by the monitoring feed',
      importance: Importance.max,
      priority: Priority.high,
    ),
    iOS: DarwinNotificationDetails(),
  );

  Future<bool> _initialize() async {
    try {
      final ready = await _plugin.initialize(
        settings: const InitializationSettings(
          android: AndroidInitializationSettings('@mipmap/ic_launcher'),
          iOS: DarwinInitializationSettings(),
        ),
      );
      await _plugin
          .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin
          >()
          ?.requestNotificationsPermission();
      return ready ?? false;
    } catch (_) {
      return false;
    }
  }

  @override
  Future<bool> show(MonitorEvent event) async {
    if (!await (_ready ??= _initialize())) return false;
    try {
      await _plugin.show(
        id: event.id,
        title: event.analysis.verdict.title,
        body: '${event.source} · ${event.fileName}',
        notificationDetails: _details,
      );
      return true;
    } catch (_) {
      return false;
    }
  }
}
