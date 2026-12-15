import 'package:flutter/material.dart';

import '../l10n.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';

/// Screen 9 - Mistake history.
class MistakesScreen extends StatefulWidget {
  const MistakesScreen({super.key});
  @override
  State<MistakesScreen> createState() => _MistakesScreenState();
}

class _MistakesScreenState extends State<MistakesScreen> {
  late Future<List<dynamic>> _f;

  @override
  void initState() {
    super.initState();
    _f = AppScope.of(context, listen: false).api.mistakes();
  }

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    final lib = {for (final m in AppScope.of(context).library) m.id: m.title};
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'mistakes'))),
      body: Loader<List<dynamic>>(
        future: _f,
        builder: (context, rows) => rows.isEmpty
            ? Padding(padding: const EdgeInsets.all(24), child: Text(tr(context, 'no_data')))
            : ListView.separated(
                padding: const EdgeInsets.all(12),
                itemCount: rows.length,
                separatorBuilder: (_, __) => Divider(color: p.line, height: 1),
                itemBuilder: (context, i) {
                  final m = rows[i];
                  final when = DateTime.fromMillisecondsSinceEpoch(((m['ts'] as num) * 1000).round()).toLocal();
                  return ListTile(
                    title: Text(wordText(context, '${m['expected']}'), style: matnStyle(context, 22).copyWith(height: 1.4)),
                    subtitle: Text('${tr(context, 'heard')}: ${m['heard'] ?? '—'} · ${tr(context, '${m['type'] ?? m['state']}')}\n'
                        '${lib[m['text_id']] ?? m['text_id']} · ${when.toString().substring(0, 10)}'),
                  );
                },
              ),
      ),
    );
  }
}
