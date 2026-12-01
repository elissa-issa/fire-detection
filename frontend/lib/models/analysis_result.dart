import 'dart:convert';
import 'dart:typed_data';

enum AnalysisVerdict {
  noFire('no_fire', 'No Fire Detected'),
  fire('fire', 'Fire Detected'),
  smoke('smoke', 'Smoke Detected'),
  fireSmoke('fire_smoke', 'Fire and Smoke Detected'),
  possibleFalseAlarm('possible_false_alarm', 'Possible False Alarm');

  const AnalysisVerdict(this.code, this.title);
  final String code;
  final String title;
}

enum FireSeverity { none, low, medium, high }

typedef Detection = ({
  double x1,
  double y1,
  double x2,
  double y2,
  String label,
  double confidence,
});
typedef Classification = ({
  String label,
  double confidence,
  Map<String, double> probabilities,
});
typedef Segmentation = ({
  double areaPercent,
  double? areaM2,
  FireSeverity? severity,
  Uint8List overlay,
});
typedef AnalysisTimings = ({
  double yoloMs,
  double? cnnMs,
  double? unetMs,
  double totalMs,
});

enum ModelMode { real, fake }

typedef AnalysisModels = ({ModelMode yolo, ModelMode cnn, ModelMode unet});

AnalysisModels parseAnalysisModels(Map<String, dynamic> json) => (
  yolo: ModelMode.values.byName(json['yolo'] as String),
  cnn: ModelMode.values.byName(json['cnn'] as String),
  unet: ModelMode.values.byName(json['unet'] as String),
);

class AnalysisResult {
  AnalysisResult.fromJson(Map<String, dynamic> json)
    : verdict = AnalysisVerdict.values.firstWhere(
        (verdict) => verdict.code == json['verdict'],
        orElse: () => throw const FormatException('Unknown analysis verdict'),
      ),
      message = json['message'] as String,
      falseAlarm = json['false_alarm'] as bool,
      imageWidth = json['image_width'] as int,
      imageHeight = json['image_height'] as int,
      droneHeightM = (json['drone_height_m'] as num?)?.toDouble(),
      detections = List.unmodifiable(
        (json['detections'] as List).map(
          (box) => (
            x1: _number(box['x1']),
            y1: _number(box['y1']),
            x2: _number(box['x2']),
            y2: _number(box['y2']),
            label: box['label'] as String,
            confidence: _number(box['confidence']),
          ),
        ),
      ),
      classification = _classification(
        json['classification'] as Map<String, dynamic>?,
      ),
      segmentation = _segmentation(
        json['segmentation'] as Map<String, dynamic>?,
      ),
      annotatedImage = base64Decode(
        json['annotated_image_png_base64'] as String,
      ),
      timings = _timings(json['timings_ms'] as Map<String, dynamic>),
      models = parseAnalysisModels(json['models'] as Map<String, dynamic>);

  final AnalysisVerdict verdict;
  final String message;
  final bool falseAlarm;
  final int imageWidth;
  final int imageHeight;
  final double? droneHeightM;
  final List<Detection> detections;
  final Classification? classification;
  final Segmentation? segmentation;
  final Uint8List annotatedImage;
  final AnalysisTimings timings;
  final AnalysisModels models;

  static double _number(Object? value) => (value as num).toDouble();

  static Classification? _classification(Map<String, dynamic>? json) {
    if (json == null) return null;
    return (
      label: json['label'] as String,
      confidence: _number(json['confidence']),
      probabilities: Map.unmodifiable(
        (json['probabilities'] as Map<String, dynamic>).map(
          (key, value) => MapEntry(key, _number(value)),
        ),
      ),
    );
  }

  static Segmentation? _segmentation(Map<String, dynamic>? json) {
    if (json == null) return null;
    return (
      areaPercent: _number(json['area_percent']),
      areaM2: (json['area_m2'] as num?)?.toDouble(),
      severity: FireSeverity.values.asNameMap()[json['severity']],
      overlay: base64Decode(json['overlay_png_base64'] as String),
    );
  }

  static AnalysisTimings _timings(Map<String, dynamic> json) => (
    yoloMs: _number(json['yolo_ms']),
    cnnMs: (json['cnn_ms'] as num?)?.toDouble(),
    unetMs: (json['unet_ms'] as num?)?.toDouble(),
    totalMs: _number(json['total_ms']),
  );
}
