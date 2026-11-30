import 'dart:typed_data';

import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:material_ui/material_ui.dart';

import 'analysis_result.dart';

class SavedAnalysis {
  SavedAnalysis({
    required this.result,
    required this.fileName,
    required this.imageBytes,
  }) : date = DateTime.now();

  final AnalysisResult result;
  final String fileName;
  final Uint8List imageBytes;
  final DateTime date;

  bool get isAlert => result.verdict != AnalysisVerdict.noFire;

  Widget image({Uint8List? bytes, BoxFit fit = BoxFit.cover}) => Image.memory(
    bytes ?? imageBytes,
    fit: fit,
    errorBuilder: (_, _, _) => const Center(
      child: Icon(Icons.broken_image_outlined, color: Colors.grey),
    ),
  );
}

class AnalysisHistory {
  static final _entries = ValueNotifier<List<SavedAnalysis>>([]);
  static ValueListenable<List<SavedAnalysis>> get entries => _entries;

  static bool contains(SavedAnalysis entry) => _entries.value.contains(entry);

  static void save(SavedAnalysis entry) {
    if (contains(entry)) return;
    _entries.value = List.unmodifiable([entry, ..._entries.value]);
  }

  static void clear() => _entries.value = const [];
}
