import 'package:material_ui/material_ui.dart';
import '../themes/app_theme.dart';
import '../widgets/firescope_cards.dart';
import '../widgets/firescope_header.dart';

class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context) => Column(children: [
    const FireScopeHeader(subtitle: 'ABOUT'),
    Expanded(child: Center(child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 480),
      child: ListView(padding: const EdgeInsets.fromLTRB(18, 24, 18, 30), children: [
        const Center(child: CircleAvatar(radius: 37, backgroundColor: FireScopeColors.primarySoft,
          child: Icon(Icons.local_fire_department, size: 46, color: FireScopeColors.primary))),
        const SizedBox(height: 12),
        const Center(child: Text('FireScope', style: TextStyle(fontSize: 29,
          fontWeight: FontWeight.w800, color: FireScopeColors.text))),
        const SizedBox(height: 8),
        const Center(child: Text('AI-powered fire and smoke monitoring',
          textAlign: TextAlign.center, style: TextStyle(color: FireScopeColors.secondaryText))),
        const SizedBox(height: 23),
        const Text('How it works', style: TextStyle(fontSize: 19,
          fontWeight: FontWeight.w800, color: FireScopeColors.text)),
        const SizedBox(height: 12),
        _stage(1, Icons.center_focus_strong, 'Detection',
          'A YOLO26m object detector looks for possible fire and smoke regions in an image.'),
        const SizedBox(height: 10),
        _stage(2, Icons.category_outlined, 'Classification',
          'A classifier will distinguish between neither, smoke, fire, and fire with smoke.'),
        const SizedBox(height: 10),
        _stage(3, Icons.layers_outlined, 'Segmentation',
          'A segmentation model will estimate affected fire regions and support area estimates.'),
        const SizedBox(height: 26),
        const Text('System Overview', style: TextStyle(fontSize: 19,
          fontWeight: FontWeight.w800, color: FireScopeColors.text)),
        const SizedBox(height: 11),
        const FireScopeCard(color: FireScopeColors.lavenderLight,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Application Architecture', style: TextStyle(fontSize: 15,
              fontWeight: FontWeight.bold, color: FireScopeColors.text)),
            SizedBox(height: 9),
            Text('Flutter frontend  →  FastAPI backend  →  AI models',
              style: TextStyle(color: FireScopeColors.secondaryText, height: 1.6)),
            SizedBox(height: 10),
            Text('Frontend implementation in progress. Backend model integration and live performance measurements are separate tasks.',
              style: TextStyle(fontSize: 12, color: FireScopeColors.secondaryText, height: 1.5)),
          ])),
        const SizedBox(height: 24),
        const Text('Project & Team', style: TextStyle(fontSize: 19,
          fontWeight: FontWeight.w800, color: FireScopeColors.text)),
        const SizedBox(height: 11),
        const FireScopeCard(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('Computer Vision · University Project', style: TextStyle(
            fontWeight: FontWeight.bold, fontSize: 15, color: FireScopeColors.text)),
          SizedBox(height: 9),
          Text('Developed by a team of three students. Detection, classification, segmentation, and mobile UI are built as separate components.',
            style: TextStyle(color: FireScopeColors.secondaryText, height: 1.5)),
          SizedBox(height: 12),
          Text('Team names and model benchmarks can be added when confirmed.',
            style: TextStyle(color: FireScopeColors.primary, fontSize: 12)),
        ])),
        const SizedBox(height: 22),
        const Center(child: Text('Academic prototype · Not an emergency alert service',
          style: TextStyle(fontSize: 11, color: FireScopeColors.secondaryText))),
      ]),
    ))),
  ]);

  Widget _stage(int number, IconData icon, String heading, String description) => FireScopeCard(
    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Container(width: 45, height: 45, decoration: BoxDecoration(
        color: FireScopeColors.primarySoft, borderRadius: BorderRadius.circular(13)),
        child: Icon(icon, color: FireScopeColors.primary)),
      const SizedBox(width: 14),
      Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('$number. $heading', style: const TextStyle(fontSize: 16,
          color: FireScopeColors.text, fontWeight: FontWeight.bold)),
        const SizedBox(height: 7),
        Text(description, style: const TextStyle(fontSize: 12,
          height: 1.6, color: FireScopeColors.secondaryText)),
      ])),
    ]),
  );
}
