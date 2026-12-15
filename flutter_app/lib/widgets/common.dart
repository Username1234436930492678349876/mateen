import 'package:flutter/material.dart';

import '../l10n.dart';
import '../models.dart';
import '../state.dart';
import '../theme.dart';

/// Connection + speech-engine status line.
class StatusStrip extends StatelessWidget {
  const StatusStrip({super.key});

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final p = Palette.of(context);
    final ok = s.connectionError == null && s.info != null;
    final eng = s.engineStatus;
    Widget dot(Color c) => Container(width: 8, height: 8, decoration: BoxDecoration(color: c, shape: BoxShape.circle));
    final engText = eng == 'ready'
        ? tr(context, 'engine_ready')
        : (eng == 'error' ? tr(context, 'engine_error') : tr(context, 'engine_loading'));
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Wrap(spacing: 16, runSpacing: 4, children: [
        Row(mainAxisSize: MainAxisSize.min, children: [
          dot(ok ? p.emerald : p.madder),
          const SizedBox(width: 6),
          Text(ok ? tr(context, 'connected') : tr(context, 'not_connected'), style: TextStyle(color: p.ink2, fontSize: 13)),
        ]),
        if (ok)
          Row(mainAxisSize: MainAxisSize.min, children: [
            dot(eng == 'ready' ? p.emerald : (eng == 'error' ? p.madder : p.amber)),
            const SizedBox(width: 6),
            Text(engText, style: TextStyle(color: p.ink2, fontSize: 13)),
          ]),
      ]),
    );
  }
}

class VerificationBadge extends StatelessWidget {
  final String? status;
  const VerificationBadge(this.status, {super.key});

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    final ar = AppScope.of(context, listen: false).lang == 'ar';
    final (label, color) = switch (status) {
      'partial' => (ar ? 'موثّق جزئيًا' : 'Partially verified', p.amber),
      'digital-source' => (ar ? 'نص رقمي موثّق المصدر' : 'Sourced digital text', p.emerald),
      _ => (ar ? 'نص مستورد' : 'Imported text', p.ink2),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 1),
      decoration: BoxDecoration(border: Border.all(color: color), borderRadius: BorderRadius.circular(99)),
      child: Text(label, style: TextStyle(color: color, fontSize: 12)),
    );
  }
}

/// FutureBuilder with consistent loading / error presentation.
class Loader<T> extends StatelessWidget {
  final Future<T> future;
  final Widget Function(BuildContext, T) builder;
  const Loader({super.key, required this.future, required this.builder});

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<T>(
      future: future,
      builder: (context, snap) {
        if (snap.hasError) {
          return Padding(
            padding: const EdgeInsets.all(24),
            child: Text('${snap.error}', style: TextStyle(color: Palette.of(context).madder)),
          );
        }
        if (!snap.hasData) return const Center(child: Padding(padding: EdgeInsets.all(32), child: CircularProgressIndicator()));
        return builder(context, snap.data as T);
      },
    );
  }
}

/// Renders a passage of units with a builder for each word.
class UnitsView extends StatelessWidget {
  final List<MUnit> units;
  final Widget Function(MWord w) wordBuilder;
  final void Function(MUnit u)? onUnitTap;
  const UnitsView({super.key, required this.units, required this.wordBuilder, this.onUnitTap});

  @override
  Widget build(BuildContext context) {
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      for (final u in units)
        GestureDetector(
          behavior: HitTestBehavior.translucent,
          onLongPress: onUnitTap == null ? null : () => onUnitTap!(u),
          child: Padding(
            padding: const EdgeInsets.only(bottom: 6),
            child: u.isVerse
                ? Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    for (final h in [0, 1])
                      Expanded(
                        child: Wrap(alignment: WrapAlignment.center, children: [
                          for (final w in u.words.where((w) => (w.hemistich ?? 0) == h)) wordBuilder(w),
                        ]),
                      ),
                  ])
                : Wrap(children: [for (final w in u.words) wordBuilder(w)]),
          ),
        ),
    ]);
  }
}

String wordText(BuildContext context, String display) =>
    AppScope.of(context, listen: false).showTashkeel ? display : stripTashkeel(display);

void snack(BuildContext context, String msg) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg), duration: const Duration(seconds: 3)));
