import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';
import 'token_store.dart';
import 'offline.dart';
import 'format.dart';

enum AppMode { cloud, lan }

/// Holds the login state, the active company and the reporting period.
class AppState extends ChangeNotifier {
  AppState({ApiClient? api, TokenStore? storage})
      : api = api ?? ApiClient(),
        _storage = storage ?? const PrefsTokenStore();

  final ApiClient api;
  final TokenStore _storage;

  AppMode mode = AppMode.cloud;
  String baseUrl = '';
  String? token;
  Map<String, dynamic>? company;
  Map<String, dynamic>? user;
  DateTime from = fyStart();
  DateTime to = DateTime.now();
  bool booting = true;
  String? lastError;

  bool get isLoggedIn => token != null;
  bool get isLan => mode == AppMode.lan;
  String get companyName => (company?['name'] ?? 'Tally company') as String;
  String? get lastSyncAt => company?['last_sync_at'] as String?;

  List<String> get permissions =>
      ((user?['permissions'] as List?) ?? const []).map((e) => '$e').toList();

  bool can(String permission) =>
      permissions.contains('*') || permissions.contains(permission);

  Future<void> init() async {
    final prefs = await SharedPreferences.getInstance();
    baseUrl = prefs.getString('base_url') ?? '';
    mode = (prefs.getString('mode') == 'lan') ? AppMode.lan : AppMode.cloud;
    from = DateTime.tryParse(prefs.getString('from') ?? '') ?? fyStart();
    to = DateTime.tryParse(prefs.getString('to') ?? '') ?? DateTime.now();
    token = await _storage.read(key: 'token');
    api.baseUrl = baseUrl;
    api.token = token;

    try {
      final store = await FileStore.open();
      api.attachOffline(ResponseCache(store), OfflineQueue(store));
    } catch (_) {
      // no writable storage on this device
    }
    if (token != null && baseUrl.isNotEmpty) {
      try {
        await refreshBootstrap();
      } on ApiException {
        token = null; // stale token or server moved
        await _storage.delete(key: 'token');
      }
    }
    booting = false;
    notifyListeners();

    unawaited(api.flushQueue());
  }

  Future<void> login({
    required String url,
    required AppMode appMode,
    String? email,
    String? password,
    String? pin,
  }) async {
    baseUrl = _normalise(url);
    mode = appMode;
    api.baseUrl = baseUrl;
    api.token = null;

    final result = appMode == AppMode.lan
        ? await api.loginWithPin(pin ?? '')
        : await api.loginWithPassword(email ?? '', password ?? '');

    token = result['access_token'] as String;
    api.token = token;
    if (result['user'] is Map) user = Map<String, dynamic>.from(result['user'] as Map);
    if (result['company'] is Map) {
      company = Map<String, dynamic>.from(result['company'] as Map);
    }
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('base_url', baseUrl);
    await prefs.setString('mode', mode == AppMode.lan ? 'lan' : 'cloud');
    await _storage.write(key: 'token', value: token);

    // A failing bootstrap must not trap the user on the login screen: sign in
    // first, then let the shell show what is wrong (and offer Retry).
    try {
      await refreshBootstrap();
    } on ApiException catch (e) {
      lastError = e.message;
    } catch (e) {
      lastError = '$e';
    }
    notifyListeners();
  }

  String _normalise(String url) {
    var value = url.trim();
    if (!value.startsWith('http://') && !value.startsWith('https://')) {
      value = 'http://$value';
    }
    while (value.endsWith('/')) {
      value = value.substring(0, value.length - 1);
    }
    return value;
  }

  Future<void> refreshBootstrap() async {
    try {
      final data = await api.bootstrap();
      company = Map<String, dynamic>.from(data['company'] as Map);
      user = Map<String, dynamic>.from(data['user'] as Map);
      lastError = null;
    } on ApiException catch (e) {
      lastError = e.message;
      rethrow;
    }
  }

  Future<void> setPeriod(DateTime newFrom, DateTime newTo) async {
    from = newFrom;
    to = newTo;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('from', apiDate(from));
    await prefs.setString('to', apiDate(to));
    notifyListeners();
  }

  Future<void> logout() async {
    token = null;
    api.token = null;
    company = null;
    user = null;
    await _storage.delete(key: 'token');
    notifyListeners();
  }
}

class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child})
      : super(notifier: state);

  static AppState of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<AppScope>();
    assert(scope != null, 'AppScope missing above this widget');
    return scope!.notifier!;
  }
}
