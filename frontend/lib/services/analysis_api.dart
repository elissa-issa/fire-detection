import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import '../models/analysis_result.dart';
import '../models/monitor_camera.dart';
import 'mjpeg_decoder.dart';
import 'stream_client.dart';

class AnalysisApiException implements Exception {
  const AnalysisApiException(this.message);
  final String message;
}

class AnalysisApi {
  const AnalysisApi({
    this.baseUrl = const String.fromEnvironment(
      'FIRESCOPE_API_URL',
      defaultValue: 'http://127.0.0.1:8000',
    ),
    this.timeout = const Duration(seconds: 120),
    this.client,
  });

  final String baseUrl;
  final Duration timeout;
  final http.Client? client;

  Future<({String status, AnalysisModels models})> health() async {
    final json = await _send(http.Request('GET', _endpoint('/health')));
    return _parse(
      () => (
        status: json['status'] as String,
        models: parseAnalysisModels(json['models'] as Map<String, dynamic>),
      ),
    );
  }

  Future<AnalysisResult> analyze({
    required Uint8List imageBytes,
    required String fileName,
    double? droneHeightM,
  }) async {
    final subtype = imageSubtype(imageBytes);
    if (subtype == null) {
      throw const AnalysisApiException('Choose a valid JPEG or PNG image.');
    }
    if (droneHeightM != null && (!droneHeightM.isFinite || droneHeightM <= 0)) {
      throw const AnalysisApiException(
        'Drone height must be greater than zero.',
      );
    }
    final request = http.MultipartRequest('POST', _endpoint('/analyze'));
    request.files.add(
      http.MultipartFile.fromBytes(
        'file',
        imageBytes,
        filename: fileName,
        contentType: MediaType('image', subtype),
      ),
    );
    if (droneHeightM != null) {
      request.fields['drone_height_m'] = droneHeightM.toString();
    }
    final json = await _send(request);
    _requireRealModels(
      _parse(() => parseAnalysisModels(json['models'] as Map<String, dynamic>)),
    );
    return _parse(() => AnalysisResult.fromJson(json));
  }

  Future<CamerasSnapshot> cameras() async {
    final json = await _send(http.Request('GET', _endpoint('/monitor/cameras')));
    final snapshot = _parse(() => CamerasSnapshot.fromJson(json));
    _requireRealModels(snapshot.models);
    return snapshot;
  }

  Future<MonitorCamera> camera(String id) async {
    final json = await _send(
      http.Request('GET', _endpoint('/monitor/cameras/${Uri.encodeComponent(id)}')),
    );
    return _parse(() => MonitorCamera.fromJson(json));
  }

  Future<AlertsPage> alerts({int afterId = 0}) async {
    final uri = _endpoint(
      '/monitor/alerts',
    ).replace(queryParameters: {'after_id': '$afterId'});
    final json = await _send(http.Request('GET', uri));
    return _parse(() => AlertsPage.fromJson(json));
  }

  Future<MonitorAlert> acknowledgeAlert(int id) async {
    final json = await _send(
      http.Request('POST', _endpoint('/monitor/alerts/$id/ack')),
    );
    return _parse(() => MonitorAlert.fromJson(json));
  }

  Stream<Uint8List> cameraFrames(String streamPath) async* {
    final streamClient = client ?? createStreamClient();
    try {
      final response = await streamClient.send(
        http.Request('GET', _endpoint(streamPath)),
      );
      if (response.statusCode != 200) {
        throw AnalysisApiException(
          'The camera stream returned HTTP ${response.statusCode}.',
        );
      }
      yield* MjpegDecoder.frames(response.stream);
    } on http.ClientException {
      throw const AnalysisApiException('The camera stream is not reachable.');
    } finally {
      if (client == null) streamClient.close();
    }
  }

  static void _requireRealModels(AnalysisModels models) {
    if ([models.yolo, models.cnn, models.unet].contains(ModelMode.fake)) {
      throw const AnalysisApiException(
        'The server is using demo models. Check the backend model status and retry.',
      );
    }
  }

  static String? imageSubtype(Uint8List bytes) {
    if (bytes.length >= 3 &&
        bytes[0] == 0xff &&
        bytes[1] == 0xd8 &&
        bytes[2] == 0xff) {
      return 'jpeg';
    }
    const png = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
    if (bytes.length < png.length) return null;
    for (var i = 0; i < png.length; i++) {
      if (bytes[i] != png[i]) return null;
    }
    return 'png';
  }

  Uri _endpoint(String path) {
    final base = Uri.tryParse(baseUrl);
    if (base == null ||
        !['http', 'https'].contains(base.scheme) ||
        base.host.isEmpty) {
      throw const AnalysisApiException('The FireScope backend URL is invalid.');
    }
    return base.replace(
      path: '${base.path.replaceFirst(RegExp(r'/+$'), '')}$path',
    );
  }

  Future<Map<String, dynamic>> _send(http.BaseRequest request) async {
    final requestClient = client ?? http.Client();
    try {
      final response = await requestClient
          .send(request)
          .then(http.Response.fromStream)
          .timeout(timeout);
      if (response.statusCode != 200) {
        final detail = switch (response.statusCode) {
          400 || 415 =>
            'The server could not read this image. Choose another JPEG or PNG.',
          413 => 'This image exceeds the server upload limit. Choose a smaller image.',
          422 => 'The server could not accept this upload. Check the image and try again.',
          _ => 'The backend returned HTTP ${response.statusCode}. Try again.',
        };
        throw AnalysisApiException(detail);
      }
      return _parse<Map<String, dynamic>>(
        () =>
            jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>,
      );
    } on TimeoutException {
      throw const AnalysisApiException(
        'The server took too long to respond. Please try again.',
      );
    } on http.ClientException {
      throw const AnalysisApiException(
        'Could not reach the FireScope backend. Check the server and USB port forwarding, then retry.',
      );
    } finally {
      if (client == null) requestClient.close();
    }
  }

  T _parse<T>(T Function() decode) {
    try {
      return decode();
    } on FormatException {
      throw const AnalysisApiException(
        'The server returned an invalid analysis response.',
      );
    } on TypeError {
      throw const AnalysisApiException(
        'The server returned an invalid analysis response.',
      );
    } on ArgumentError {
      throw const AnalysisApiException(
        'The server returned an invalid analysis response.',
      );
    }
  }
}
