import 'package:material_ui/material_ui.dart';
import '../themes/app_theme.dart';

class FireScopeCard extends StatelessWidget {
  const FireScopeCard({super.key, required this.child, this.padding = const EdgeInsets.all(18), this.color = Colors.white, this.borderColor});
  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color color;
  final Color? borderColor;

  @override
  Widget build(BuildContext context) => Container(
    width: double.infinity,
    padding: padding,
    decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(20),
      border: borderColor == null ? null : Border.all(color: borderColor!, width: 1.5),
      boxShadow: const [BoxShadow(color: Color(0x0B000000), blurRadius: 16, offset: Offset(0, 5))]),
    child: child,
  );
}

class DetailTile extends StatelessWidget {
  const DetailTile({super.key, required this.icon, required this.label, required this.value, this.accent = FireScopeColors.primary, this.singleLine = false});
  final IconData icon;
  final String label;
  final String value;
  final Color accent;
  final bool singleLine;

  static const _labelStyle = TextStyle(fontSize: 11, color: FireScopeColors.secondaryText);
  static const _valueStyle = TextStyle(fontSize: 14, color: FireScopeColors.text, fontWeight: FontWeight.bold);

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(11),
    decoration: BoxDecoration(color: FireScopeColors.lavenderLight, borderRadius: BorderRadius.circular(14)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
      Icon(icon, color: accent, size: 19),
      const SizedBox(height: 6),
      singleLine
          ? Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: _labelStyle)
          : Text(label, style: _labelStyle),
      const SizedBox(height: 4),
      singleLine
          ? FittedBox(fit: BoxFit.scaleDown, alignment: Alignment.centerLeft,
              child: Text(value, maxLines: 1, style: _valueStyle))
          : Text(value, style: _valueStyle),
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
