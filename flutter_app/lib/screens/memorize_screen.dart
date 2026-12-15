import 'package:flutter/material.dart';

import '../l10n.dart';
import '../models.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'recite_screen.dart';

/// Screen 6 - Memorization: read, then hide paragraphs/verses progressively.
/// Long-press a unit to hide/show it; tap a hidden word to peek at that word only.
class MemorizeScreen extends StatefulWidget {
  final MatnDetail matn;
  final List<MUnit> units;
  const MemorizeScreen({super.key, required this.matn, required this.units});

  @override
  State<MemorizeScreen> createState() => _MemorizeScreenState();
}

class _MemorizeScreenState extends State<MemorizeScreen> {
  final Set<String> hiddenUnits = {};
  final Set<int> peeked = {};

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final p = Palette.of(context);
    final unitOf = {for (final u in widget.units) for (final w in u.words) w.index: u.id};
    final all = [for (final u in widget.units) ...u.words];
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'memorize')), actions: [
        TextButton(
          onPressed: () => setState(() {
            if (hiddenUnits.length == widget.units.length) {
              hiddenUnits.clear();
            } else {
              hiddenUnits.addAll(widget.units.map((u) => u.id));
            }
            peeked.clear();
          }),
          child: Text(hiddenUnits.length == widget.units.length ? tr(context, 'show_all') : tr(context, 'hide_all'),
              style: const TextStyle(color: Color(0xFFF3EBD6))),
        ),
      ]),
      body: ListView(padding: const EdgeInsets.fromLTRB(18, 12, 18, 100), children: [
        Text(tr(context, 'tap_to_toggle'), style: TextStyle(color: p.ink2, fontSize: 13)),
        const SizedBox(height: 12),
        UnitsView(
          units: widget.units,
          onUnitTap: (u) => setState(() => hiddenUnits.contains(u.id) ? hiddenUnits.remove(u.id) : hiddenUnits.add(u.id)),
          wordBuilder: (w) {
            final hidden = hiddenUnits.contains(unitOf[w.index]) && !peeked.contains(w.index);
            return GestureDetector(
              onTap: hidden ? () => setState(() => peeked.add(w.index)) : null,
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 3),
                child: Text(
                  wordText(context, w.display),
                  style: matnStyle(context, s.fontSize, color: hidden ? Colors.transparent : p.ink).copyWith(
                    decoration: hidden ? TextDecoration.underline : null,
                    decorationColor: p.line,
                    decorationStyle: TextDecorationStyle.dotted,
                    decorationThickness: 2,
                  ),
                ),
              ),
            );
          },
        ),
      ]),
      floatingActionButton: all.isEmpty
          ? null
          : FloatingActionButton.extended(
              icon: const Icon(Icons.mic_none),
              label: Text(tr(context, 'recite')),
              onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                  builder: (_) => ReciteScreen(
                      textId: widget.matn.id, title: widget.matn.title, startWordId: all.first.id, endWordId: all.last.id))),
            ),
    );
  }
}
