import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n.dart';
import '../models.dart';
import '../services/audio_capture.dart';
import '../services/recite_socket.dart';
import '../state.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'results_screen.dart';

/// Screen 7 - Live recitation (التسميع).
///
/// Audio is streamed to the local backend; the backend does speech recognition AND the
/// alignment against the reference. This screen only renders the word states it receives.
class ReciteScreen extends StatefulWidget {
  final String textId;
  final String title;
  final String startWordId;
  final String endWordId;
  const ReciteScreen({super.key, required this.textId, required this.title, required this.startWordId, required this.endWordId});

  @override
  State<ReciteScreen> createState() => _ReciteScreenState();
}

class _ReciteScreenState extends State<ReciteScreen> {
  ReciteSocket? _socket;
  final AudioCapture _capture = AudioCapture();
  StreamSubscription? _msgSub, _closeSub;

  List<PWord> words = [];
  final Map<int, WState> states = {};
  final Set<int> shown = {};
  Map<String, dynamic> counts = {};
  double progress = 0;
  int frontier = -1;
  bool connected = false, ready = false, micOn = false, paused = false, finished = false, speaking = false;
  bool simulated = false, pendingSound = false, disposed = false;
  String engineStatus = '', asrCommitted = '', asrPartial = '';
  bool showDebug = false;

  AppState get app => AppScope.of(context, listen: false);

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      showDebug = app.debug;
      _connect();
    });
  }

  Future<void> _connect({bool isRetry = false}) async {
    if (disposed) return;
    final sock = ReciteSocket(app.api.reciteSocketUri());
    try {
      await sock.connect();
    } catch (e) {
      if (!mounted) return;
      setState(() => connected = false);
      snack(context, '${tr(context, 'not_connected')}: $e');
      Future.delayed(const Duration(seconds: 3), () => _connect(isRetry: true));
      return;
    }
    _socket = sock;
    _msgSub = sock.messages.listen(_onMessage);
    _closeSub = sock.closed.listen((code) {
      if (!mounted || finished) return;
      setState(() {
        connected = false;
        ready = false;
      });
      _stopMic();
      snack(context, code == 4401 ? 'Access token rejected' : tr(context, 'connection_lost'));
      if (code != 4401) Future.delayed(const Duration(seconds: 2), () => _connect(isRetry: true));
    });
    setState(() => connected = true);
    sock.sendJson({
      'type': 'start',
      'text_id': widget.textId,
      'start_word_id': widget.startWordId,
      'end_word_id': widget.endWordId,
      'sample_rate': 16000,
      'settings': app.sessionSettings(),
    });
    if (isRetry && mounted) snack(context, tr(context, 'reconnected'));
  }

  void _onMessage(Map<String, dynamic> m) {
    if (!mounted) return;
    switch (m['type']) {
      case 'ready':
        setState(() {
          words = (m['words'] as List).map((e) => PWord.fromJson(e as Map<String, dynamic>)).toList();
          states.clear();
          shown.clear();
          ready = true;
          engineStatus = (m['engine']?['status'] ?? '') as String;
        });
        if (engineStatus != 'ready') snack(context, tr(context, 'engine_not_ready') + engineStatus);
        break;
      case 'update':
        _applyUpdate(m);
        break;
      case 'status':
        if (m['state'] == 'restarted') {
          setState(() {
            states.clear();
            shown.clear();
            progress = 0;
            frontier = -1;
          });
        }
        break;
      case 'results':
        finished = true;
        _stopMic();
        final res = (m['results'] as Map).cast<String, dynamic>();
        Navigator.of(context).pushReplacement(MaterialPageRoute(
          builder: (_) => ResultsScreen(
            results: res, title: widget.title, textId: widget.textId,
            startWordId: widget.startWordId, endWordId: widget.endWordId,
          ),
        ));
        break;
      case 'error':
        snack(context, '${m['message']}');
        break;
    }
  }

  void _applyUpdate(Map<String, dynamic> m) {
    final alerts = (m['alerts'] as List?) ?? const [];
    setState(() {
      for (final w in (m['words'] as List)) {
        final j = (w as Map).cast<String, dynamic>();
        states[j['i'] as int] = WState.fromJson(j);
      }
      counts = (m['counts'] as Map?)?.cast<String, dynamic>() ?? counts;
      progress = ((m['progress'] ?? 0) as num).toDouble();
      frontier = (m['frontier'] ?? -1) as int;
      speaking = (m['vad']?['speaking'] ?? false) as bool;
      asrCommitted = (m['asr']?['committed'] ?? '') as String;
      asrPartial = (m['asr']?['partial'] ?? '') as String;
      simulated = (m['debug']?['simulated_input'] ?? simulated) as bool;
      if (app.autoReveal) {
        for (final i in alerts) {
          shown.add(i as int);
        }
      }
    });
    if (alerts.isNotEmpty) _feedback();
    if (pendingSound && !speaking) {
      pendingSound = false;
      SystemSound.play(SystemSoundType.click);
    }
    final hint = m['hint'];
    if (hint is Map) snack(context, tr(context, 'next_word') + wordText(context, '${hint['display']}'));
  }

  void _feedback() {
    if (app.vibrate) HapticFeedback.mediumImpact();
    if (app.sound) {
      // never play a sound while the user is speaking: it would be picked up by the microphone
      if (speaking) {
        pendingSound = true;
      } else {
        SystemSound.play(SystemSoundType.click);
      }
    }
  }

  Future<void> _toggleMic() async {
    if (!ready) return;
    if (!micOn) {
      final ok = await _capture.start((chunk) {
        if (!paused && !finished) _socket?.sendAudio(chunk);
      });
      if (!mounted) return;
      if (!ok) {
        snack(context, tr(context, 'mic_denied'));
        return;
      }
      setState(() {
        micOn = true;
        paused = false;
      });
    } else if (!paused) {
      _socket?.sendJson({'type': 'pause'});
      setState(() => paused = true);
    } else {
      _socket?.sendJson({'type': 'resume'});
      setState(() => paused = false);
    }
  }

  Future<void> _stopMic() async {
    if (_capture.running) await _capture.stop();
    if (mounted) setState(() => micOn = false);
  }

  @override
  void dispose() {
    disposed = true;
    _msgSub?.cancel();
    _closeSub?.cancel();
    _capture.dispose();
    _socket?.dispose();
    super.dispose();
  }

  // ------------------------------------------------------------------ UI
  Widget _word(PWord w) {
    final p = Palette.of(context);
    final size = app.fontSize;
    final st = states[w.i] ?? WState.hidden;
    final text = wordText(context, w.display);
    final isNext = w.i == frontier + 1 && st.s == 'hidden';
    final show = shown.contains(w.i);
    Color color = p.ink;
    Color? bg;
    Color? underline;
    TextDecorationStyle ustyle = TextDecorationStyle.solid;
    TextDecoration? deco;
    switch (st.s) {
      case 'hidden':
      case 'pending':
        color = Colors.transparent;
        underline = isNext ? p.gold : (st.s == 'pending' ? p.ink2 : p.line);
        ustyle = isNext ? TextDecorationStyle.solid : TextDecorationStyle.dotted;
        deco = TextDecoration.underline;
        break;
      case 'correct':
        color = st.provisional ? p.ink2 : p.ink;
        break;
      case 'self_corrected':
        color = p.emerald;
        underline = p.gold;
        deco = TextDecoration.underline;
        break;
      case 'incorrect':
        color = show ? p.madder : Colors.transparent;
        bg = p.madderSoft;
        underline = p.madder;
        deco = TextDecoration.underline;
        break;
      case 'uncertain':
        color = show ? p.amber : Colors.transparent;
        bg = p.amberSoft;
        underline = p.amber;
        deco = TextDecoration.underline;
        break;
      case 'hinted':
        color = p.gold;
        break;
      case 'skipped':
        color = p.ink2.withValues(alpha: 0.5);
        deco = TextDecoration.lineThrough;
        break;
    }
    final tappable = const {'incorrect', 'uncertain', 'self_corrected'}.contains(st.s);
    return GestureDetector(
      onTap: tappable ? () => _details(w, st) : null,
      child: AnimatedContainer(
        duration: MediaQuery.of(context).disableAnimations ? Duration.zero : const Duration(milliseconds: 300),
        margin: const EdgeInsets.symmetric(horizontal: 2),
        padding: const EdgeInsets.symmetric(horizontal: 2),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(4)),
        child: Text(text,
            style: matnStyle(context, size, color: color).copyWith(
              decoration: deco,
              decorationColor: underline,
              decorationStyle: ustyle,
              decorationThickness: 2,
            )),
      ),
    );
  }

  void _details(PWord w, WState st) {
    final p = Palette.of(context);
    showModalBottomSheet(
      context: context,
      builder: (ctx) => StatefulBuilder(builder: (ctx, setSheet) {
        final isShown = shown.contains(w.i);
        final reason = st.err != null ? tr(context, st.err!) : (st.unc != null ? tr(context, st.unc!) : tr(context, 'self_corrected'));
        return Padding(
          padding: const EdgeInsets.all(20),
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(tr(context, 'heard'), style: TextStyle(color: p.ink2)),
            Text(st.heard ?? '—', style: matnStyle(context, 26)),
            const SizedBox(height: 6),
            Text('${tr(context, 'type')}: $reason'),
            if (st.prob != null) Text('ASR: ${(st.prob! * 100).round()}%', style: TextStyle(color: p.ink2)),
            if (isShown) Text('${tr(context, 'expected')}: ${wordText(context, w.display)}', style: matnStyle(context, 22, color: p.emerald)),
            const SizedBox(height: 12),
            Row(children: [
              if (!isShown)
                FilledButton(
                  onPressed: () {
                    setState(() => shown.add(w.i));
                    setSheet(() {});
                  },
                  child: Text(tr(context, 'show_word')),
                ),
              const SizedBox(width: 8),
              TextButton(onPressed: () => Navigator.pop(ctx), child: Text(tr(context, 'close'))),
            ]),
          ]),
        );
      }),
    );
  }

  Widget _lawh() {
    final units = <List<PWord>>[];
    for (final w in words) {
      if (units.isEmpty || units.last.first.unitId != w.unitId) units.add([]);
      units.last.add(w);
    }
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      for (final u in units)
        Padding(
          padding: const EdgeInsets.only(bottom: 4),
          child: u.any((w) => w.hemistich != null)
              ? Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  for (final h in [0, 1])
                    Expanded(child: Wrap(alignment: WrapAlignment.center, children: [
                      for (final w in u.where((w) => (w.hemistich ?? 0) == h)) _word(w),
                    ])),
                ])
              : Wrap(children: [for (final w in u) _word(w)]),
        ),
    ]);
  }

  @override
  Widget build(BuildContext context) {
    final p = Palette.of(context);
    final c = counts;
    final correct = ((c['correct'] ?? 0) as int) + ((c['self_corrected'] ?? 0) as int);
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.title, style: const TextStyle(fontFamily: 'Amiri', fontSize: 21)),
        actions: [
          IconButton(icon: Icon(showDebug ? Icons.bug_report : Icons.bug_report_outlined),
              onPressed: () => setState(() => showDebug = !showDebug)),
        ],
      ),
      body: Column(children: [
        LinearProgressIndicator(value: progress, minHeight: 3),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
          child: Row(children: [
            Icon(Icons.circle, size: 9, color: connected ? p.emerald : p.madder),
            const SizedBox(width: 6),
            Text(!connected ? tr(context, 'not_connected')
                : !micOn ? tr(context, 'tap_mic')
                : paused ? tr(context, 'paused') : tr(context, 'listening'),
                style: TextStyle(color: p.ink2, fontSize: 13)),
            const Spacer(),
            Text('${tr(context, 'correct')} $correct · ${tr(context, 'errors')} ${c['incorrect'] ?? 0} · ${tr(context, 'uncertain')} ${c['uncertain'] ?? 0}',
                style: TextStyle(color: p.ink2, fontSize: 12)),
          ]),
        ),
        if (simulated)
          Container(width: double.infinity, color: p.amberSoft, padding: const EdgeInsets.all(8), child: Text(tr(context, 'sim_warning'))),
        Expanded(
          child: !ready
              ? const Center(child: CircularProgressIndicator())
              : SingleChildScrollView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 24), child: _lawh()),
        ),
        if (showDebug)
          Container(
            width: double.infinity,
            constraints: const BoxConstraints(maxHeight: 140),
            color: p.surface,
            padding: const EdgeInsets.all(10),
            child: SingleChildScrollView(
              child: Text('${tr(context, 'asr_text')}: $asrCommitted\n${tr(context, 'partial')}: $asrPartial\nengine: $engineStatus',
                  style: const TextStyle(fontSize: 13)),
            ),
          ),
      ]),
      bottomNavigationBar: SafeArea(
        child: Container(
          decoration: BoxDecoration(color: p.surface, border: Border(top: BorderSide(color: p.line))),
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
          child: Row(mainAxisAlignment: MainAxisAlignment.spaceEvenly, children: [
            IconButton(tooltip: tr(context, 'restart'), icon: const Icon(Icons.restart_alt),
                onPressed: () => _socket?.sendJson({'type': 'restart'})),
            IconButton(tooltip: tr(context, 'reveal'), icon: const Icon(Icons.visibility_outlined),
                onPressed: () => _socket?.sendJson({'type': 'reveal'})),
            GestureDetector(
              onTap: _toggleMic,
              child: Container(
                width: 62, height: 62,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: p.dark ? p.emerald : MColors.emeraldDeep,
                  border: Border.all(color: micOn && !paused && speaking ? p.gold : Colors.transparent, width: 3),
                ),
                child: Icon(micOn && !paused ? Icons.pause : Icons.mic_none, color: p.dark ? p.paper : MColors.ivory, size: 28),
              ),
            ),
            IconButton(tooltip: tr(context, 'hint'), icon: const Icon(Icons.lightbulb_outline),
                onPressed: () => _socket?.sendJson({'type': 'hint'})),
            IconButton(tooltip: tr(context, 'finish'), icon: const Icon(Icons.flag_outlined),
                onPressed: () => _socket?.sendJson({'type': 'stop'})),
          ]),
        ),
      ),
    );
  }
}
