import 'package:material_ui/material_ui.dart';
import '../themes/app_theme.dart';

class FireScopeBottomNavigation extends StatelessWidget {
  const FireScopeBottomNavigation({super.key, required this.selected, required this.onSelected});
  final int selected;
  final ValueChanged<int> onSelected;

  @override
  Widget build(BuildContext context) => Container(
    decoration: const BoxDecoration(color: Colors.white, border: Border(top: BorderSide(color: Color(0xFFECE8EF)))),
    child: SafeArea(top: false, child: Padding(
      padding: const EdgeInsets.symmetric(vertical: 10),
      child: Row(children: [
        _item(Icons.local_fire_department_outlined, 'Analyze', 0),
        _item(Icons.videocam_outlined, 'Monitor', 1),
        _item(Icons.history, 'History', 2),
        _item(Icons.info_outline, 'About', 3),
      ]),
    )),
  );

  Widget _item(IconData icon, String label, int index) => Expanded(child: InkWell(
    onTap: () => onSelected(index),
    child: Column(mainAxisSize: MainAxisSize.min, children: [
      Icon(icon, size: 23, color: selected == index ? FireScopeColors.primary : FireScopeColors.secondaryText),
      const SizedBox(height: 4),
      Text(label, style: TextStyle(fontSize: 12, fontWeight: selected == index ? FontWeight.bold : FontWeight.normal,
        color: selected == index ? FireScopeColors.primary : FireScopeColors.secondaryText)),
    ]),
  ));
}
