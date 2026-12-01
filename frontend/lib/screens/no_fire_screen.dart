import 'package:material_ui/material_ui.dart';

import '../models/analysis_history.dart';
import '../themes/app_theme.dart';
import '../widgets/firescope_cards.dart';
import '../widgets/firescope_header.dart';

class NoFireScreen extends StatefulWidget {
  const NoFireScreen({
    super.key,
    required this.analysis,
    this.onAnalyzeAnother,
  });
  final SavedAnalysis analysis;
  final VoidCallback? onAnalyzeAnother;

  @override
  State<NoFireScreen> createState() => _NoFireScreenState();
}

class _NoFireScreenState extends State<NoFireScreen> {
  bool mask = false;
  bool get saved => AnalysisHistory.contains(widget.analysis);

  void _save() {
    if (saved) return;
    setState(() => AnalysisHistory.save(widget.analysis));
    ScaffoldMessenger.of(
      context,
    ).showSnackBar(const SnackBar(content: Text('Analysis saved to History.')));
  }

  @override
  Widget build(BuildContext context) => Scaffold(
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
                  const Row(
                    children: [
                      Icon(Icons.circle, color: FireScopeColors.safe, size: 9),
                      SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'MODEL INFERENCE',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.bold,
                            letterSpacing: .7,
                            color: FireScopeColors.secondaryText,
                          ),
                        ),
                      ),
                      Icon(Icons.share_outlined, color: FireScopeColors.text),
                    ],
                  ),
                  const SizedBox(height: 13),
                  SegmentedButton<bool>(
                    segments: const [
                      ButtonSegment(
                        value: false,
                        label: Text('Original'),
                        icon: Icon(Icons.image_outlined),
                      ),
                      ButtonSegment(
                        value: true,
                        label: Text('Detection Image'),
                        icon: Icon(Icons.layers_outlined),
                      ),
                    ],
                    selected: {mask},
                    onSelectionChanged: (values) =>
                        setState(() => mask = values.first),
                  ),
                  const SizedBox(height: 14),
                  ClipRRect(
                    borderRadius: BorderRadius.circular(18),
                    child: AspectRatio(
                      aspectRatio: 1.3,
                      child: Stack(
                        fit: StackFit.expand,
                        children: [
                          Container(
                            color: FireScopeColors.text,
                            child: widget.analysis.image(
                              fit: BoxFit.contain,
                              bytes: mask
                                  ? widget.analysis.result.annotatedImage
                                  : null,
                            ),
                          ),
                          Positioned(
                            top: 10,
                            left: 10,
                            child: Container(
                              padding: const EdgeInsets.all(8),
                              decoration: BoxDecoration(
                                color: const Color(0xDB131B2E),
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: Text(
                                mask ? 'No detections' : 'Original image',
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 11,
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 14),
                  FireScopeCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'DETECTION RESULT',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.bold,
                            letterSpacing: .5,
                            color: FireScopeColors.secondaryText,
                          ),
                        ),
                        const SizedBox(height: 8),
                        const Row(
                          children: [
                            Expanded(
                              child: Text(
                                'No Fire Detected',
                                style: TextStyle(
                                  fontSize: 23,
                                  fontWeight: FontWeight.bold,
                                  color: FireScopeColors.text,
                                ),
                              ),
                            ),
                            Icon(
                              Icons.verified_outlined,
                              color: FireScopeColors.safe,
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                        Row(
                          children: [
                            const Expanded(
                              child: DetailTile(
                                icon: Icons.local_fire_department_outlined,
                                label: 'Fire',
                                value: 'Not detected',
                                accent: FireScopeColors.safe,
                              ),
                            ),
                            const SizedBox(width: 8),
                            const Expanded(
                              child: DetailTile(
                                icon: Icons.cloud_outlined,
                                label: 'Smoke',
                                value: 'Not detected',
                                accent: FireScopeColors.safe,
                              ),
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: DetailTile(
                                icon: Icons.timer_outlined,
                                label: 'Latency',
                                value:
                                    '${widget.analysis.result.timings.totalMs.toStringAsFixed(0)} ms',
                                accent: FireScopeColors.safe,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 13),
                  DemoBanner(message: widget.analysis.result.message),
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
                      icon: Icon(
                        saved ? Icons.check_circle : Icons.bookmark_add_outlined,
                      ),
                      label: Text(
                        saved ? 'Saved to Incident Log' : 'Save to Incident Log',
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                ],
              ),
            ),
          ),
        ),
      ],
    ),
  );
}
