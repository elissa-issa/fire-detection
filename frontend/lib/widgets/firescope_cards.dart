import 'package:material_ui/material_ui.dart';
import '../themes/app_theme.dart';

class FireScopeCard extends StatelessWidget {
  const FireScopeCard({super.key, required this.child, this.padding = const EdgeInsets.all(18), this.color = Colors.white});
  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color color;

  @override
  Widget build(BuildContext context) => Container(
    width: double.infinity,
    padding: padding,
    decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(20),
      boxShadow: const [BoxShadow(color: Color(0x0B000000), blurRadius: 16, offset: Offset(0, 5))]),
    child: child,
  );
}

class DetailTile extends StatelessWidget {
  const DetailTile({super.key, required this.icon, required this.label, required this.value, this.accent = FireScopeColors.primary});
  final IconData icon;
  final String label;
  final String value;
  final Color accent;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(11),
    decoration: BoxDecoration(color: FireScopeColors.lavenderLight, borderRadius: BorderRadius.circular(14)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Icon(icon, color: accent, size: 19),
      const SizedBox(height: 6),
      Text(label, style: const TextStyle(fontSize: 11, color: FireScopeColors.secondaryText)),
      const SizedBox(height: 4),
      Text(value, style: const TextStyle(fontSize: 14, color: FireScopeColors.text, fontWeight: FontWeight.bold)),
    ]),
  );
}

class DemoBanner extends StatelessWidget {
  const DemoBanner({super.key, this.message = 'UI DEMO · Results are illustrative, not model predictions'});
  final String message;
  @override
  Widget build(BuildContext context) => Container(
    width: double.infinity,
    padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 10),
    decoration: BoxDecoration(color: FireScopeColors.lavender, borderRadius: BorderRadius.circular(12)),
    child: Row(children: [
      const Icon(Icons.info_outline, size: 18, color: FireScopeColors.primary),
      const SizedBox(width: 8),
      Expanded(child: Text(message, style: const TextStyle(fontSize: 11, color: FireScopeColors.text))),
    ]),
  );
}
