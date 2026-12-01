import 'package:material_ui/material_ui.dart';

import '../themes/app_theme.dart';

class FireScopeHeader extends StatelessWidget {
  const FireScopeHeader({super.key, this.onBack});

  final VoidCallback? onBack;

  static const _dark = Color(0xFF192033);

  @override
  Widget build(BuildContext context) {
    const verticalPadding = 18.0;
    return SafeArea(
      bottom: false,
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 450),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 20),
            decoration: const BoxDecoration(
              color: Colors.white,
              border: Border(bottom: BorderSide(color: Color(0xFFEEEEEE))),
            ),
            child: Row(
              children: [
                if (onBack != null)
                  IconButton(
                    tooltip: MaterialLocalizations.of(context)
                        .backButtonTooltip,
                    icon: const Icon(Icons.arrow_back, color: _dark),
                    onPressed: onBack,
                  ),
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: verticalPadding),
                  child: Icon(
                    Icons.local_fire_department,
                    color: FireScopeColors.primary,
                    size: 30,
                  ),
                ),
                const SizedBox(width: 10),
                const Expanded(
                  child: Padding(
                    padding: EdgeInsets.symmetric(vertical: verticalPadding),
                    child: Text(
                      'FireScope',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: 23,
                        fontWeight: FontWeight.bold,
                        color: _dark,
                      ),
                    ),
                  ),
                ),
                const Icon(Icons.notifications_none, color: _dark),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
