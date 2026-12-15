import 'package:flutter/material.dart';

import '../l10n.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'backend_screen.dart';
import 'import_screen.dart';
import 'library_screen.dart';
import 'mistakes_screen.dart';
import 'progress_screen.dart';
import 'revision_screen.dart';
import 'settings_screen.dart';

/// Screen 1 - Home.
class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final p = Palette.of(context);
    void go(Widget w) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => w));
    final ready = s.configured && s.connectionError == null;
    return Scaffold(
      appBar: AppBar(
        title: Text(tr(context, 'app'), style: const TextStyle(fontFamily: 'Amiri', fontSize: 28, fontWeight: FontWeight.w700)),
        actions: [IconButton(icon: const Icon(Icons.refresh), onPressed: s.refresh)],
      ),
      body: RefreshIndicator(
        onRefresh: s.refresh,
        child: ListView(padding: const EdgeInsets.all(20), children: [
          Text(tr(context, 'tagline'), style: TextStyle(color: p.ink2)),
          const StatusStrip(),
          if (!ready) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(color: p.amberSoft, borderRadius: BorderRadius.circular(8)),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(tr(context, 'setup_backend')),
                const SizedBox(height: 8),
                FilledButton(onPressed: () => go(const BackendScreen()), child: Text(tr(context, 'backend'))),
              ]),
            ),
          ],
          const SizedBox(height: 18),
          _Tile(Icons.menu_book_outlined, tr(context, 'library'), () => go(const LibraryScreen())),
          _Tile(Icons.event_repeat_outlined, tr(context, 'revision'), () => go(const RevisionScreen())),
          _Tile(Icons.insights_outlined, tr(context, 'progress'), () => go(const ProgressScreen())),
          _Tile(Icons.history_edu_outlined, tr(context, 'mistakes'), () => go(const MistakesScreen())),
          _Tile(Icons.post_add_outlined, tr(context, 'import'), () => go(const ImportScreen())),
          _Tile(Icons.tune_outlined, tr(context, 'settings'), () => go(const SettingsScreen())),
          _Tile(Icons.lan_outlined, tr(context, 'backend'), () => go(const BackendScreen())),
        ]),
      ),
    );
  }
}

class _Tile extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  const _Tile(this.icon, this.label, this.onTap);

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    return Container(
      decoration: BoxDecoration(border: Border(bottom: BorderSide(color: p.line))),
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
        leading: Icon(icon),
        title: Text(label, style: const TextStyle(fontSize: 17)),
        trailing: Icon(Icons.chevron_left, color: p.ink2),
        onTap: onTap,
      ),
    );
  }
}
