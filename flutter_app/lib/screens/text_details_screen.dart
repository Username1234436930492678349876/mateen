import 'package:flutter/material.dart';

import '../l10n.dart';
import '../models.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'chapter_screen.dart';
import 'memorize_screen.dart';
import 'reading_screen.dart';

/// Screen 3 - Text details: metadata, verification, sources, entry points.
class TextDetailsScreen extends StatefulWidget {
  final String id;
  const TextDetailsScreen({super.key, required this.id});

  @override
  State<TextDetailsScreen> createState() => _TextDetailsScreenState();
}

class _TextDetailsScreenState extends State<TextDetailsScreen> {
  late Future<MatnDetail> _f;

  @override
  void initState() {
    super.initState();
    _f = AppScope.of(context, listen: false).api.matn(widget.id);
  }

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'library'))),
      body: Loader<MatnDetail>(
        future: _f,
        builder: (context, m) {
          final v = m.verification;
          void go(Widget w) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => w));
          return ListView(padding: const EdgeInsets.all(20), children: [
            Text(m.title, style: matnStyle(context, 30).copyWith(height: 1.4, fontWeight: FontWeight.w700)),
            Text([m.meta['author_ar'], m.meta['subject_ar']].whereType<String>().join(' — '),
                style: TextStyle(color: p.ink2)),
            const SizedBox(height: 8),
            Row(children: [VerificationBadge(v['status'] as String?), const SizedBox(width: 8),
              Text('${m.words.length} ${tr(context, 'words')}', style: TextStyle(color: p.ink2, fontSize: 13))]),
            if (v['status'] == 'partial')
              Container(
                margin: const EdgeInsets.only(top: 14),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(color: p.amberSoft, borderRadius: BorderRadius.circular(8)),
                child: Text('${tr(context, 'partial_note')}\n\n${v['missing'] ?? ''}', style: const TextStyle(fontSize: 13)),
              ),
            const SizedBox(height: 18),
            Wrap(spacing: 10, runSpacing: 10, children: [
              FilledButton.icon(icon: const Icon(Icons.chrome_reader_mode_outlined), label: Text(tr(context, 'read')),
                  onPressed: () => go(ReadingScreen(matn: m))),
              OutlinedButton.icon(icon: const Icon(Icons.visibility_off_outlined), label: Text(tr(context, 'memorize')),
                  onPressed: () => go(MemorizeScreen(matn: m, units: [for (final c in m.chapters) for (final s in c.sections) ...s.units]))),
              OutlinedButton.icon(icon: const Icon(Icons.list_alt_outlined), label: Text(tr(context, 'chapters')),
                  onPressed: () => go(ChapterScreen(matn: m))),
            ]),
            const SizedBox(height: 22),
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: Text(tr(context, 'sources')),
              children: [
                for (final src in m.sources)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    title: Text('${src['kind'] ?? ''}'),
                    subtitle: Text([src['edition'], src['url'], src['uri']].whereType<String>().join('\n')),
                  ),
                if (m.meta['rights'] != null)
                  ListTile(contentPadding: EdgeInsets.zero, dense: true, title: Text('${(m.meta['rights'] as Map)['text'] ?? ''}')),
                for (final vr in (m.meta['variants'] as List? ?? const []))
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    dense: true,
                    title: Text((vr['readings'] as List).map((r) => '«${r['text']}» (${r['source']})').join('  /  ')),
                    subtitle: vr['note'] == null ? null : Text('${vr['note']}'),
                  ),
              ],
            ),
          ]);
        },
      ),
    );
  }
}
