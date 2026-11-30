import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:opentally/core/discovery.dart';

void main() {
  test('a beacon becomes a connector entry', () {
    final packet = utf8.encode(jsonEncode({
      'app': 'opentally', 'name': 'AJAY-PC', 'port': 9100, 'company': 'Acme Traders',
    }));
    final device = parseBeacon(packet, '192.168.1.5');
    expect(device!.name, 'AJAY-PC');
    expect(device.url, 'http://192.168.1.5:9100');
    expect(device.company, 'Acme Traders');
  });

  test('foreign or broken packets are ignored', () {
    expect(parseBeacon(utf8.encode('not json'), '10.0.0.2'), isNull);
    expect(parseBeacon(utf8.encode(jsonEncode({'app': 'other'})), '10.0.0.2'), isNull);
  });

  test('missing port falls back to 9100', () {
    final device = parseBeacon(utf8.encode(jsonEncode({'app': 'opentally'})), '10.0.0.9');
    expect(device!.url, 'http://10.0.0.9:9100');
  });
}
