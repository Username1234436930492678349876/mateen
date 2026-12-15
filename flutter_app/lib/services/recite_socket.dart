import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:web_socket_channel/web_socket_channel.dart';

/// WebSocket connection to /ws/recite. Audio goes out as binary PCM16 frames; everything
/// else is JSON (protocol: docs/API.md).
class ReciteSocket {
  final Uri uri;
  WebSocketChannel? _ch;
  StreamSubscription? _sub;
  final _messages = StreamController<Map<String, dynamic>>.broadcast();
  final _closed = StreamController<int?>.broadcast();
  bool get isOpen => _ch != null;

  ReciteSocket(this.uri);

  Stream<Map<String, dynamic>> get messages => _messages.stream;
  Stream<int?> get closed => _closed.stream;

  Future<void> connect() async {
    final ch = WebSocketChannel.connect(uri);
    await ch.ready.timeout(const Duration(seconds: 8));
    _ch = ch;
    _sub = ch.stream.listen(
      (data) {
        if (data is String) {
          try {
            _messages.add(jsonDecode(data) as Map<String, dynamic>);
          } catch (_) {}
        }
      },
      onDone: () {
        final code = ch.closeCode;
        _ch = null;
        _closed.add(code);
      },
      onError: (_) {
        _ch = null;
        _closed.add(null);
      },
      cancelOnError: true,
    );
  }

  void sendJson(Map<String, dynamic> m) => _ch?.sink.add(jsonEncode(m));
  void sendAudio(Uint8List pcm16) => _ch?.sink.add(pcm16);

  Future<void> close() async {
    await _sub?.cancel();
    await _ch?.sink.close();
    _ch = null;
  }

  Future<void> dispose() async {
    await close();
    await _messages.close();
    await _closed.close();
  }
}
