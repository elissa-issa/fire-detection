import 'package:material_ui/material_ui.dart';
import '../themes/app_theme.dart';

class FireScopeHeader extends StatelessWidget {
  const FireScopeHeader({super.key, this.subtitle = 'ANALYZE'});
  final String subtitle;

  @override
  Widget build(BuildContext context) => Container(
    color: Colors.white,
    padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 15),
    child: Row(children: [
      const Icon(Icons.local_fire_department, size: 29, color: FireScopeColors.primary),
      const SizedBox(width: 8),
      Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('FireScope', style: TextStyle(fontWeight: FontWeight.w800, color: FireScopeColors.text, fontSize: 22)),
        Text(subtitle, style: const TextStyle(fontSize: 10, letterSpacing: 1.2, color: FireScopeColors.secondaryText)),
      ]),
      const Spacer(),
      const Icon(Icons.circle, size: 8, color: FireScopeColors.primary),
      const SizedBox(width: 5),
      const Text('Ready', style: TextStyle(fontSize: 12, color: FireScopeColors.secondaryText)),
      const SizedBox(width: 12),
      const CircleAvatar(radius: 17, backgroundColor: FireScopeColors.primary,
        child: Icon(Icons.person_outline, color: Colors.white, size: 19)),
    ]),
  );
}

class IncidentHeader extends StatelessWidget implements PreferredSizeWidget {
  const IncidentHeader({super.key});
  @override
  Size get preferredSize => const Size.fromHeight(64);

  @override
  Widget build(BuildContext context) => AppBar(
    leading: IconButton(icon: const Icon(Icons.arrow_back), onPressed: () => Navigator.of(context).maybePop()),
    titleSpacing: 0,
    title: const Row(children: [
      Icon(Icons.local_fire_department, color: FireScopeColors.primary, size: 23),
      SizedBox(width: 8),
      Flexible(child: Text('Incident Details', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 18))),
    ]),
    actions: const [Padding(padding: EdgeInsets.only(right: 16), child: CircleAvatar(
      radius: 16, backgroundColor: FireScopeColors.primary,
      child: Icon(Icons.person_outline, color: Colors.white, size: 19),
    ))],
  );
}
