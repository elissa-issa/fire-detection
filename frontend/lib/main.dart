import 'package:material_ui/material_ui.dart';
import 'screens/analyze_home_screen.dart';
import 'screens/history_screen.dart';
import 'screens/monitoring_screen.dart';
import 'screens/about_screen.dart';
import 'themes/app_theme.dart';
import 'widgets/bottom_navigation.dart';

void main() => runApp(const FireScopeApp());

class FireScopeApp extends StatelessWidget {
  const FireScopeApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'FireScope',
    debugShowCheckedModeBanner: false,
    theme: buildFireScopeTheme(),
    home: const FireScopeShell(),
  );
}

class FireScopeShell extends StatefulWidget {
  const FireScopeShell({super.key});
  @override
  State<FireScopeShell> createState() => _FireScopeShellState();
}

class _FireScopeShellState extends State<FireScopeShell> {
  int selected = 0;

  @override
  Widget build(BuildContext context) => Scaffold(
    body: IndexedStack(index: selected, children: [
      const AnalyzeHomeScreen(),
      MonitoringScreen(onCameraRequested: () => setState(() => selected = 1)),
      HistoryScreen(onAnalyzeAnother: () => setState(() => selected = 0)),
      const AboutScreen(),
    ]),
    bottomNavigationBar: FireScopeBottomNavigation(
      selected: selected,
      onSelected: (value) => setState(() => selected = value),
    ),
  );
}
