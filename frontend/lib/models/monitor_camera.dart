import 'analysis_result.dart';

typedef JsonMap = Map<String, Object?>;

enum CameraKind {
  cctv('cctv', 'CCTV'),
  drone('drone', 'Drone');

  const CameraKind(this.code, this.label);
  final String code;
  final String label;

  static CameraKind fromCode(Object? code) => values.firstWhere(
    (kind) => kind.code == code,
    orElse: () => throw const FormatException('Unknown camera type'),
  );
}

enum CameraStatus {
  safe('safe', 'Safe', 0),
  smoke('smoke', 'Smoke detected', 1),
  fire('fire', 'Fire detected', 2);

  const CameraStatus(this.code, this.label, this.severity);
  final String code;
  final String label;
  final int severity;

  bool get isAlert => this != safe;

  static CameraStatus fromCode(Object? code) => values.firstWhere(
    (status) => status.code == code,
    orElse: () => throw const FormatException('Unknown camera status'),
  );
}

AnalysisVerdict parseVerdict(Object? code) => AnalysisVerdict.values.firstWhere(
  (verdict) => verdict.code == code,
  orElse: () => throw const FormatException('Unknown analysis verdict'),
);

DateTime parseTime(Object? value) => DateTime.parse(value as String);

double? parseOptionalDouble(Object? value) => (value as num?)?.toDouble();

List<JsonMap> parseList(Object? value) =>
    (value as List<Object?>).map((item) => item as JsonMap).toList();

class CameraDetection {
  CameraDetection.fromJson(JsonMap json)
    : at = parseTime(json['at']),
      verdict = parseVerdict(json['verdict']),
      status = CameraStatus.fromCode(json['status']),
      confidence = parseOptionalDouble(json['confidence']),
      boxes = json['boxes'] as int;

  final DateTime at;
  final AnalysisVerdict verdict;
  final CameraStatus status;
  final double? confidence;
  final int boxes;
}

class MonitorCamera {
  MonitorCamera.fromJson(JsonMap json)
    : id = json['id'] as String,
      name = json['name'] as String,
      kind = CameraKind.fromCode(json['type']),
      location = json['location'] as String?,
      online = json['online'] as bool,
      status = CameraStatus.fromCode(json['status']),
      activeAlertId = json['active_alert_id'] as int?,
      lastDetection = json['last_detection'] == null
          ? null
          : CameraDetection.fromJson(json['last_detection'] as JsonMap),
      updatedAt = json['updated_at'] == null ? null : parseTime(json['updated_at']),
      streamUrl = json['stream_url'] as String,
      recentDetections = json['recent_detections'] == null
          ? const []
          : List.unmodifiable(parseList(json['recent_detections']).map(CameraDetection.fromJson));

  final String id;
  final String name;
  final CameraKind kind;
  final String? location;
  final bool online;
  final CameraStatus status;
  final int? activeAlertId;
  final CameraDetection? lastDetection;
  final DateTime? updatedAt;
  final String streamUrl;
  final List<CameraDetection> recentDetections;

  bool get isAlerting => status.isAlert || activeAlertId != null;
}

class CamerasSnapshot {
  CamerasSnapshot.fromJson(JsonMap json)
    : serverTime = parseTime(json['server_time']),
      models = parseAnalysisModels(json['models'] as JsonMap),
      cameras = List.unmodifiable(parseList(json['cameras']).map(MonitorCamera.fromJson));

  final DateTime serverTime;
  final AnalysisModels models;
  final List<MonitorCamera> cameras;
}

class MonitorAlert {
  MonitorAlert.fromJson(JsonMap json)
    : id = json['id'] as int,
      cameraId = json['camera_id'] as String,
      cameraName = json['camera_name'] as String,
      status = CameraStatus.fromCode(json['status']),
      confidence = parseOptionalDouble(json['confidence']),
      createdAt = parseTime(json['created_at']),
      acknowledged = json['acknowledged'] as bool;

  final int id;
  final String cameraId;
  final String cameraName;
  final CameraStatus status;
  final double? confidence;
  final DateTime createdAt;
  final bool acknowledged;

  String get title => '${status.label} – $cameraName';
}

class AlertsPage {
  AlertsPage.fromJson(JsonMap json)
    : lastId = json['last_id'] as int,
      unacknowledged = json['unacknowledged'] as int,
      alerts = List.unmodifiable(parseList(json['alerts']).map(MonitorAlert.fromJson));

  final int lastId;
  final int unacknowledged;
  final List<MonitorAlert> alerts;
}
