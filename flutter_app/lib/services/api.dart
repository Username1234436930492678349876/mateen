import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models.dart';

class ApiException implements Exception {
  final int status;
  final String message;
  ApiException(this.status, this.message);
  @override
  String toString() => status == 401 ? 'Access token rejected (401)' : 'HTTP $status: $message';
}

/// REST client for the local Mateen backend. Every call carries the access token.
class BackendClient {
  final String baseUrl;
  final String token;
  BackendClient(String baseUrl, this.token) : baseUrl = baseUrl.replaceAll(RegExp(r'/+$'), '');

  Map<String, String> get _headers => {'content-type': 'application/json', 'x-mateen-token': token};

  Uri _u(String path, [Map<String, String>? q]) => Uri.parse('$baseUrl$path').replace(queryParameters: q);

  Future<dynamic> _get(String path, [Map<String, String>? q]) async {
    final r = await http.get(_u(path, q), headers: _headers).timeout(const Duration(seconds: 8));
    return _decode(r);
  }

  Future<dynamic> _send(String method, String path, [Object? body]) async {
    final req = http.Request(method, _u(path))
      ..headers.addAll(_headers)
      ..body = body == null ? '' : jsonEncode(body);
    final streamed = await req.send().timeout(const Duration(seconds: 15));
    return _decode(await http.Response.fromStream(streamed));
  }

  dynamic _decode(http.Response r) {
    final text = utf8.decode(r.bodyBytes);
    if (r.statusCode >= 400) {
      String msg = text;
      try {
        msg = (jsonDecode(text) as Map)['detail']?.toString() ?? text;
      } catch (_) {}
      throw ApiException(r.statusCode, msg);
    }
    return text.isEmpty ? null : jsonDecode(text);
  }

  Future<Map<String, dynamic>> health() async => (await _get('/api/health')) as Map<String, dynamic>;
  Future<Map<String, dynamic>> info() async => (await _get('/api/info')) as Map<String, dynamic>;

  Future<List<MatnSummary>> library() async =>
      ((await _get('/api/library')) as List).map((e) => MatnSummary.fromJson(e as Map<String, dynamic>)).toList();

  Future<MatnDetail> matn(String id) async =>
      MatnDetail.fromJson((await _get('/api/matn/${Uri.encodeComponent(id)}')) as Map<String, dynamic>);

  Future<Map<String, dynamic>> importPreview({
    required String format,
    required String content,
    required String title,
    String? author,
    String mode = 'auto',
  }) async =>
      (await _send('POST', '/api/import/preview', {
        'format': format, 'content': content, 'title': title, 'author': author, 'mode': mode,
      })) as Map<String, dynamic>;

  Future<Map<String, dynamic>> importConfirm(Map<String, dynamic> matn) async =>
      (await _send('POST', '/api/import/confirm', {'matn': matn})) as Map<String, dynamic>;

  Future<List<dynamic>> sessions() async => (await _get('/api/sessions')) as List;
  Future<List<dynamic>> mistakes() async => (await _get('/api/mistakes')) as List;
  Future<List<dynamic>> revision() async => (await _get('/api/revision')) as List;
  Future<List<dynamic>> progress() async => (await _get('/api/progress')) as List;
  Future<void> deleteAllSessions() async => _send('DELETE', '/api/sessions');

  /// ws://host:port/ws/recite?token=...
  Uri reciteSocketUri() {
    final u = Uri.parse(baseUrl);
    return u.replace(scheme: u.scheme == 'https' ? 'wss' : 'ws', path: '/ws/recite', queryParameters: {'token': token});
  }
}
