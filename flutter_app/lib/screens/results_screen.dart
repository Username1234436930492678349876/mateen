import 'package:flutter/material.dart';

import '../l10n.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'recite_screen.dart';

/// Screen 8 - Session results.
class ResultsScreen extends StatelessWidget {
  final Map<String, dynamic> results;
  final String title, textId, startWordId, endWordId;
  const ResultsScreen({super.key, required this.results, required this.title, required this.textId,
      required this.startWordId, required this.endWordId});

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    final r = results;
    final acc = r['accuracy'] as num?;
    final range = r['accuracy_range'] as List?;
    String pct(num? v) => v == null ? '—' : '${(v * 100).round()}%';
    final rangeText = range == null || pct(range[0] as num) == pct(range[1] as num) ? '' : '  (${pct(range[0] as num)}–${pct(range[1] as num)})';
    Widget stat(String k, Object? v) => Container(
          width: 150,
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(border: Border.all(color: p.line)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('$v', style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w600)),
            Text(tr(context, k), style: TextStyle(color: p.ink2, fontSize: 12)),
          ]),
        );
    final mistakes = (r['mistakes'] as List?) ?? const [];
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'results'))),
      body: ListView(padding: const EdgeInsets.all(20), children: [
        Text(title, style: matnStyle(context, 22).copyWith(height: 1.4)),
        if (r['simulated_input'] == true)
          Container(margin: const EdgeInsets.only(top: 8), padding: const EdgeInsets.all(8), color: p.amberSoft,
              child: Text(tr(context, 'sim_warning'))),
        const SizedBox(height: 12),
        Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
          Text(pct(acc), style: TextStyle(fontFamily: 'Amiri', fontSize: 60, height: 1, color: p.emerald)),
          const SizedBox(width: 12),
          Expanded(child: Text('${tr(context, 'accuracy')}$rangeText', style: TextStyle(color: p.ink2))),
        ]),
        const SizedBox(height: 6),
        Text(tr(context, 'acc_note'), style: TextStyle(color: p.ink2, fontSize: 12)),
        const SizedBox(height: 16),
        Wrap(children: [
          stat('attempted', '${r['words_attempted']} / ${r['words_total']}'),
          stat('correct', r['correct']),
          stat('self_corrected', r['self_corrected']),
          stat('substitutions', r['substitutions']),
          stat('omissions', r['omissions']),
          stat('insertions', r['insertions']),
          stat('hints_used', r['hints_used']),
          stat('uncertain_events', r['uncertain_events']),
          stat('duration', r['duration_sec']),
          stat('coverage', pct(r['coverage'] as num?)),
        ]),
        if (mistakes.isNotEmpty) ...[
          const SizedBox(height: 20),
          Text(tr(context, 'to_review'), style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 16)),
          for (final m in mistakes)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(wordText(context, '${m['expected']}'), style: matnStyle(context, 22).copyWith(height: 1.4)),
              subtitle: Text('${tr(context, 'heard')}: ${m['heard'] ?? '—'} · ${tr(context, '${m['type'] ?? m['state']}')}'),
            ),
        ],
        const SizedBox(height: 20),
        FilledButton(
          onPressed: () => Navigator.of(context).pushReplacement(MaterialPageRoute(
              builder: (_) => ReciteScreen(textId: textId, title: title, startWordId: startWordId, endWordId: endWordId))),
          child: Text(tr(context, 'again')),
        ),
      ]),
    );
  }
}
