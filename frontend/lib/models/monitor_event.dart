import 'analysis_result.dart';

class MonitorEvent {
  MonitorEvent.fromJson(Map<String, dynamic> json)
    : id = json['id'] as int,
      source = json['source'] as String,
      fileName = json['file_name'] as String,
      receivedAt = DateTime.parse(json['received_at'] as String),
      alert = json['alert'] as bool,
      analysis = AnalysisResult.fromJson(
        json['analysis'] as Map<String, dynamic>,
      );

  final int id;
  final String source;
  final String fileName;
  final DateTime receivedAt;
  final bool alert;
  final AnalysisResult analysis;
}

typedef MonitorEventsPage = ({int lastId, List<MonitorEvent> events});
