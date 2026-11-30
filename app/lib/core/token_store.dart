import 'package:shared_preferences/shared_preferences.dart';

/// The session token, kept in the app's private preferences.
///
/// This used to be flutter_secure_storage, which pulls androidx.security and
/// Tink into the APK — thousands of classes that made the release dex merge
/// outgrow the build machine. Preferences are private to the app on a
/// non-rooted phone, and the token only unlocks the office LAN connector.
abstract class TokenStore {
  Future<String?> read({required String key});
  Future<void> write({required String key, required String? value});
  Future<void> delete({required String key});
}

class PrefsTokenStore implements TokenStore {
  const PrefsTokenStore();

  @override
  Future<String?> read({required String key}) async =>
      (await SharedPreferences.getInstance()).getString(key);

  @override
  Future<void> write({required String key, required String? value}) async {
    final prefs = await SharedPreferences.getInstance();
    if (value == null) {
      await prefs.remove(key);
    } else {
      await prefs.setString(key, value);
    }
  }

  @override
  Future<void> delete({required String key}) async =>
      (await SharedPreferences.getInstance()).remove(key);
}

/// For tests.
class MemoryTokenStore implements TokenStore {
  MemoryTokenStore([Map<String, String>? seed]) : _data = {...?seed};

  final Map<String, String> _data;

  @override
  Future<String?> read({required String key}) async => _data[key];

  @override
  Future<void> write({required String key, required String? value}) async {
    if (value == null) {
      _data.remove(key);
    } else {
      _data[key] = value;
    }
  }

  @override
  Future<void> delete({required String key}) async => _data.remove(key);
}
