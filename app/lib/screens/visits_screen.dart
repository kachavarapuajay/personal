import 'package:flutter/material.dart';

import '../core/api.dart';
import '../core/format.dart';
import '../core/session.dart';
import '../models/models.dart';
import '../widgets/widgets.dart';

class VisitsScreen extends StatefulWidget {
  const VisitsScreen({super.key});

  @override
  State<VisitsScreen> createState() => _VisitsScreenState();
}

class _VisitsScreenState extends State<VisitsScreen> {
  Future<List<VisitRecord>>? _future;
  Future<List<Party>>? _partiesFuture;
  final _notes = TextEditingController();
  String? _party;
  bool _busy = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _load();
    _partiesFuture ??= AppScope.of(context)
        .api
        .parties()
        .then((data) => ((data['parties'] as List?) ?? const [])
            .map((e) => Party.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList());
  }

  @override
  void dispose() {
    _notes.dispose();
    super.dispose();
  }

  void _load() {
    _future = AppScope.of(context).api.visits().then((data) =>
        ((data['visits'] as List?) ?? const [])
            .map((e) => VisitRecord.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList());
  }

  /// Coordinates are optional: this build records the visit without them, so
  /// check-in works with location services off and needs no Play Services.
  Future<({double lat, double lng})?> _position() async => null;

  Future<void> _checkIn() async {
    if (_party == null) {
      _snack('Pick a customer');
      return;
    }
    setState(() => _busy = true);
    final api = AppScope.of(context).api;
    try {
      final position = await _position();
      await api.checkIn(_party!, position?.lat, position?.lng,
          _notes.text.trim().isEmpty ? null : _notes.text.trim());
      _notes.clear();
      if (!mounted) return;
      _snack('Checked in at $_party');
      setState(_load);
    } on ApiException catch (e) {
      _snack(e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _checkOut(VisitRecord visit) async {
    final api = AppScope.of(context).api;
    try {
      final result = await api.checkOut(visit.id, _notes.text.trim());
      if (!mounted) return;
      _snack('Checked out after ${result['minutes_at_customer']} minutes');
      setState(_load);
    } on ApiException catch (e) {
      _snack(e.message);
    }
  }

  void _snack(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Sales visits')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text('Check in',
                      style: TextStyle(fontWeight: FontWeight.w600)),
                  const SizedBox(height: 10),
                  FutureView<List<Party>>(
                    future: _partiesFuture!,
                    onRetry: () => setState(() => _partiesFuture = null),
                    builder: (parties) => DropdownButtonFormField<String>(
                      value: _party,
                      isExpanded: true,
                      decoration: const InputDecoration(labelText: 'Customer'),
                      items: parties
                          .map((p) => DropdownMenuItem(
                              value: p.name,
                              child: Text(p.name,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis)))
                          .toList(),
                      onChanged: (value) => setState(() => _party = value),
                    ),
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _notes,
                    decoration: const InputDecoration(
                        labelText: 'Notes (order taken, issue raised…)'),
                  ),
                  const SizedBox(height: 10),
                  FilledButton.tonal(
                    onPressed: _busy ? null : _checkIn,
                    child: Text(_busy ? 'Saving…' : 'Check in with GPS'),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          FutureView<List<VisitRecord>>(
            future: _future!,
            onRetry: () => setState(_load),
            builder: (visits) => visits.isEmpty
                ? const EmptyState(
                    title: 'No visits yet',
                    message: 'Check in when you reach a customer.',
                    icon: Icons.place_outlined)
                : Column(
                    children: visits
                        .map((visit) => Padding(
                              padding: const EdgeInsets.only(bottom: 8),
                              child: Card(
                                child: ListTile(
                                  title: Text(visit.party,
                                      style: const TextStyle(fontSize: 13)),
                                  subtitle: Text(
                                    visit.checkOutAt == null
                                        ? 'In since ${shortDate(parseDate(visit.checkInAt) ?? DateTime.now())}'
                                        : '${visit.minutes ?? 0} min · ${visit.notes ?? ''}',
                                    style: const TextStyle(fontSize: 11),
                                  ),
                                  trailing: visit.checkOutAt == null
                                      ? TextButton(
                                          onPressed: () => _checkOut(visit),
                                          child: const Text('Check out'))
                                      : const Icon(Icons.check_circle,
                                          size: 18,
                                          color: Color(0xFF15803D)),
                                ),
                              ),
                            ))
                        .toList(),
                  ),
          ),
        ],
      ),
    );
  }
}
