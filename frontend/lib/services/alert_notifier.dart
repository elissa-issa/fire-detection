import 'dart:async';

import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../models/monitor_camera.dart';

abstract interface class AlertNotifier {
  Stream<String> get openedCameras;
  Future<String?> launchCamera();
  Future<bool> show(MonitorAlert alert);
}

class LocalAlertNotifier implements AlertNotifier {
  LocalAlertNotifier({FlutterLocalNotificationsPlugin? plugin})
    : _plugin = plugin ?? FlutterLocalNotificationsPlugin();

  final FlutterLocalNotificationsPlugin _plugin;
  final StreamController<String> _opened = StreamController.broadcast();
  Future<bool>? _ready;

  static const _details = NotificationDetails(
    android: AndroidNotificationDetails(
      'fire_alerts',
      'Fire alerts',
      channelDescription: 'Fire and smoke detected by the monitoring cameras',
      importance: Importance.max,
      priority: Priority.high,
    ),
    iOS: DarwinNotificationDetails(),
  );

  @override
  Stream<String> get openedCameras => _opened.stream;

  Future<bool> _initialize() async {
    try {
      final ready = await _plugin.initialize(
        settings: const InitializationSettings(
          android: AndroidInitializationSettings('@mipmap/ic_launcher'),
          iOS: DarwinInitializationSettings(),
        ),
        onDidReceiveNotificationResponse: (response) {
          final cameraId = response.payload;
          if (cameraId != null && cameraId.isNotEmpty) _opened.add(cameraId);
        },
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

  Future<bool> get _initialized => _ready ??= _initialize();

  @override
  Future<String?> launchCamera() async {
    if (!await _initialized) return null;
    try {
      final details = await _plugin.getNotificationAppLaunchDetails();
      if (details == null || !details.didNotificationLaunchApp) return null;
      final cameraId = details.notificationResponse?.payload;
      return cameraId == null || cameraId.isEmpty ? null : cameraId;
    } catch (_) {
      return null;
    }
  }

  @override
  Future<bool> show(MonitorAlert alert) async {
    if (!await _initialized) return false;
    final confidence = alert.confidence;
    try {
      await _plugin.show(
        id: alert.id,
        title: alert.title,
        body: confidence == null
            ? alert.cameraId
            : '${alert.cameraId} · ${(confidence * 100).round()}% confidence',
        notificationDetails: _details,
        payload: alert.cameraId,
      );
      return true;
    } catch (_) {
      return false;
    }
  }
}
