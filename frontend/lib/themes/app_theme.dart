import 'package:material_ui/material_ui.dart';

class FireScopeColors {
  static const background = Color(0xFFFAF8FF);
  static const primary = Color(0xFFA23A00);
  static const primarySoft = Color(0xFFFFDBCE);
  static const text = Color(0xFF131B2E);
  static const secondaryText = Color(0xFF5A4138);
  static const lavender = Color(0xFFEAEDFF);
  static const lavenderLight = Color(0xFFF2F3FF);
  static const safe = Color(0xFF14985D);
  static const danger = Color(0xFFCF3034);
  static const dangerSoft = Color(0xFFFFF1F1);
}

ThemeData buildFireScopeTheme() => ThemeData(
  useMaterial3: true,
  colorScheme: ColorScheme.fromSeed(
    seedColor: FireScopeColors.primary,
    surface: FireScopeColors.background,
  ),
  scaffoldBackgroundColor: FireScopeColors.background,
  appBarTheme: const AppBarTheme(
    backgroundColor: FireScopeColors.background,
    foregroundColor: FireScopeColors.text,
    scrolledUnderElevation: 0,
  ),
  elevatedButtonTheme: ElevatedButtonThemeData(
    style: ElevatedButton.styleFrom(
      foregroundColor: Colors.white,
      backgroundColor: FireScopeColors.primary,
      minimumSize: const Size.fromHeight(52),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(13)),
    ),
  ),
  textTheme: const TextTheme(
    headlineMedium: TextStyle(fontSize: 27, fontWeight: FontWeight.w800, color: FireScopeColors.text),
    titleLarge: TextStyle(fontSize: 21, fontWeight: FontWeight.w700, color: FireScopeColors.text),
    titleMedium: TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: FireScopeColors.text),
    bodyMedium: TextStyle(fontSize: 14, color: FireScopeColors.secondaryText),
  ),
);
