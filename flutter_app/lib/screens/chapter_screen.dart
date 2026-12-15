import 'package:flutter/material.dart';

import '../l10n.dart';
import '../models.dart';
import '../theme.dart';
import 'memorize_screen.dart';
import 'reading_screen.dart';
import 'recite_screen.dart';

/// Screen 4 - Chapter / section selection.
class ChapterScreen extends StatelessWidget {
  final MatnDetail matn;
  const ChapterScreen({super.key, required this.matn});

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    void go(Widget w) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => w));
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'chapters'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        for (final ch in matn.chapters) ...[
          if (ch.title != null)
            Padding(
              padding: const EdgeInsets.only(top: 12, bottom: 4),
              child: Text(ch.title!, style: matnStyle(context, 24, color: p.emerald).copyWith(height: 1.5)),
            ),
          for (final sec in ch.sections)
            Container(
              decoration: BoxDecoration(border: Border(bottom: BorderSide(color: p.line))),
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(sec.title ?? sec.id, style: const TextStyle(fontWeight: FontWeight.w600)),
                Text(
                  sec.units.isEmpty ? '' : sec.units.first.words.take(8).map((w) => w.display).join(' '),
                  style: matnStyle(context, 17, color: p.ink2).copyWith(height: 1.6),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
                Wrap(spacing: 4, children: [
                  TextButton(onPressed: () => go(ReadingScreen(matn: matn, sectionId: sec.id)), child: Text(tr(context, 'read'))),
                  TextButton(onPressed: () => go(MemorizeScreen(matn: matn, units: sec.units)), child: Text(tr(context, 'memorize'))),
                  TextButton(
                    onPressed: () {
                      final ws = [for (final u in sec.units) ...u.words];
                      go(ReciteScreen(textId: matn.id, title: matn.title, startWordId: ws.first.id, endWordId: ws.last.id));
                    },
                    child: Text(tr(context, 'recite')),
                  ),
                ]),
              ]),
            ),
        ],
      ]),
    );
  }
}
