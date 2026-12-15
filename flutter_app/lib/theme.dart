import 'package:flutter/material.dart';

/// Mateen palette: deep emerald, warm ivory, subtle gold.
class MColors {
  static const emerald = Color(0xFF0E4D3C);
  static const emeraldDeep = Color(0xFF0A3329);
  static const emeraldSoft = Color(0xFFDCEBE3);
  static const ivory = Color(0xFFFAF6EC);
  static const parchment = Color(0xFFF2EBDA);
  static const gold = Color(0xFFB08A3E);
  static const goldSoft = Color(0xFFEFE2C2);
  static const ink = Color(0xFF1F2723);
  static const ink2 = Color(0xFF5A6460);
  static const line = Color(0xFFE2D8C0);
  static const madder = Color(0xFFA3362E);
  static const madderSoft = Color(0xFFF6DEDA);
  static const amber = Color(0xFFB98318);
  static const amberSoft = Color(0xFFF7EBCB);

  // dark variants
  static const dPaper = Color(0xFF0F1A17);
  static const dSurface = Color(0xFF15241F);
  static const dInk = Color(0xFFECE5D2);
  static const dLine = Color(0xFF2A3A34);
  static const dEmerald = Color(0xFF46A886);
  static const dGold = Color(0xFFD2AF62);
}

/// Colours that depend on brightness, used by word rendering.
class Palette {
  final bool dark;
  const Palette(this.dark);
  Color get paper => dark ? MColors.dPaper : MColors.ivory;
  Color get surface => dark ? MColors.dSurface : MColors.parchment;
  Color get ink => dark ? MColors.dInk : MColors.ink;
  Color get ink2 => dark ? const Color(0xFFA9B0A8) : MColors.ink2;
  Color get line => dark ? MColors.dLine : MColors.line;
  Color get emerald => dark ? MColors.dEmerald : MColors.emerald;
  Color get gold => dark ? MColors.dGold : MColors.gold;
  Color get madder => dark ? const Color(0xFFE0766C) : MColors.madder;
  Color get madderSoft => dark ? const Color(0xFF3B1F1C) : MColors.madderSoft;
  Color get amber => dark ? const Color(0xFFE2B44E) : MColors.amber;
  Color get amberSoft => dark ? const Color(0xFF3A2F16) : MColors.amberSoft;
  static Palette of(BuildContext c) => Palette(Theme.of(c).brightness == Brightness.dark);
}

ThemeData buildTheme(Brightness b) {
  final dark = b == Brightness.dark;
  final p = Palette(dark);
  final scheme = ColorScheme(
    brightness: b,
    primary: p.emerald,
    onPrimary: dark ? const Color(0xFF07120E) : MColors.ivory,
    secondary: p.gold,
    onSecondary: dark ? const Color(0xFF07120E) : Colors.white,
    error: p.madder,
    onError: Colors.white,
    surface: p.paper,
    onSurface: p.ink,
  );
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: p.paper,
    fontFamily: 'NotoSansArabic',
    dividerColor: p.line,
    appBarTheme: AppBarTheme(
      backgroundColor: dark ? const Color(0xFF0B1A16) : MColors.emeraldDeep,
      foregroundColor: const Color(0xFFF3EBD6),
      elevation: 0,
      centerTitle: false,
    ),
    cardTheme: CardThemeData(color: p.surface, elevation: 0, margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12), side: BorderSide(color: p.line))),
    listTileTheme: ListTileThemeData(iconColor: p.gold),
    progressIndicatorTheme: ProgressIndicatorThemeData(color: p.gold, linearTrackColor: p.line),
    switchTheme: SwitchThemeData(
      thumbColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? p.emerald : null),
    ),
    inputDecorationTheme: InputDecorationTheme(
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: BorderSide(color: p.line)),
      enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(8), borderSide: BorderSide(color: p.line)),
    ),
  );
}

TextStyle matnStyle(BuildContext c, double size, {Color? color}) => TextStyle(
      fontFamily: 'Amiri',
      fontSize: size,
      height: 2.1,
      color: color ?? Palette.of(c).ink,
    );

final RegExp tashkeelRe = RegExp('[ؐ-ًؚ-ٰٟۖ-ۭـ]');
String stripTashkeel(String s) => s.replaceAll(tashkeelRe, '');
