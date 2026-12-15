import 'dart:convert';

import 'package:flutter/material.dart';

import '../l10n.dart';
import '../services/api.dart';
import '../state.dart';
import '../theme.dart';

/// Screen 13 - Backend connection configuration.
class BackendScreen extends StatefulWidget {
  const BackendScreen({super.key});
  @override
  State<BackendScreen> createState() => _BackendScreenState();
}

class _BackendScreenState extends State<BackendScreen> {
  late final TextEditingController _url;
  late final TextEditingController _token;
  String? result;
  bool ok = false;

  @override
  void initState() {
    super.initState();
    final s = AppScope.of(context, listen: false);
    _url = TextEditingController(text: s.baseUrl);
    _token = TextEditingController(text: s.token);
  }

  Future<void> _test() async {
    setState(() => result = '…');
    try {
      final c = BackendClient(_url.text.trim(), _token.text.trim());
      final info = await c.info();
      setState(() {
        ok = true;
        result = const JsonEncoder.withIndent('  ').convert(info['engine']);
      });
    } catch (e) {
      setState(() {
        ok = false;
        result = '$e';
      });
    }
  }

  Future<void> _save() async {
    final s = AppScope.of(context, listen: false);
    s.update((a) {
      a.baseUrl = _url.text.trim();
      a.token = _token.text.trim();
    });
    await s.refresh();
    if (mounted) Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(tr(context, 'backend'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text(tr(context, 'lan_help'), style: TextStyle(color: p.ink2, fontSize: 13)),
        const SizedBox(height: 14),
        TextField(
          controller: _url,
          keyboardType: TextInputType.url,
          textDirection: TextDirection.ltr,
          decoration: InputDecoration(labelText: tr(context, 'server_url'), hintText: 'http://192.168.1.10:8765'),
        ),
        const SizedBox(height: 10),
        TextField(
          controller: _token,
          obscureText: true,
          textDirection: TextDirection.ltr,
          decoration: InputDecoration(labelText: tr(context, 'token')),
        ),
        const SizedBox(height: 12),
        Row(children: [
          OutlinedButton(onPressed: _test, child: Text(tr(context, 'test'))),
          const SizedBox(width: 10),
          FilledButton(onPressed: _save, child: Text(tr(context, 'save'))),
        ]),
        if (result != null)
          Container(
            margin: const EdgeInsets.only(top: 14),
            padding: const EdgeInsets.all(10),
            color: ok ? p.surface : p.madderSoft,
            child: Text(result!, textDirection: TextDirection.ltr, style: const TextStyle(fontSize: 12)),
          ),
      ]),
    );
  }
}
