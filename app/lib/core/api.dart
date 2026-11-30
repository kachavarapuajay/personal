import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'offline.dart';

class ApiException implements Exception {
  ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

/// What the UI needs to know about connectivity.
class OfflineStatus {
  const OfflineStatus({this.offline = false, this.cachedAt, this.pending = 0});

  final bool offline;
  final DateTime? cachedAt;
  final int pending;

  bool get hasPending => pending > 0;

  OfflineStatus copyWith({bool? offline, DateTime? cachedAt, int? pending}) =>
      OfflineStatus(
        offline: offline ?? this.offline,
        cachedAt: cachedAt ?? this.cachedAt,
        pending: pending ?? this.pending,
      );
}

/// Thin JSON client. Works unchanged against the self-hosted backend and
/// against the connector's LAN server, which expose the same /api/v1 routes.
///
/// With a [ResponseCache] and an [OfflineQueue] attached it also works with no
/// connection: reads fall back to the last successful response, and entries
/// created offline are stored and sent later.
class ApiClient {
  ApiClient({this.baseUrl = '', this.token, this.cache, this.queue});

  String baseUrl;
  String? token;
  ResponseCache? cache;
  OfflineQueue? queue;

  final ValueNotifier<OfflineStatus> status = ValueNotifier(const OfflineStatus());

  void attachOffline(ResponseCache responseCache, OfflineQueue offlineQueue) {
    cache = responseCache;
    queue = offlineQueue;
    refreshPending();
  }

  Future<void> refreshPending() async {
    final count = queue == null ? 0 : await queue!.length;
    status.value = status.value.copyWith(pending: count);
  }

  void _markOnline() {
    if (status.value.offline || status.value.cachedAt != null) {
      status.value = OfflineStatus(pending: status.value.pending);
    }
  }

  void _markOffline(DateTime? cachedAt) {
    status.value = status.value.copyWith(offline: true, cachedAt: cachedAt);
  }

  Uri _uri(String path, [Map<String, dynamic>? query]) {
    final clean = path.startsWith('/') ? path : '/$path';
    final uri = Uri.parse('$baseUrl$clean');
    if (query == null || query.isEmpty) return uri;
    return uri.replace(
      queryParameters: {
        ...uri.queryParameters,
        ...query.map((k, v) => MapEntry(k, v == null ? '' : '$v')),
      },
    );
  }

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        if (token != null) 'Authorization': 'Bearer $token',
      };

  Future<Map<String, dynamic>> _decode(http.Response resp) async {
    final body = resp.body.isEmpty
        ? <String, dynamic>{}
        : jsonDecode(resp.body) as Map<String, dynamic>;
    if (resp.statusCode >= 400) {
      final detail = body['detail'];
      String message;
      if (detail is String) {
        message = detail;
      } else if (detail is List && detail.isNotEmpty) {
        final first = detail.first;
        message = first is Map ? '${first['msg'] ?? 'Invalid request'}' : '$first';
      } else {
        message = 'Request failed (${resp.statusCode})';
      }
      throw ApiException(message, statusCode: resp.statusCode);
    }
    return body;
  }

  Future<Map<String, dynamic>> get(String path,
      [Map<String, dynamic>? query]) async {
    try {
      final resp = await http
          .get(_uri(path, query), headers: _headers)
          .timeout(const Duration(seconds: 20));
      final body = await _decode(resp);
      await cache?.write(path, query, body);
      _markOnline();
      return body;
    } on ApiException {
      rethrow;
    } catch (_) {
      final hit = await cache?.read(path, query);
      if (hit != null) {
        _markOffline(hit.savedAt);
        return hit.body;
      }
      _markOffline(null);
      throw ApiException(
          'No connection, and this screen has not been opened on this phone yet.');
    }
  }

  Future<Map<String, dynamic>> post(String path,
      [Map<String, dynamic>? body]) async {
    final resp = await http
        .post(_uri(path), headers: _headers, body: jsonEncode(body ?? {}))
        .timeout(const Duration(seconds: 30));
    return _decode(resp);
  }

  // ------------------------------------------------------------------ auth
  Future<Map<String, dynamic>> loginWithPassword(String email, String password) =>
      post('/api/v1/auth/login', {'email': email, 'password': password});

  Future<Map<String, dynamic>> loginWithPin(String pin) =>
      post('/api/v1/auth/login', {'pin': pin});

  Future<Map<String, dynamic>> bootstrap() => get('/api/v1/bootstrap');

  Future<Map<String, dynamic>> dashboard(String from, String to) =>
      get('/api/v1/dashboard', {'from': from, 'to': to});

  Future<Map<String, dynamic>> outstanding(String side,
          {String? asOn, String? search}) =>
      get('/api/v1/outstanding', {'side': side, 'as_on': asOn, 'search': search});

  Future<Map<String, dynamic>> parties({String? side, String? search}) =>
      get('/api/v1/parties', {'side': side, 'search': search});

  Future<Map<String, dynamic>> party(String name) =>
      get('/api/v1/parties/${Uri.encodeComponent(name)}');

  Future<Map<String, dynamic>> ledger(String name, String from, String to) =>
      get('/api/v1/ledger/${Uri.encodeComponent(name)}', {'from': from, 'to': to});

  Future<Map<String, dynamic>> analysis(String kind, String groupBy,
          String from, String to) =>
      get('/api/v1/analysis', {
        'kind': kind,
        'group_by': groupBy,
        'from': from,
        'to': to,
      });

  Future<Map<String, dynamic>> gst(String from, String to) =>
      get('/api/v1/gst', {'from': from, 'to': to});

  Future<Map<String, dynamic>> stock({bool lowOnly = false}) =>
      get('/api/v1/stock', {'low_only': lowOnly});

  Future<Map<String, dynamic>> stockMovement({int days = 30}) =>
      get('/api/v1/stock/movement', {'days': days});

  Future<Map<String, dynamic>> daybook(String from, String to, {String? types}) =>
      get('/api/v1/daybook', {'from': from, 'to': to, 'types': types});

  Future<Map<String, dynamic>> voucher(int id) => get('/api/v1/vouchers/$id');

  Future<Map<String, dynamic>> pendingOrders() => get('/api/v1/orders/pending');

  Future<Map<String, dynamic>> cashBank() => get('/api/v1/cash-bank');

  Future<Map<String, dynamic>> inactiveCustomers({int days = 60}) =>
      get('/api/v1/inactive/customers', {'days': days});

  Future<Map<String, dynamic>> createEntry(String kind, Map<String, dynamic> payload,
      {String? clientId}) async {
    final id = clientId ?? newClientId();
    try {
      final body = await post('/api/v1/entries',
          {'kind': kind, 'payload': payload, 'client_id': id});
      _markOnline();
      return body;
    } on ApiException {
      rethrow;
    } catch (_) {
      await queue?.add(kind, payload, clientId: id);
      await refreshPending();
      _markOffline(status.value.cachedAt);
      return {
        'id': -1,
        'kind': kind,
        'status': 'queued_offline',
        'client_id': id,
        'message': 'Saved on this phone. It will be sent to Tally when the connection is back.',
      };
    }
  }

  /// Sends everything waiting in the queue. Safe to repeat: each entry carries
  /// its client id, so the server ignores duplicates.
  Future<int> flushQueue() async {
    final offlineQueue = queue;
    if (offlineQueue == null) return 0;
    var sent = 0;
    for (final entry in await offlineQueue.all()) {
      if (entry.error != null) continue;
      try {
        await post('/api/v1/entries', {
          'kind': entry.kind,
          'payload': entry.payload,
          'client_id': entry.clientId,
        });
        await offlineQueue.remove(entry.clientId);
        sent++;
        _markOnline();
      } on ApiException catch (e) {
        await offlineQueue.markFailed(entry.clientId, e.message);
      } catch (_) {
        break;
      }
    }
    await refreshPending();
    return sent;
  }

  Future<Map<String, dynamic>> entries() => get('/api/v1/entries');

  Future<Map<String, dynamic>> createReminder(String party, String channel,
          {String? message, String? bankDetails}) =>
      post('/api/v1/reminders', {
        'party': party,
        'channel': channel,
        'message': message,
        'bank_details': bankDetails,
      });

  Future<Map<String, dynamic>> checkIn(String party, double? lat, double? lng,
          String? notes) =>
      post('/api/v1/visits/checkin',
          {'party': party, 'lat': lat, 'lng': lng, 'notes': notes});

  Future<Map<String, dynamic>> checkOut(int visitId, String? notes) =>
      post('/api/v1/visits/$visitId/checkout', {'notes': notes});

  Future<Map<String, dynamic>> visits() => get('/api/v1/visits');

  Future<Map<String, dynamic>> followUps() => get('/api/v1/followups');

  Future<Map<String, dynamic>> createFollowUp(String party, DateTime dueAt,
          {String? note}) =>
      post('/api/v1/followups', {
        'party': party,
        'due_at': dueAt.toIso8601String(),
        'note': note,
      });
}
