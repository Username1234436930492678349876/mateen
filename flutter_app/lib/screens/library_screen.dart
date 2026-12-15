import 'package:flutter/material.dart';

import '../l10n.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'text_details_screen.dart';

/// Screen 2 - Matn library (table-of-contents style list, primary text first).
class LibraryScreen extends StatelessWidget {
  const LibraryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final s = AppScope.of(context);
    final p = Palette.of(context);
    final items = [...s.library]..sort((a, b) => (b.id == 'risala_jamia' ? 1 : 0) - (a.id == 'risala_jamia' ? 1 : 0));
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'library'))),
      body: RefreshIndicator(
        onRefresh: s.refresh,
        child: items.isEmpty
            ? ListView(children: [Padding(padding: const EdgeInsets.all(24), child: Text(s.connectionError ?? tr(context, 'no_data')))])
            : ListView.separated(
                padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 8),
                itemCount: items.length,
                separatorBuilder: (_, __) => Divider(color: p.line, height: 1),
                itemBuilder: (context, i) {
                  final m = items[i];
                  return InkWell(
                    onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => TextDetailsScreen(id: m.id))),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(vertical: 14),
                      child: Row(children: [
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text(m.title, style: matnStyle(context, 23).copyWith(height: 1.5)),
                            Text([m.author, m.subject].whereType<String>().join(' — '),
                                style: TextStyle(color: p.ink2, fontSize: 13)),
                          ]),
                        ),
                        Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                          Text('${m.wordCount} ${tr(context, 'words')}', style: TextStyle(color: p.ink2, fontSize: 12)),
                          const SizedBox(height: 4),
                          VerificationBadge(m.verification),
                        ]),
                      ]),
                    ),
                  );
                },
              ),
      ),
    );
  }
}
