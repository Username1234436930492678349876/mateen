import 'package:flutter/material.dart';

import '../l10n.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';

/// Screen 12 - Settings.
class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final p = Palette.of(context);
    Widget sw(String k, bool v, void Function(AppState, bool) set) =>
        SwitchListTile(title: Text(tr(context, k)), value: v, onChanged: (x) => s.update((a) => set(a, x)));
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'settings'))),
      body: ListView(padding: const EdgeInsets.symmetric(vertical: 8), children: [
        ListTile(
          title: Text(tr(context, 'language')),
          trailing: DropdownButton<String>(
            value: s.lang,
            items: const [DropdownMenuItem(value: 'ar', child: Text('العربية')), DropdownMenuItem(value: 'en', child: Text('English'))],
            onChanged: (v) => s.update((a) => a.lang = v ?? 'ar'),
          ),
        ),
        sw('dark', s.dark, (a, x) => a.dark = x),
        sw('tashkeel', s.showTashkeel, (a, x) => a.showTashkeel = x),
        ListTile(
          title: Text(tr(context, 'font_size')),
          subtitle: Slider(value: s.fontSize, min: 20, max: 44, divisions: 12, label: '${s.fontSize.round()}',
              onChanged: (v) => s.update((a) => a.fontSize = v)),
        ),
        Divider(color: p.line),
        sw('vibrate', s.vibrate, (a, x) => a.vibrate = x),
        sw('sound', s.sound, (a, x) => a.sound = x),
        sw('auto_reveal', s.autoReveal, (a, x) => a.autoReveal = x),
        sw('strict', s.strict, (a, x) => a.strict = x),
        ListTile(
          title: Text(tr(context, 'confirm_words')),
          trailing: DropdownButton<int>(
            value: s.confirmWords,
            items: [for (var i = 0; i <= 5; i++) DropdownMenuItem(value: i, child: Text('$i'))],
            onChanged: (v) => s.update((a) => a.confirmWords = v ?? 2),
          ),
        ),
        Divider(color: p.line),
        sw('debug', s.debug, (a, x) => a.debug = x),
        sw('retain', s.retainAudio, (a, x) => a.retainAudio = x),
        ListTile(
          title: Text(tr(context, 'delete_all'), style: TextStyle(color: p.madder)),
          leading: Icon(Icons.delete_outline, color: p.madder),
          onTap: () async {
            final ok = await showDialog<bool>(
              context: context,
              builder: (ctx) => AlertDialog(
                content: Text(tr(context, 'confirm_delete')),
                actions: [
                  TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr(context, 'cancel'))),
                  FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr(context, 'delete'))),
                ],
              ),
            );
            if (ok == true) {
              try {
                await s.api.deleteAllSessions();
                if (context.mounted) snack(context, '✓');
              } catch (e) {
                if (context.mounted) snack(context, '$e');
              }
            }
          },
        ),
      ]),
    );
  }
}
