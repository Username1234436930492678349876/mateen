import 'package:flutter/material.dart';

import '../l10n.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'recite_screen.dart';

/// Revision mode (المراجعة): passages and units that the spaced-repetition schedule says are due.
class RevisionScreen extends StatefulWidget {
  const RevisionScreen({super.key});
  @override
  State<RevisionScreen> createState() => _RevisionScreenState();
}

class _RevisionScreenState extends State<RevisionScreen> {
  late Future<List<dynamic>> _f;

  @override
  void initState() {
    super.initState();
    _f = AppScope.of(context, listen: false).api.revision();
  }

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'revision'))),
      body: Loader<List<dynamic>>(
        future: _f,
        builder: (context, rows) {
          final due = rows.where((r) => r['is_due'] == true && r['preview'] != null).toList();
          final later = rows.where((r) => r['is_due'] != true && r['preview'] != null).toList();
          if (due.isEmpty && later.isEmpty) {
            return Padding(padding: const EdgeInsets.all(24), child: Text(tr(context, 'no_due')));
          }
          Widget row(dynamic r, bool isDue) => Container(
                decoration: BoxDecoration(border: Border(bottom: BorderSide(color: p.line))),
                child: ListTile(
                  title: Text('${r['preview']}…', style: matnStyle(context, 19).copyWith(height: 1.5), maxLines: 2,
                      overflow: TextOverflow.ellipsis),
                  subtitle: Text('${r['title_ar'] ?? r['text_id']} · ${tr(context, 'due')}: '
                      '${DateTime.fromMillisecondsSinceEpoch(((r['due'] as num) * 1000).round()).toLocal().toString().substring(0, 16)}'),
                  trailing: isDue
                      ? FilledButton(
                          onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                              builder: (_) => ReciteScreen(textId: r['text_id'] as String, title: (r['title_ar'] ?? '') as String,
                                  startWordId: r['start_word'] as String, endWordId: r['end_word'] as String))),
                          child: Text(tr(context, 'review_now')),
                        )
                      : null,
                ),
              );
          return ListView(children: [
            if (due.isEmpty) Padding(padding: const EdgeInsets.all(16), child: Text(tr(context, 'no_due'))),
            for (final r in due) row(r, true),
            for (final r in later) row(r, false),
          ]);
        },
      ),
    );
  }
}
