import 'package:material_ui/material_ui.dart';
import '../models/analysis_history.dart';
import '../themes/app_theme.dart';
import '../widgets/firescope_header.dart';
import '../widgets/firescope_cards.dart';
import 'fire_detected_screen.dart';
import 'no_fire_screen.dart';

class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key, this.onAnalyzeAnother});
  final VoidCallback? onAnalyzeAnother;
  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  int filter = 0;

  @override
  Widget build(BuildContext context) => Column(children: [
    const FireScopeHeader(subtitle: 'HISTORY'),
    Expanded(child: Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 480),
      child: ValueListenableBuilder<List<SavedAnalysis>>(
        valueListenable: AnalysisHistory.entries,
        builder: (context, entries, _) {
          final visible = entries.where((x) => filter == 0 || (filter == 1 ? x.isAlert : !x.isAlert)).toList();
          return ListView(padding: const EdgeInsets.fromLTRB(18, 20, 18, 30), children: [
            const Text('History', style: TextStyle(fontSize: 28, color: FireScopeColors.text,
              fontWeight: FontWeight.w800)),
            const SizedBox(height: 3),
            const Text('Recent analyses', style: TextStyle(color: FireScopeColors.secondaryText)),
            const SizedBox(height: 15),
            SegmentedButton<int>(segments: [
              ButtonSegment(value: 0, label: Text('All (${entries.length})')),
              ButtonSegment(value: 1, label: Text('Alerts (${entries.where((x) => x.isAlert).length})')),
              ButtonSegment(value: 2, label: Text('Safe (${entries.where((x) => !x.isAlert).length})')),
            ], selected: {filter}, onSelectionChanged: (values) => setState(() => filter = values.first)),
            const SizedBox(height: 16),
            const DemoBanner(message: 'History is stored only in memory and resets when the app restarts'),
            const SizedBox(height: 15),
            if (visible.isEmpty) FireScopeCard(child: Column(children: [
              const SizedBox(height: 18),
              const Icon(Icons.history_outlined, color: FireScopeColors.primary, size: 56),
              const SizedBox(height: 12),
              const Text('No analyses yet', style: TextStyle(fontSize: 19,
                fontWeight: FontWeight.bold, color: FireScopeColors.text)),
              const SizedBox(height: 8),
              const Text('Visit Analyze, choose an image, analyze it, and save it to see it here.',
                textAlign: TextAlign.center, style: TextStyle(color: FireScopeColors.secondaryText)),
              const SizedBox(height: 18),
            ])),
            ...visible.map((entry) => Padding(padding: const EdgeInsets.only(bottom: 12), child: InkWell(
              borderRadius: BorderRadius.circular(16),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => entry.isAlert
                ? FireDetectedScreen(analysis: entry, onAnalyzeAnother: widget.onAnalyzeAnother)
                : NoFireScreen(analysis: entry, onAnalyzeAnother: widget.onAnalyzeAnother))),
              child: FireScopeCard(padding: const EdgeInsets.all(10), child: Row(children: [
                ClipRRect(borderRadius: BorderRadius.circular(11), child: SizedBox(
                  width: 85, height: 75, child: entry.image())),
                const SizedBox(width: 12),
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(entry.result.verdict.title,
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12,
                      color: entry.isAlert ? FireScopeColors.danger : FireScopeColors.safe)),
                  const SizedBox(height: 4),
                  Text(entry.fileName, maxLines: 1, overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 14, fontWeight: FontWeight.bold,
                      color: FireScopeColors.text)),
                  const SizedBox(height: 4),
                  Text(entry.date.toLocal().toString().substring(0, 16),
                    style: const TextStyle(fontSize: 11, color: FireScopeColors.secondaryText)),
                ])),
                const Icon(Icons.chevron_right, color: FireScopeColors.primary),
              ])),
            ))),
            if (entries.isNotEmpty) TextButton.icon(onPressed: () {
              AnalysisHistory.clear();
              setState(() => filter = 0);
            }, icon: const Icon(Icons.delete_outline), label: const Text('Clear history')),
          ]);
        },
      ),
    ))),
  ]);
}
