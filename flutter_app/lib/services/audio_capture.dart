import 'dart:async';
import 'dart:typed_data';

import 'package:record/record.dart';

/// Microphone capture as a stream of 16 kHz mono PCM16 little-endian chunks.
/// Audio is only streamed to the local backend; nothing is written to the phone.
class AudioCapture {
  final AudioRecorder _rec = AudioRecorder();
  StreamSubscription<Uint8List>? _sub;
  bool running = false;

  Future<bool> start(void Function(Uint8List chunk) onChunk) async {
    if (!await _rec.hasPermission()) return false;
    final stream = await _rec.startStream(const RecordConfig(
      encoder: AudioEncoder.pcm16bits,
      sampleRate: 16000,
      numChannels: 1,
      autoGain: true,
      echoCancel: true,
      noiseSuppress: true,
    ));
    _sub = stream.listen(onChunk);
    running = true;
    return true;
  }

  Future<void> stop() async {
    running = false;
    await _sub?.cancel();
    _sub = null;
    if (await _rec.isRecording()) {
      await _rec.stop();
    }
  }

  Future<void> dispose() async {
    await stop();
    await _rec.dispose();
  }
}
