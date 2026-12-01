import 'dart:typed_data';

class MjpegDecoder {
  static const _marker = 0xff;
  static const _start = 0xd8;
  static const _end = 0xd9;
  static const _maxBuffered = 8 * 1024 * 1024;

  final BytesBuilder _buffer = BytesBuilder(copy: false);

  List<Uint8List> add(List<int> chunk) {
    _buffer.add(chunk);
    var bytes = _buffer.takeBytes();
    final frames = <Uint8List>[];
    var searchFrom = 0;
    while (true) {
      final start = _find(bytes, _start, searchFrom);
      if (start < 0) {
        bytes = bytes.isNotEmpty && bytes.last == _marker
            ? Uint8List.sublistView(bytes, bytes.length - 1)
            : Uint8List(0);
        break;
      }
      final end = _find(bytes, _end, start + 2);
      if (end < 0) {
        bytes = Uint8List.sublistView(bytes, start);
        break;
      }
      frames.add(Uint8List.fromList(Uint8List.sublistView(bytes, start, end + 2)));
      searchFrom = end + 2;
    }
    if (bytes.length <= _maxBuffered) _buffer.add(bytes);
    return frames;
  }

  static int _find(Uint8List bytes, int code, int from) {
    for (var i = from; i < bytes.length - 1; i++) {
      if (bytes[i] == _marker && bytes[i + 1] == code) return i;
    }
    return -1;
  }

  static Stream<Uint8List> frames(Stream<List<int>> bytes) async* {
    final decoder = MjpegDecoder();
    await for (final chunk in bytes) {
      for (final frame in decoder.add(chunk)) {
        yield frame;
      }
    }
  }
}
