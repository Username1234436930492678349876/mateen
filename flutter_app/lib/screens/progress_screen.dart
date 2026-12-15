import 'package:flutter/material.dart';

import '../l10n.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';

/// Screen 10 - Progress dashboard.
class ProgressScreen extends StatefulWidget {
  const ProgressScreen({super.key});
  @override
  State<ProgressScreen> createState() => _ProgressScreenState();
}

class _ProgressScreenState extends State<ProgressScreen> {
  late Future<List<List<dynamic>>> _f;

  @override
  void initState() {
    super.initState();
    final api = AppScope.of(context, listen: false).api;
    _f = Future.wait([api.progress(), api.sessions()]);
  }

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    final lib = {for (final m in AppScope.of(context).library) m.id: m.title};
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'progress'))),
      body: Loader<List<List<dynamic>>>(
        future: _f,
        builder: (context, data) {
          final prog = data[0];
          final sessions = data[1];
          if (prog.isEmpty) return Padding(padding: const EdgeInsets.all(24), child: Text(tr(context, 'no_data')));
          return ListView(padding: const EdgeInsets.all(16), children: [
            for (final t in prog)
              Container(
                padding: const EdgeInsets.symmetric(vertical: 12),
                decoration: BoxDecoration(border: Border(bottom: BorderSide(color: p.line))),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(lib[t['text_id']] ?? '${t['text_id']}', style: matnStyle(context, 22).copyWith(height: 1.4)),
                  Text('${tr(context, 'sessions')}: ${t['sessions']} · ${tr(context, 'attempted')}: ${t['words_recited']}',
                      style: TextStyle(color: p.ink2)),
                  const SizedBox(height: 8),
                  _Sparkline(values: [for (final a in (t['recent_accuracy'] as List).reversed) (a as num).toDouble()]),
                ]),
              ),
            const SizedBox(height: 20),
            Text(tr(context, 'sessions'), style: const TextStyle(fontWeight: FontWeight.w600)),
            for (final s in sessions.take(30))
              ListTile(
                contentPadding: EdgeInsets.zero,
                dense: true,
                title: Text(lib[s['text_id']] ?? '${s['text_id']}'),
                subtitle: Text(DateTime.fromMillisecondsSinceEpoch(((s['started'] as num) * 1000).round()).toLocal().toString().substring(0, 16) +
                    (s['simulated'] == 1 ? ' ⚠' : '')),
                trailing: Text(s['results']['accuracy'] == null ? '—' : '${((s['results']['accuracy'] as num) * 100).round()}%'),
              ),
          ]);
        },
      ),
    );
  }
}

/// Accuracy of recent sessions as small bars (oldest → newest).
class _Sparkline extends StatelessWidget {
  final List<double> values;
  const _Sparkline({required this.values});

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    if (values.isEmpty) return const SizedBox.shrink();
    return SizedBox(
      height: 40,
      child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
        for (final v in values)
          Container(
            width: 14,
            height: 4 + 36 * v.clamp(0.0, 1.0),
            margin: const EdgeInsetsDirectional.only(end: 4),
            color: v >= 0.9 ? p.emerald : (v >= 0.7 ? p.gold : p.madder),
          ),
      ]),
    );
  }
}
