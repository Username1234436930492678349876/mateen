import 'package:flutter/material.dart';

import '../l10n.dart';
import '../models.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'recite_screen.dart';

/// Screen 5 - Reading mode, with custom passage selection (tap first word, tap last word).
class ReadingScreen extends StatefulWidget {
  final MatnDetail matn;
  final String? sectionId;
  const ReadingScreen({super.key, required this.matn, this.sectionId});

  @override
  State<ReadingScreen> createState() => _ReadingScreenState();
}

class _ReadingScreenState extends State<ReadingScreen> {
  int? a;
  int? b;

  void _tap(MWord w) {
    setState(() {
      if (a == null || b != null) {
        a = w.index;
        b = null;
      } else {
        b = w.index;
        if (b! < a!) {
          final t = a;
          a = b;
          b = t;
        }
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final p = Palette.of(context);
    final m = widget.matn;
    final byIndex = {for (final w in m.words) w.index: w};
    return Scaffold(
      appBar: AppBar(title: Text(m.title, style: const TextStyle(fontFamily: 'Amiri', fontSize: 22))),
      body: ListView(padding: const EdgeInsets.fromLTRB(18, 12, 18, 120), children: [
        Row(children: [
          Text(tr(context, 'font_size'), style: TextStyle(color: p.ink2, fontSize: 13)),
          Expanded(
            child: Slider(value: s.fontSize, min: 20, max: 44, onChanged: (v) => s.update((x) => x.fontSize = v)),
          ),
          IconButton(
            tooltip: tr(context, 'tashkeel'),
            icon: Icon(s.showTashkeel ? Icons.text_fields : Icons.format_clear),
            onPressed: () => s.update((x) => x.showTashkeel = !x.showTashkeel),
          ),
        ]),
        for (final ch in m.chapters)
          for (final sec in ch.sections)
            if (widget.sectionId == null || sec.id == widget.sectionId) ...[
              if (sec.title != null)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Text(sec.title!, textAlign: TextAlign.center,
                      style: TextStyle(color: p.gold, fontWeight: FontWeight.w600)),
                ),
              UnitsView(
                units: sec.units,
                wordBuilder: (w) {
                  final inRange = a != null && b != null && w.index > a! && w.index < b!;
                  final edge = w.index == a || w.index == b;
                  return GestureDetector(
                    onTap: () => _tap(w),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 3),
                      decoration: BoxDecoration(
                        color: edge ? p.emerald : (inRange ? (s.dark ? const Color(0xFF173329) : MColors.emeraldSoft) : null),
                        borderRadius: BorderRadius.circular(4),
                      ),
                      child: Text(wordText(context, w.display),
                          style: matnStyle(context, s.fontSize, color: edge ? p.paper : p.ink)),
                    ),
                  );
                },
              ),
            ],
      ]),
      bottomNavigationBar: SafeArea(
        child: Container(
          color: p.surface,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          child: Row(children: [
            Expanded(
              child: Text(
                a == null
                    ? tr(context, 'pick_start')
                    : b == null
                        ? '${wordText(context, byIndex[a]!.display)} … ${tr(context, 'pick_end')}'
                        : '${wordText(context, byIndex[a]!.display)} … ${wordText(context, byIndex[b]!.display)} (${b! - a! + 1})',
                style: matnStyle(context, 17).copyWith(height: 1.4),
              ),
            ),
            if (a != null) TextButton(onPressed: () => setState(() => a = b = null), child: Text(tr(context, 'clear'))),
            FilledButton(
              onPressed: a == null
                  ? null
                  : () => Navigator.of(context).push(MaterialPageRoute(
                      builder: (_) => ReciteScreen(
                            textId: m.id,
                            title: m.title,
                            startWordId: byIndex[a]!.id,
                            endWordId: byIndex[b ?? a]!.id,
                          ))),
              child: Text(tr(context, 'start_recite')),
            ),
          ]),
        ),
      ),
    );
  }
}
