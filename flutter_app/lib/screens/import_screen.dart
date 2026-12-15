import 'dart:convert';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../l10n.dart';
import '../models.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'text_details_screen.dart';

/// Screen 11 - Custom text import (paste / TXT / JSON) with preview before saving.
class ImportScreen extends StatefulWidget {
  const ImportScreen({super.key});
  @override
  State<ImportScreen> createState() => _ImportScreenState();
}

class _ImportScreenState extends State<ImportScreen> {
  final _title = TextEditingController();
  final _author = TextEditingController();
  final _text = TextEditingController();
  String mode = 'auto';
  Map<String, dynamic>? draft;
  MatnDetail? preview;
  String? error;
  bool busy = false;

  String get _format => _text.text.trimLeft().startsWith('{') ? 'json' : 'text';

  Future<void> _pick() async {
    final res = await FilePicker.platform.pickFiles(type: FileType.custom, allowedExtensions: ['txt', 'json'], withData: true);
    final f = res?.files.single;
    if (f == null || f.bytes == null) return;
    if (f.size > 2000000) {
      setState(() => error = '> 2 MB');
      return;
    }
    setState(() {
      _text.text = utf8.decode(f.bytes!, allowMalformed: false);
      if (_title.text.isEmpty) _title.text = f.name.replaceAll(RegExp(r'\.(txt|json)$', caseSensitive: false), '');
      draft = null;
      preview = null;
    });
  }

  Future<void> _preview() async {
    setState(() {
      busy = true;
      error = null;
    });
    try {
      final r = await AppScope.of(context, listen: false).api.importPreview(
          format: _format, content: _text.text, title: _title.text, author: _author.text.isEmpty ? null : _author.text, mode: mode);
      setState(() {
        draft = (r['matn'] as Map).cast<String, dynamic>();
        preview = MatnDetail.fromJson((r['preview'] as Map).cast<String, dynamic>());
      });
    } catch (e) {
      setState(() => error = '$e');
    } finally {
      setState(() => busy = false);
    }
  }

  Future<void> _confirm() async {
    final app = AppScope.of(context, listen: false);
    try {
      final r = await app.api.importConfirm(draft!);
      await app.refresh();
      if (!mounted) return;
      snack(context, tr(context, 'saved'));
      Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => TextDetailsScreen(id: r['id'] as String)));
    } catch (e) {
      setState(() => error = '$e');
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'import'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text(tr(context, 'import_help'), style: TextStyle(color: p.ink2, fontSize: 13)),
        const SizedBox(height: 12),
        TextField(controller: _title, decoration: InputDecoration(labelText: tr(context, 'title'))),
        const SizedBox(height: 10),
        TextField(controller: _author, decoration: InputDecoration(labelText: tr(context, 'author'))),
        const SizedBox(height: 10),
        Row(children: [
          Text(tr(context, 'split')),
          const SizedBox(width: 10),
          DropdownButton<String>(
            value: mode,
            items: [
              DropdownMenuItem(value: 'auto', child: Text(tr(context, 'auto'))),
              DropdownMenuItem(value: 'lines', child: Text(tr(context, 'lines'))),
            ],
            onChanged: (v) => setState(() => mode = v ?? 'auto'),
          ),
          const Spacer(),
          TextButton.icon(onPressed: _pick, icon: const Icon(Icons.upload_file), label: Text(tr(context, 'pick_file'))),
        ]),
        TextField(
          controller: _text,
          minLines: 8,
          maxLines: 18,
          textDirection: TextDirection.rtl,
          style: matnStyle(context, 19).copyWith(height: 1.8),
          decoration: InputDecoration(labelText: tr(context, 'text'), alignLabelWithHint: true),
          onChanged: (_) => setState(() => draft = null),
        ),
        const SizedBox(height: 10),
        Row(children: [
          OutlinedButton(onPressed: busy ? null : _preview, child: Text(tr(context, 'preview'))),
          const SizedBox(width: 10),
          FilledButton(onPressed: draft == null ? null : _confirm, child: Text(tr(context, 'save_library'))),
        ]),
        if (error != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(error!, style: TextStyle(color: p.madder))),
        if (preview != null) ...[
          const SizedBox(height: 16),
          Text('${preview!.words.length} ${tr(context, 'words')}', style: TextStyle(color: p.ink2)),
          for (final ch in preview!.chapters)
            for (final sec in ch.sections) ...[
              if (ch.title != null || sec.title != null)
                Text([ch.title, sec.title].whereType<String>().join(' — '), style: TextStyle(color: p.gold)),
              UnitsView(
                units: sec.units,
                wordBuilder: (w) => Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 3),
                  child: Text(w.display, style: matnStyle(context, 20)),
                ),
              ),
            ],
        ],
      ]),
    );
  }
}
