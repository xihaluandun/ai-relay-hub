import 'package:shared_preferences/shared_preferences.dart';

class AuthStorage {
  static Future<SharedPreferences> get _prefs => SharedPreferences.getInstance();
  static Future<Map<String, String>> load() async {
    final p = await _prefs;
    return {for (final k in ['token', 'device_id', 'lan', 'remote']) k: p.getString(k) ?? ''};
  }
  static Future<void> save(Map<String, String> values) async {
    final p = await _prefs;
    for (final e in values.entries) { await p.setString(e.key, e.value); }
  }
  static Future<void> clear() async {
    final p = await _prefs;
    for (final k in ['token', 'device_id', 'lan', 'remote']) { await p.remove(k); }
  }
}
