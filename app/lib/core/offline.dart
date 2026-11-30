import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:path_provider/path_provider.dart';

/// Where cached reports and queued entries live. Abstract so the logic can be
/// unit-tested without the platform plugins.
abstract class Store {
  Future<String?> read(String name);
  Future<void> write(String name, String value);
  Future<void> delete(String name);
}

class MemoryStore implements Store {
  final Map<String, String> _data = {};

  @override
  Future<String?> read(String name) async => _data[name];

  @override
  Future<void> write(String name, String value) async => _data[name] = value;

  @override
  Future<void> delete(String name) async => _data.remove(name);
}

/// One JSON file per key inside the app's private support directory.
class FileStore implements Store {
  FileStore(this.directory);

  final Directory directory;

  File _file(String name) => File('${directory.path}${Platform.pathSeparator}$name.json');

  @override
  Future<String?> read(String name) async {
    final file = _file(name);
    if (!await file.exists()) return null;
    return file.readAsString();
  }

  @override
  Future<void> write(String name, String value) async {
    await directory.create(recursive: true);
    final file = _file(name);
    final temp = File('${file.path}.tmp');
    await temp.writeAsString(value);
    await temp.rename(file.path);
  }

  @override
  Future<void> delete(String name) async {
    final file = _file(name);
    if (await file.exists()) await file.delete();
  }

  static Future<FileStore> open() async {
    final dir = await getApplicationSupportDirectory();
    final store = FileStore(Directory('${dir.path}${Platform.pathSeparator}offline'));
    await store.directory.create(recursive: true);
    return store;
  }
}

/// A report payload plus when it was fetched, so the UI can say how old it is.
class CachedResponse {
  const CachedResponse(this.body, this.savedAt);

  final Map<String, dynamic> body;
  final DateTime savedAt;
}

/// Last successful response per endpoint — what makes the app readable offline.
class ResponseCache {
  ResponseCache(this.store);

  final Store store;

  static String keyFor(String path, Map<String, dynamic>? query) {
    final parts = (query ?? const <String, dynamic>{})
        .entries
        .map((e) => '${e.key}=${e.value}')
        .toList()
      ..sort();
    final raw = parts.isEmpty ? path : '$path?${parts.join('&')}';
    return 'cache_${raw.replaceAll(RegExp(r'[^A-Za-z0-9]+'), '_')}';
  }

  Future<CachedResponse?> read(String path, Map<String, dynamic>? query) async {
    final raw = await store.read(keyFor(path, query));
    if (raw == null) return null;
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      return CachedResponse(
        Map<String, dynamic>.from(decoded['body'] as Map),
        DateTime.tryParse('${decoded['saved_at']}') ?? DateTime.now(),
      );
    } catch (_) {
      return null;
    }
  }

  Future<void> write(String path, Map<String, dynamic>? query, Map<String, dynamic> body) async {
    await store.write(
      keyFor(path, query),
      jsonEncode({'saved_at': DateTime.now().toIso8601String(), 'body': body}),
    );
  }
}

/// One entry created while offline.
class PendingEntry {
  PendingEntry({
    required this.clientId,
    required this.kind,
    required this.payload,
    required this.createdAt,
    this.error,
  });

  final String clientId;
  final String kind;
  final Map<String, dynamic> payload;
  final DateTime createdAt;
  String? error;

  String get label => kind.replaceAll('_', ' ');

  Map<String, dynamic> toJson() => {
        'client_id': clientId,
        'kind': kind,
        'payload': payload,
        'created_at': createdAt.toIso8601String(),
        'error': error,
      };

  factory PendingEntry.fromJson(Map<String, dynamic> json) => PendingEntry(
        clientId: '${json['client_id']}',
        kind: '${json['kind']}',
        payload: Map<String, dynamic>.from((json['payload'] as Map?) ?? const {}),
        createdAt: DateTime.tryParse('${json['created_at']}') ?? DateTime.now(),
        error: json['error'] as String?,
      );
}

/// Vouchers waiting to reach the server, persisted so they survive a restart.
class OfflineQueue {
  OfflineQueue(this.store);

  final Store store;
  static const _name = 'outbox';

  List<PendingEntry>? _items;
  Future<void> _lock = Future.value();

  Future<List<PendingEntry>> all() async {
    if (_items != null) return List.unmodifiable(_items!);
    final raw = await store.read(_name);
    if (raw == null) {
      _items = [];
      return const [];
    }
    try {
      final list = jsonDecode(raw) as List;
      _items = list
          .map((e) => PendingEntry.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList();
    } catch (_) {
      _items = [];
    }
    return List.unmodifiable(_items!);
  }

  Future<int> get length async => (await all()).length;

  Future<List<PendingEntry>> get pending async =>
      (await all()).where((e) => e.error == null).toList();

  Future<PendingEntry> add(String kind, Map<String, dynamic> payload,
      {String? clientId}) async {
    final entry = PendingEntry(
      clientId: clientId ?? newClientId(),
      kind: kind,
      payload: payload,
      createdAt: DateTime.now(),
    );
    await _mutate((items) => items.add(entry));
    return entry;
  }

  Future<void> remove(String clientId) =>
      _mutate((items) => items.removeWhere((e) => e.clientId == clientId));

  Future<void> markFailed(String clientId, String error) => _mutate((items) {
        for (final item in items) {
          if (item.clientId == clientId) item.error = error;
        }
      });

  Future<void> _mutate(void Function(List<PendingEntry>) change) {
    _lock = _lock.then((_) async {
      final items = List<PendingEntry>.from(await all());
      change(items);
      _items = items;
      await store.write(_name, jsonEncode(items.map((e) => e.toJson()).toList()));
    });
    return _lock;
  }
}

/// Unique per entry, generated on the device — the server uses it to make a
/// retry a no-op instead of a second voucher.
String newClientId() {
  final random = Random.secure();
  final stamp = DateTime.now().microsecondsSinceEpoch.toRadixString(16);
  final noise = List.generate(4, (_) => random.nextInt(1 << 16).toRadixString(16).padLeft(4, '0')).join();
  return '$stamp-$noise';
}
