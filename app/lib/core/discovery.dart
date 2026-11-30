import 'dart:async';
import 'dart:convert';
import 'dart:io';

/// A connector that announced itself on the office Wi-Fi.
class DiscoveredConnector {
  const DiscoveredConnector({
    required this.name,
    required this.url,
    required this.company,
  });

  final String name;
  final String url;
  final String company;

  @override
  String toString() => '$name ($url)';
}

/// Turns one beacon packet into a connector entry, or null if it is not ours.
DiscoveredConnector? parseBeacon(List<int> packet, String host) {
  try {
    final data = jsonDecode(utf8.decode(packet)) as Map<String, dynamic>;
    if (data['app'] != 'opentally') return null;
    final port = (data['port'] as num?)?.toInt() ?? 9100;
    return DiscoveredConnector(
      name: '${data['name'] ?? host}',
      url: 'http://$host:$port',
      company: '${data['company'] ?? ''}',
    );
  } catch (_) {
    return null;
  }
}

/// Listens for the connector's UDP beacon (port 9101) and returns whatever
/// answered within [timeout]. No typing, no IP hunting.
Future<List<DiscoveredConnector>> discoverConnectors({
  Duration timeout = const Duration(seconds: 4),
}) async {
  final found = <String, DiscoveredConnector>{};
  RawDatagramSocket? socket;
  try {
    socket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 9101, reuseAddress: true);
    socket.broadcastEnabled = true;

    final subscription = socket.listen((event) {
      if (event != RawSocketEvent.read) return;
      final datagram = socket!.receive();
      if (datagram == null) return;
      final device = parseBeacon(datagram.data, datagram.address.address);
      if (device != null) found[device.url] = device;
    });

    await Future<void>.delayed(timeout);
    await subscription.cancel();
    return found.values.toList()..sort((a, b) => a.name.compareTo(b.name));
  } catch (_) {
    return const [];
  } finally {
    socket?.close();
  }
}
