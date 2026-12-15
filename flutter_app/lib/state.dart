import 'package:flutter/widgets.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'models.dart';
import 'services/api.dart';

/// App-wide settings and cached backend data.
class AppState extends ChangeNotifier {
  SharedPreferences? _prefs;

  String baseUrl = 'http://192.168.1.10:8765';
  String token = '';
  String lang = 'ar';
  bool dark = false;
  double fontSize = 28;
  bool showTashkeel = true;
  bool vibrate = true;
  bool sound = false;
  bool autoReveal = false;
  bool strict = false;
  bool debug = false;
  bool retainAudio = false;
  int confirmWords = 2;

  List<MatnSummary> library = [];
  Map<String, dynamic>? info;
  String? connectionError;
  bool loading = false;

  BackendClient get api => BackendClient(baseUrl, token);
  bool get configured => token.isNotEmpty;
  String get engineStatus => (info?['engine']?['status'] as String?) ?? 'unknown';

  Future<void> load() async {
    final p = await SharedPreferences.getInstance();
    _prefs = p;
    baseUrl = p.getString('baseUrl') ?? baseUrl;
    token = p.getString('token') ?? '';
    lang = p.getString('lang') ?? 'ar';
    dark = p.getBool('dark') ?? false;
    fontSize = p.getDouble('fontSize') ?? 28;
    showTashkeel = p.getBool('showTashkeel') ?? true;
    vibrate = p.getBool('vibrate') ?? true;
    sound = p.getBool('sound') ?? false;
    autoReveal = p.getBool('autoReveal') ?? false;
    strict = p.getBool('strict') ?? false;
    debug = p.getBool('debug') ?? false;
    retainAudio = p.getBool('retainAudio') ?? false;
    confirmWords = p.getInt('confirmWords') ?? 2;
    notifyListeners();
  }

  Future<void> save() async {
    final p = _prefs ?? await SharedPreferences.getInstance();
    await p.setString('baseUrl', baseUrl);
    await p.setString('token', token);
    await p.setString('lang', lang);
    await p.setBool('dark', dark);
    await p.setDouble('fontSize', fontSize);
    await p.setBool('showTashkeel', showTashkeel);
    await p.setBool('vibrate', vibrate);
    await p.setBool('sound', sound);
    await p.setBool('autoReveal', autoReveal);
    await p.setBool('strict', strict);
    await p.setBool('debug', debug);
    await p.setBool('retainAudio', retainAudio);
    await p.setInt('confirmWords', confirmWords);
    notifyListeners();
  }

  void update(void Function(AppState s) f) {
    f(this);
    save();
  }

  Future<void> refresh() async {
    if (!configured) {
      connectionError = 'not configured';
      notifyListeners();
      return;
    }
    loading = true;
    notifyListeners();
    try {
      info = await api.info();
      library = await api.library();
      connectionError = null;
    } catch (e) {
      connectionError = e.toString();
    } finally {
      loading = false;
      notifyListeners();
    }
  }

  Map<String, dynamic> sessionSettings() => {
        'strict': strict,
        'confirm_words': confirmWords,
        'retain_audio': retainAudio,
        'debug': debug,
      };
}

class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child}) : super(notifier: state);

  static AppState of(BuildContext context, {bool listen = true}) {
    final scope = listen
        ? context.dependOnInheritedWidgetOfExactType<AppScope>()
        : context.getInheritedWidgetOfExactType<AppScope>();
    return scope!.notifier!;
  }
}
