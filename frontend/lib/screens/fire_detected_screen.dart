import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../models/analysis_history.dart';
import '../models/analysis_result.dart';
import '../themes/app_theme.dart';
import '../widgets/firescope_cards.dart';
import '../widgets/firescope_header.dart';

class FireDetectedScreen extends StatefulWidget {
  const FireDetectedScreen({
    super.key,
    required this.analysis,
    this.onAnalyzeAnother,
  });
  final SavedAnalysis analysis;
  final VoidCallback? onAnalyzeAnother;

  @override
  State<FireDetectedScreen> createState() => _FireDetectedScreenState();
}

class _FireDetectedScreenState extends State<FireDetectedScreen> {
  int imageView = 1;
  bool get saved => AnalysisHistory.contains(widget.analysis);

  void _save() {
    if (saved) return;
    setState(() => AnalysisHistory.save(widget.analysis));
    ScaffoldMessenger.of(
      context,
    ).showSnackBar(const SnackBar(content: Text('Analysis saved to History.')));
  }

  String _percent(double confidence) =>
      '${(confidence * 100).toStringAsFixed(1)}%';

  @override
  Widget build(BuildContext context) {
    final analysis = widget.analysis;
    final result = analysis.result;
    final segmentation = result.segmentation;
    final classification = result.classification;
    final uncertain = result.verdict == AnalysisVerdict.possibleFalseAlarm;
    final accent = uncertain ? FireScopeColors.primary : FireScopeColors.danger;
    final area = segmentation?.areaM2;
    final severity = segmentation?.severity;
    final topConfidence = result.detections.isEmpty
        ? null
        : result.detections.map((box) => box.confidence).reduce(math.max);
    return Scaffold(
      body: Column(
        children: [
          FireScopeHeader(
            onBack: () => Navigator.of(context).maybePop(),
          ),
          Expanded(
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 480),
                child: ListView(
                  padding: const EdgeInsets.all(18),
                  children: [
                    Row(
                      children: [
                        Icon(Icons.circle, color: accent, size: 9),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            uncertain ? 'UNCERTAIN RESULT' : 'DETECTION RESULT',
                            style: TextStyle(
                              color: accent,
                              fontSize: 12,
                              fontWeight: FontWeight.bold,
                              letterSpacing: .7,
                            ),
                          ),
                        ),
                        const Icon(Icons.share_outlined, color: FireScopeColors.text),
                      ],
                    ),
                    const SizedBox(height: 13),
                    SegmentedButton<int>(
                      segments: [
                        const ButtonSegment(value: 0, label: Text('Original')),
                        const ButtonSegment(value: 1, label: Text('Detections')),
                        if (segmentation != null)
                          const ButtonSegment(value: 2, label: Text('Fire Mask')),
                      ],
                      selected: {imageView},
                      onSelectionChanged: (values) =>
                          setState(() => imageView = values.first),
                    ),
                    const SizedBox(height: 14),
                    ClipRRect(
                      borderRadius: BorderRadius.circular(18),
                      child: AspectRatio(
                        aspectRatio: 1.3,
                        child: ColoredBox(
                          color: FireScopeColors.text,
                          child: analysis.image(
                            fit: BoxFit.contain,
                            bytes: switch (imageView) {
                              1 => result.annotatedImage,
                              2 => segmentation?.overlay,
                              _ => null,
                            },
                          ),
                        ),
                      ),
                    ),
                    if (segmentation != null && severity != null) ...[
                      const SizedBox(height: 10),
                      _SeverityLabel(
                        severity: severity,
                        areaPercent: segmentation.areaPercent,
                        areaM2: segmentation.areaM2,
                      ),
                    ],
                    const SizedBox(height: 15),
                    FireScopeCard(
                      child: Row(
                        children: [
                          Icon(Icons.warning_amber_rounded, color: accent, size: 29),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              result.verdict.title,
                              style: TextStyle(
                                fontSize: 21,
                                color: accent,
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 13),
                    FireScopeCard(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Highest Detection Confidence',
                            style: TextStyle(color: FireScopeColors.secondaryText),
                          ),
                          const SizedBox(height: 7),
                          if (topConfidence != null) ...[
                            Text(
                              _percent(topConfidence),
                              style: TextStyle(
                                fontSize: 24,
                                color: accent,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                            const SizedBox(height: 9),
                            LinearProgressIndicator(
                              value: topConfidence.clamp(0.0, 1.0),
                              minHeight: 7,
                              color: accent,
                            ),
                            const SizedBox(height: 8),
                          ],
                          for (final detection in result.detections)
                            Text(
                              '${detection.label}  ${_percent(detection.confidence)}',
                              style: TextStyle(
                                fontSize: 16,
                                color: accent,
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                          const SizedBox(height: 14),
                          Row(
                            children: [
                              Expanded(
                                child: DetailTile(
                                  icon: Icons.cloud_outlined,
                                  label: 'CNN Classification',
                                  value: classification == null
                                      ? 'Not run'
                                      : '${classification.label.replaceAll('_', ' + ')} · ${_percent(classification.confidence)}',
                                ),
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: DetailTile(
                                  icon: Icons.crop_square,
                                  label: 'Fire Coverage',
                                  value: segmentation == null
                                      ? 'Not measured'
                                      : '${segmentation.areaPercent.toStringAsFixed(2)}%',
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          Row(
                            children: [
                              Expanded(
                                child: DetailTile(
                                  icon: Icons.timer_outlined,
                                  label: 'Latency',
                                  value:
                                      '${result.timings.totalMs.toStringAsFixed(0)} ms',
                                ),
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: DetailTile(
                                  icon: area != null && area.isFinite && area >= 0
                                      ? Icons.square_foot
                                      : Icons.memory,
                                  label: area != null && area.isFinite && area >= 0
                                      ? 'Estimated Fire Area'
                                      : 'Model',
                                  value: area != null && area.isFinite && area >= 0
                                      ? '${area.toStringAsFixed(2)} m²'
                                      : 'YOLO26m',
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 13),
                    DemoBanner(message: result.message),
                    const SizedBox(height: 21),
                    ElevatedButton.icon(
                      onPressed: () {
                        widget.onAnalyzeAnother?.call();
                        Navigator.of(context).popUntil((route) => route.isFirst);
                      },
                      icon: const Icon(Icons.center_focus_strong),
                      label: const Text('Analyze Another'),
                    ),
                    const SizedBox(height: 10),
                    SizedBox(
                      height: 48,
                      child: OutlinedButton.icon(
                        onPressed: saved ? null : _save,
                        icon: Icon(saved ? Icons.check : Icons.bookmark_add_outlined),
                        label: Text(saved ? 'Saved in History' : 'Save to History'),
                      ),
                    ),
                    const SizedBox(height: 18),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _SeverityLabel extends StatelessWidget {
  const _SeverityLabel({
    required this.severity,
    required this.areaPercent,
    this.areaM2,
  });
  final FireSeverity severity;
  final double areaPercent;
  final double? areaM2;

  @override
  Widget build(BuildContext context) {
    final area = areaM2;
    final (background, foreground) = switch (severity) {
      FireSeverity.none => (Colors.grey.shade700, Colors.white),
      FireSeverity.low => (Colors.yellow.shade600, FireScopeColors.text),
      FireSeverity.medium => (Colors.orange, FireScopeColors.text),
      FireSeverity.high => (FireScopeColors.danger, Colors.white),
    };
    final percent = areaPercent > 0 && areaPercent < .1
        ? '<0.1'
        : areaPercent.toStringAsFixed(1);
    final squareMetres = area != null && area.isFinite && area >= 0
        ? ' (${area.toStringAsFixed(1)} m²)'
        : '';
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Text(
        'Severity: ${severity.name.toUpperCase()} — '
        'fire covers $percent% of the image$squareMetres',
        style: TextStyle(color: foreground, fontWeight: FontWeight.bold),
      ),
    );
  }
}
